from __future__ import annotations

import argparse
import asyncio
from datetime import date, timedelta
from collections import Counter
from html import escape
import yaml
from sqlalchemy import select

from app.classifier.opportunity_classifier import OpportunityClassifier
from app.config.settings import settings
from app.database.models import Opportunity
from app.database.repository import (
    RunStats,
    finish_scan_run,
    has_sent_telegram_alert,
    record_telegram_alert,
    save_processed_opportunity,
    start_scan_run,
)
from app.database.migrations import current_schema_version
from app.database.session import SessionLocal, engine, init_db
from app.notifications.message_templates import daily_summary, opportunity_alert
from app.notifications.profiles import NotificationProfile, notification_profiles, search_keywords_for_profiles
from app.notifications.telegram_bot import TelegramNotifier
from app.reports.opportunities import export_opportunities_csv, print_opportunities
from app.scoring.opportunity_score import ScoreResult, score_opportunity
from app.seace.departments import SEACE_DEPARTMENTS, normalize_departments
from app.seace.scraper import SearchQuery, SeaceScraper
from app.utils.logger import get_logger

logger = get_logger(__name__)


def run_once(search_keywords: list[str] | None = None, departments: list[str] | None = None) -> list[dict[str, object]]:
    """Run one public scan, classify, persist, and alert results."""
    init_db()
    profiles = notification_profiles()
    profile_classifiers = {
        profile.name: OpportunityClassifier.from_keywords(profile.keywords_path) for profile in profiles
    }
    classifier = profile_classifiers["electropolar"]
    scraper = SeaceScraper()
    date_to = date.today()
    queries = _build_queries(search_keywords_for_profiles(search_keywords), departments, date_to)
    processed: list[dict[str, object]] = []
    run_id: str | None = None
    stats = RunStats()
    with SessionLocal() as session:
        run = start_scan_run(
            session,
            keywords=sorted({query.keyword for query in queries}),
            departments=sorted({query.department for query in queries if query.department}),
        )
        run_id = run.id

    try:
        opportunities = _dedupe_opportunities(item for query in queries for item in scraper.search(query))
        alert_counts = Counter()
        priority_counts = Counter()

        with SessionLocal() as session:
            for opportunity in opportunities:
                classification = classifier.classify(opportunity)
                opportunity["priority"] = classification.priority
                opportunity["classification_score"] = classification.score
                if classification.discarded:
                    score = ScoreResult(final_score=0, recommendation="Descartar", reasons=["Descartado por regla"])
                else:
                    score = score_opportunity(opportunity)
                opportunity["score"] = score.final_score
                opportunity["recommendation"] = score.recommendation

                saved = save_processed_opportunity(session, opportunity, classification, score)
                opportunity["db_id"] = saved.opportunity.id
                opportunity["created"] = saved.created
                priority_counts[classification.priority] += 1

                for profile in profiles:
                    profile_classification = (
                        classification
                        if profile.name == "electropolar"
                        else profile_classifiers[profile.name].classify(opportunity)
                    )
                    already_alerted = has_sent_telegram_alert(session, saved.opportunity.id, profile.alert_channel)
                    if _should_send_profile_telegram_alert(profile, profile_classification.priority, already_alerted):
                        profile_opportunity = dict(opportunity)
                        profile_opportunity["profile_name"] = profile.name
                        profile_opportunity["priority"] = profile_classification.priority
                        if profile.name != "electropolar":
                            profile_opportunity["score"] = profile_classification.score
                        message = opportunity_alert(profile_opportunity, profile_classification.matches)
                        try:
                            asyncio.run(
                                TelegramNotifier(chat_id=profile.chat_id).send_message(
                                    message,
                                    seace_url=opportunity.get("seace_url"),
                                    requirement_url=opportunity.get("requirement_url"),
                                    quote_url=opportunity.get("quote_url"),
                                )
                            )
                            record_telegram_alert(
                                session,
                                saved.opportunity.id,
                                message,
                                sent=True,
                                channel=profile.alert_channel,
                            )
                            opportunity[f"telegram_alert_{profile.name}"] = "sent"
                            alert_counts["sent"] += 1
                        except Exception:
                            record_telegram_alert(
                                session,
                                saved.opportunity.id,
                                message,
                                sent=False,
                                channel=profile.alert_channel,
                            )
                            opportunity[f"telegram_alert_{profile.name}"] = "failed"
                            alert_counts["failed"] += 1
                            logger.exception(
                                "No se pudo enviar alerta Telegram para %s al perfil %s",
                                saved.opportunity.id,
                                profile.name,
                            )

                processed.append(opportunity)

        stats = RunStats(
            found_count=len(opportunities),
            processed_count=len(processed),
            high_count=priority_counts["alta"],
            medium_count=priority_counts["media"],
            low_count=priority_counts["baja"],
            discarded_count=priority_counts["descartada"],
            alerts_sent=alert_counts["sent"],
            alerts_failed=alert_counts["failed"],
        )
        with SessionLocal() as session:
            finish_scan_run(
                session, run_id, "partial" if scraper.oece_error else "success", stats,
                error_message=scraper.oece_error,
            )

        logger.info("Oportunidades procesadas: %s", len(processed))
        csv_path = export_opportunities_csv()
        logger.info("Resultados exportados a %s", csv_path)
        if scraper.oece_error:
            logger.warning("Corrida parcial: %s", scraper.oece_error)
            _send_admin_warning(
                "SolarBot SEACE: corrida parcial. OECE no se pudo consultar completamente.\n"
                f"{escape(scraper.oece_error)}\n"
                f"Oportunidades procesadas: {len(processed)}. No equivale a cero resultados OECE."
            )
        elif not processed:
            _send_admin_warning("SolarBot SEACE no encontro oportunidades en la ultima corrida.")
        return processed
    except Exception as exc:
        with SessionLocal() as session:
            finish_scan_run(session, run_id, "failed", stats, error_message=str(exc))
        _send_admin_warning(f"SolarBot SEACE fallo durante la corrida: {exc}")
        raise


def _build_queries(
    search_keywords: list[str] | None,
    departments: list[str] | None,
    date_to: date,
) -> list[SearchQuery]:
    keywords = [keyword.strip() for keyword in (search_keywords or settings.search_keywords) if keyword.strip()]
    selected_departments = normalize_departments(departments if departments is not None else settings.seace_departments)
    if not keywords:
        keywords = ["solar"]
    departments_or_all: list[str | None] = selected_departments or [None]

    queries = [
        SearchQuery(
            keyword=keyword,
            department=department,
            date_from=date_to - timedelta(days=1),
            date_to=date_to,
        )
        for keyword in keywords
        for department in departments_or_all
    ]
    logger.info(
        "Consultas preparadas: keywords=%s departamentos=%s",
        ", ".join(keywords),
        ", ".join(selected_departments) if selected_departments else "todos",
    )
    return queries


def _dedupe_opportunities(opportunities) -> list[dict[str, object]]:
    seen: set[tuple[object, object, object]] = set()
    deduped: list[dict[str, object]] = []
    for opportunity in opportunities:
        key = (
            opportunity.get("source"),
            opportunity.get("seace_code"),
            opportunity.get("title"),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(opportunity)
    return deduped


def _csv_arg(value: str | None) -> list[str] | None:
    if value is None:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def _print_regions() -> None:
    for department in SEACE_DEPARTMENTS:
        print(department)


def _print_keywords() -> None:
    print("SEACE_SEARCH_KEYWORDS:")
    for keyword in settings.search_keywords:
        print(f"- {keyword}")
    print(f"\nClasificacion ({settings.keywords_path}):")
    with settings.keywords_path.open(encoding="utf-8") as handle:
        categories = yaml.safe_load(handle) or {}
    for category, words in categories.items():
        print(f"{category}:")
        for word in words or []:
            print(f"- {word}")


async def _test_telegram() -> None:
    notifier = TelegramNotifier()
    bot_name = await notifier.test_connection()
    logger.info("Bot Telegram conectado: %s", bot_name)
    if settings.telegram_chat_id:
        await notifier.send_message("SolarBot SEACE: prueba de Telegram OK")
        logger.info("Mensaje de prueba enviado")
    else:
        logger.warning("Falta TELEGRAM_CHAT_ID. Usa --mode telegram-chat-id despues de escribirle al bot.")


async def _print_telegram_chat_ids() -> None:
    chats = await TelegramNotifier().recent_chats()
    if not chats:
        print("No hay chats recientes. Escribele un mensaje al bot en Telegram y vuelve a ejecutar este comando.")
        return
    for chat in chats:
        username = f" @{chat.username}" if chat.username else ""
        print(f"{chat.chat_id} | {chat.chat_type} | {chat.title}{username}")


def send_summary() -> None:
    if not _telegram_token_ready() or not settings.telegram_summary_enabled:
        logger.info("Resumen Telegram no enviado: Telegram deshabilitado o sin credenciales")
        return
    with SessionLocal() as session:
        for profile in notification_profiles():
            payload = _summary_payload(session, profile)
            if not payload:
                logger.info("No hay oportunidades para resumen Telegram del perfil %s", profile.name)
                continue
            title = "Resumen diario Civil SEACE" if profile.name == "civil" else "Resumen diario SolarBot SEACE"
            asyncio.run(TelegramNotifier(chat_id=profile.chat_id).send_message(daily_summary(payload, title=title)))
            logger.info("Resumen Telegram enviado al perfil %s con %s oportunidades", profile.name, len(payload))


def _summary_payload(session, profile: NotificationProfile) -> list[dict[str, object]]:
    if profile.name == "electropolar":
        opportunities = list(
            session.scalars(
                select(Opportunity)
                .where(Opportunity.priority.in_(profile.summary_priorities))
                .order_by(Opportunity.score.desc(), Opportunity.created_at.desc())
                .limit(settings.telegram_summary_limit)
            ).all()
        )
        return [_telegram_summary_item(item, item.priority, item.score) for item in opportunities]

    classifier = OpportunityClassifier.from_keywords(profile.keywords_path)
    candidates = list(
        session.scalars(select(Opportunity).order_by(Opportunity.created_at.desc()).limit(300)).all()
    )
    payload: list[dict[str, object]] = []
    for item in candidates:
        classification = classifier.classify(
            {
                "title": item.title,
                "description": item.description,
                "object_type": item.object_type,
            }
        )
        if classification.priority not in profile.summary_priorities:
            continue
        payload.append(_telegram_summary_item(item, classification.priority, classification.score))
        if len(payload) >= settings.telegram_summary_limit:
            break
    return payload


def _telegram_summary_item(item: Opportunity, priority: str, score: int) -> dict[str, object]:
    return {
        "priority": priority,
        "title": item.title,
        "entity_name": item.entity_name,
        "score": score,
        "deadline": item.deadline,
        "seace_code": item.seace_code,
        "seace_url": item.seace_url,
        "requirement_url": item.requirement_url,
        "quote_url": item.quote_url,
    }


def _send_admin_warning(message: str) -> None:
    if not settings.telegram_error_alerts or not _telegram_ready():
        return
    try:
        asyncio.run(TelegramNotifier().send_message(message))
    except Exception:
        logger.exception("No se pudo enviar alerta administrativa por Telegram")


def _telegram_ready() -> bool:
    return settings.telegram_enabled and bool(settings.telegram_bot_token and settings.telegram_chat_id)


def _telegram_token_ready() -> bool:
    return settings.telegram_enabled and bool(settings.telegram_bot_token)


def _should_send_profile_telegram_alert(
    profile: NotificationProfile,
    priority: str,
    already_alerted: bool,
) -> bool:
    if already_alerted:
        return False
    if not _telegram_token_ready() or not profile.chat_id:
        return False
    if priority not in profile.alert_priorities:
        return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="SolarBot SEACE")
    parser.add_argument(
        "--mode",
        choices=(
            "once",
            "scheduler",
            "init-db",
            "test-telegram",
            "telegram-chat-id",
            "send-summary",
            "list",
            "export-csv",
            "migrate-db",
            "list-regions",
            "list-keywords",
        ),
        default="once",
    )
    parser.add_argument("--limit", type=int, default=20, help="Cantidad de resultados para --mode list")
    parser.add_argument("--priority", choices=("alta", "media", "baja", "descartada"), help="Filtro para --mode list")
    parser.add_argument("--keywords", help="Keywords de busqueda SEACE separados por coma")
    parser.add_argument("--departments", help="Departamentos SEACE separados por coma. Vacio usa todos")
    args = parser.parse_args()
    if args.mode == "scheduler":
        from app.jobs.scheduler import start_scheduler

        start_scheduler()
    elif args.mode == "init-db":
        init_db()
        logger.info("Base de datos inicializada")
    elif args.mode == "test-telegram":
        asyncio.run(_test_telegram())
    elif args.mode == "telegram-chat-id":
        asyncio.run(_print_telegram_chat_ids())
    elif args.mode == "send-summary":
        send_summary()
    elif args.mode == "list":
        print_opportunities(limit=args.limit, priority=args.priority)
    elif args.mode == "export-csv":
        csv_path = export_opportunities_csv()
        logger.info("Resultados exportados a %s", csv_path)
    elif args.mode == "migrate-db":
        init_db()
        logger.info("Migraciones aplicadas. Version de esquema: %s", current_schema_version(engine))
    elif args.mode == "list-regions":
        _print_regions()
    elif args.mode == "list-keywords":
        _print_keywords()
    else:
        run_once(search_keywords=_csv_arg(args.keywords), departments=_csv_arg(args.departments))


if __name__ == "__main__":
    main()
