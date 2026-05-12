#!/usr/bin/env bash
# Prueba end-to-end del modelo TFT (Anexo D). Ejecutar desde la raíz del repositorio.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PY="${ROOT}/.venv/bin/python"
PIP="${ROOT}/.venv/bin/pip"

if [[ ! -x "$PY" ]]; then
  echo "Creando .venv..."
  python3 -m venv .venv
fi

echo "Instalando dependencias (CPU)..."
"$PIP" install -q -U "pip>=24" "setuptools>=68,<82" wheel
"$PIP" install -q -e anexos/D_modelo_tft folium pandas pyarrow scikit-learn
"$PIP" install -q torch --index-url https://download.pytorch.org/whl/cpu
"$PIP" install -q "darts>=0.29" "pytorch-lightning>=2.1"

DATA="anexos/D_modelo_tft/data/synthetic.parquet"
OUT="anexos/D_modelo_tft/models/run_quick"

echo "Generando datos sintéticos..."
"$PY" -m tft_model.data_generator --days 90 --output "$DATA"

echo "Entrenamiento rápido (varios minutos en CPU)..."
"$PY" -m tft_model.train --quick --data "$DATA" --output-dir "$OUT"

echo "Inferencia de verificación..."
"$PY" -m tft_model.infer --model-dir "$OUT" --data "$DATA"

echo "Listo. Modelo en: $OUT"
