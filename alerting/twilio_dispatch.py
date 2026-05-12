"""Despacho Twilio SMS / WhatsApp para niveles de alerta."""

from __future__ import annotations

import logging
import os
from typing import Iterable

logger = logging.getLogger(__name__)


def _client():
    from twilio.rest import Client

    sid = os.environ.get("TWILIO_ACCOUNT_SID")
    token = os.environ.get("TWILIO_AUTH_TOKEN")
    if not sid or not token:
        return None
    return Client(sid, token)


def render_template(level: int, prob: float, precip: float, lvdt: float) -> str:
    return (
        f"SAT-ViRe nivel {level}. P={prob:.2f}. "
        f"Lluvia reciente (mm paso 5 min): {precip:.1f}. LVDT (mm): {lvdt:.2f}. "
        "Confirme en campo con su ruta de evacuación."
    )


def notify_sms(to_numbers: Iterable[str], body: str) -> None:
    client = _client()
    if client is None:
        logger.info("Twilio no configurado; SMS omitido: %s", body[:120])
        return
    from_number = os.environ.get("TWILIO_FROM_NUMBER")
    if not from_number:
        logger.warning("TWILIO_FROM_NUMBER ausente; SMS omitido.")
        return
    for dest in to_numbers:
        client.messages.create(to=dest, from_=from_number, body=body)


def notify_whatsapp(to_numbers: Iterable[str], body: str) -> None:
    client = _client()
    if client is None:
        logger.info("Twilio no configurado; WhatsApp omitido")
        return
    from_wa = os.environ.get("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")
    for dest in to_numbers:
        client.messages.create(from_=from_wa, to=f"whatsapp:{dest}", body=body)
