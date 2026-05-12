# Anexo D — Modelo Temporal Fusion Transformer (SAT-ViRe)

Implementación de referencia alineada con Lim et al. (2021) y la API `TFTModel` de Darts (Unit8 Co., 2023). El objetivo operativo es estimar la probabilidad de condición crítica por remoción en masa en un horizonte de 6–24 h, integrando precipitación, desplazamiento tipo LVDT, covariables temporales y atributos estáticos del sector.

## Instalación

```bash
pip install -e ".[torch]"
```

## Datos sintéticos

Genera Parquet reproducible (semilla fija):

```bash
python -m tft_model.data_generator --days 120 --output anexos/D_modelo_tft/data/synthetic.parquet
```

## Entrenamiento

```bash
python -m tft_model.train --quick --data anexos/D_modelo_tft/data/synthetic.parquet
```

Modo producción (más épocas y horizonte extendido):

```bash
python -m tft_model.train --epochs 40 --output-chunk 72 --input-chunk 288
```

## Inferencia

```bash
python -m tft_model.infer --model-dir anexos/D_modelo_tft/models/run_quick --data anexos/D_modelo_tft/data/synthetic.parquet
```

## ETL real

`etl.py` expone funciones para FEWS-IDEAM e inventario SIMMA; requieren credenciales o descargas institucionales. La interfaz coincide con el generador sintético para sustitución sin cambiar el worker.
