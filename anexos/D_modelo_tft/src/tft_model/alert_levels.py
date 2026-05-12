"""
Niveles de alerta SAT-ViRe (Tabla 7 del informe técnico).

Incluye histéresis y persistencia mínima para reducir parpadeo en operación.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


class AlertLevel(IntEnum):
    NORMAL = 1
    VIGILANCIA = 2
    ALERTA = 3
    EVACUACION = 4


@dataclass
class AlertState:
    level: AlertLevel = AlertLevel.NORMAL
    streak: int = 0


def probability_to_level(p: float) -> AlertLevel:
    if p < 0.30:
        return AlertLevel.NORMAL
    if p < 0.60:
        return AlertLevel.VIGILANCIA
    if p < 0.80:
        return AlertLevel.ALERTA
    return AlertLevel.EVACUACION


def apply_hysteresis(
    p: float,
    state: AlertState,
    *,
    min_streak_up: int = 2,
    down_margin: float = 0.03,
) -> tuple[AlertLevel, AlertState]:
    """
    - Escalado ascendente: requiere `min_streak_up` lecturas consecutivas con nivel candidato
      estrictamente mayor al actual.
    - Descenso: si la probabilidad cae por debajo del umbral inferior del nivel actual menos
      `down_margin`, baja inmediatamente al nivel coherente con `p`.
    """
    candidate = probability_to_level(p)

    # Descenso rápido si cae claramente por debajo del tramo actual
    upper_bounds = {AlertLevel.NORMAL: 0.30, AlertLevel.VIGILANCIA: 0.60, AlertLevel.ALERTA: 0.80}
    if state.level != AlertLevel.NORMAL:
        lim = upper_bounds[state.level] - down_margin
        if p < lim:
            new_level = probability_to_level(p)
            return new_level, AlertState(level=new_level, streak=0)

    if candidate.value > state.level.value:
        streak = state.streak + 1
        if streak >= min_streak_up:
            return candidate, AlertState(level=candidate, streak=0)
        return state.level, AlertState(level=state.level, streak=streak)

    return state.level, AlertState(level=state.level, streak=0)


def level_to_spanish(level: AlertLevel) -> str:
    return {
        AlertLevel.NORMAL: "Normal",
        AlertLevel.VIGILANCIA: "Vigilancia",
        AlertLevel.ALERTA: "Alerta",
        AlertLevel.EVACUACION: "Evacuación",
    }[level]


def level_color(level: AlertLevel) -> str:
    return {
        AlertLevel.NORMAL: "verde",
        AlertLevel.VIGILANCIA: "amarillo",
        AlertLevel.ALERTA: "naranja",
        AlertLevel.EVACUACION: "rojo",
    }[level]
