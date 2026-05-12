"""Orquestacion de canales de alerta."""

from __future__ import annotations

import logging
import os

from alerting.twilio_dispatch import notify_sms, notify_whatsapp, render_template

logger = logging.getLogger(__name__)


def dispatch(level: int, prob: float, precip: float, lvdt: float) -> None:
    if level < 2:
        return
    body = render_template(level, prob, precip, lvdt)
    recipients = [r.strip() for r in os.environ.get("ALERT_RECIPIENTS", "").split(",") if r.strip()]
    if not recipients:
        logger.warning("ALERT_RECIPIENTS vacío; no se envía SMS.")
        return
    notify_sms(recipients, body)
    if os.environ.get("ENABLE_WHATSAPP") == "1":
        notify_whatsapp(recipients, body)
