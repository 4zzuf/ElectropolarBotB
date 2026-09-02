from __future__ import annotations

from html import escape
from typing import Any


def opportunity_alert(opportunity: dict[str, Any], matches: list[Any] | None = None) -> str:
    match_lines = "\n".join(
        f"- Coincide con {escape(str(m.keyword))} ({escape(str(m.match_type))})" for m in matches or []
    ) or "- Coincidencia detectada"

    is_oece = opportunity.get("source") == "oece_contratos_menores" or "8 UIT" in str(opportunity.get("procedure_type", ""))
    is_civil = str(opportunity.get("profile_name") or "").lower() == "civil"
    header = _alert_header(is_oece, is_civil)
    actions = _alert_actions(is_oece, is_civil)

    return (
        f"<b>{header}</b>\n\n"
        f"<b>Entidad:</b> {_value(opportunity.get('entity_name'), 'No indicada')}\n"
        f"<b>Código / ID:</b> {_value(opportunity.get('seace_code'), 'No indicado')}\n"
        f"<b>Región:</b> {_value(opportunity.get('region'), 'No indicada')}\n"
        f"<b>Objeto:</b> {_value(opportunity.get('object_type'), 'No indicado')}\n"
        f"<b>Descripción:</b> {_value(opportunity.get('title') or opportunity.get('description'), 'Sin descripción')}\n"
        f"<b>Monto estimado:</b> {_value(opportunity.get('estimated_amount'), 'Hasta 8 UIT / No indicado')}\n"
        f"<b>Prioridad:</b> {escape(str(opportunity.get('priority') or '').upper())}\n"
        f"<b>Puntaje:</b> {escape(str(opportunity.get('score', 0)))}/100\n"
        f"<b>Fecha límite:</b> {_value(opportunity.get('deadline'), 'No indicada')}\n\n"
        "<b>Motivo:</b>\n"
        f"{match_lines}\n\n"
        "<b>Acciones:</b>\n"
        f"{actions}"
    )


def daily_summary(opportunities: list[dict[str, Any]], title: str = "Resumen diario SolarBot SEACE") -> str:
    items = _dedupe_summary_items(opportunities)
    lines = [f"<b>{escape(title)}</b> ({len(items)})", ""]
    for index, item in enumerate(items, start=1):
        priority = escape(str(item.get("priority", "baja")).upper())
        score = escape(str(item.get("score", 0)))
        title = _truncate(str(item.get("title") or "Sin titulo"), 90)
        entity = _truncate(str(item.get("entity_name") or "Sin entidad"), 45)
        deadline = item.get("deadline")
        date_part = f" | vence {_value(deadline, '')}" if deadline else ""
        title_part = _link(title, _best_url(item))
        lines.append(
            f"{index}. <b>{priority}</b> {title_part}\n"
            f"   {escape(entity)} | {score}/100{date_part}"
        )
    if not items:
        lines.append("Sin oportunidades para resumir.")
    return "\n".join(lines)


def _value(value: Any, fallback: str) -> str:
    return escape(str(value or fallback))


def _alert_header(is_oece: bool, is_civil: bool) -> str:
    if is_oece:
        return "🚨 NUEVO REQUERIMIENTO OECE CIVIL (Hasta 8 UIT)" if is_civil else "🚨 NUEVO REQUERIMIENTO OECE (Hasta 8 UIT)"
    return "Nueva oportunidad civil en SEACE" if is_civil else "Nueva oportunidad solar en SEACE"


def _alert_actions(is_oece: bool, is_civil: bool) -> str:
    if is_civil:
        return (
            "- Descargar requerimiento / TdR\n"
            "- Revisar alcance, ubicacion y metrados\n"
            "- Preparar cotizacion o propuesta tecnica"
        )
    if is_oece:
        return "- Descargar requerimiento / TdR\n- Preparar cotización rápida\n- Enviar propuestas en portal OECE"
    return "- Revisar bases\n- Confirmar stock/proveedor\n- Preparar propuesta técnica"


def _best_url(item: dict[str, Any]) -> str:
    for key in ("requirement_url", "quote_url", "seace_url"):
        url = str(item.get(key) or "").strip()
        if url.startswith(("http://", "https://")):
            return url
    return ""


def _link(text: str, url: str) -> str:
    escaped_text = escape(text)
    if not url:
        return escaped_text
    return f'<a href="{escape(url, quote=True)}">{escaped_text}</a>'


def _truncate(text: str, limit: int) -> str:
    clean = " ".join(str(text or "").split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def _dedupe_summary_items(opportunities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str, str]] = set()
    items: list[dict[str, Any]] = []
    for item in opportunities:
        key = (
            str(item.get("seace_code") or "").strip().upper(),
            str(item.get("title") or "").strip().upper(),
            str(item.get("entity_name") or "").strip().upper(),
        )
        if key in seen:
            continue
        seen.add(key)
        items.append(item)
    return items
