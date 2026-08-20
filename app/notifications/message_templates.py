from __future__ import annotations

from html import escape
from typing import Any


def opportunity_alert(opportunity: dict[str, Any], matches: list[Any] | None = None) -> str:
    match_lines = "\n".join(
        f"- Coincide con {escape(str(m.keyword))} ({escape(str(m.match_type))})" for m in matches or []
    ) or "- Coincidencia detectada"

    is_oece = opportunity.get("source") == "oece_contratos_menores" or "8 UIT" in str(opportunity.get("procedure_type", ""))
    header = "🚨 NUEVO REQUERIMIENTO OECE (Hasta 8 UIT)" if is_oece else "Nueva oportunidad solar en SEACE"
    actions = (
        "- Descargar requerimiento / TdR\n- Preparar cotización rápida\n- Enviar propuestas en portal OECE"
        if is_oece
        else "- Revisar bases\n- Confirmar stock/proveedor\n- Preparar propuesta técnica"
    )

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


def daily_summary(opportunities: list[dict[str, Any]]) -> str:
    lines = ["Resumen diario SolarBot SEACE", ""]
    for item in opportunities:
        lines.append(
            f"- [{escape(str(item.get('priority', 'baja')).upper())}] "
            f"{_value(item.get('title'), 'Sin titulo')} - {_value(item.get('entity_name'), 'Sin entidad')}"
        )
    return "\n".join(lines)


def _value(value: Any, fallback: str) -> str:
    return escape(str(value or fallback))
