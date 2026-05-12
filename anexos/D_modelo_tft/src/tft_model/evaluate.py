"""Métricas de evaluación fuera de muestra para el riesgo operativo."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score


@dataclass
class Metrics:
    auc_roc: float
    pr_auc: float
    brier: float


def evaluate_binary(y_true: np.ndarray, y_score: np.ndarray) -> Metrics:
    y_true = np.asarray(y_true).astype(int)
    y_score = np.asarray(y_score).astype(float)
    if y_true.sum() == 0 or y_true.sum() == len(y_true):
        return Metrics(auc_roc=float("nan"), pr_auc=float("nan"), brier=brier_score_loss(y_true, y_score))
    return Metrics(
        auc_roc=roc_auc_score(y_true, y_score),
        pr_auc=average_precision_score(y_true, y_score),
        brier=brier_score_loss(y_true, y_score),
    )
