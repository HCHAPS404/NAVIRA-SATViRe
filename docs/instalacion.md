# Instalación

## Requisitos

- Docker y Docker Compose v2
- Python 3.11+ (entrenamiento local y pruebas)
- PlatformIO (firmware ESP32), opcional hasta fase de campo

## Backend y base de datos

Desde la raíz del repositorio:

```bash
docker compose up -d --build
```

Variables de entorno: copie `backend/.env.example` a `backend/.env` y ajuste `DATABASE_URL`, `API_KEY`, credenciales Twilio y rutas al modelo.

## Paquete del modelo (Anexo D)

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e "anexos/D_modelo_tft[dev]"
```

Entrenamiento rápido (CPU, minutos):

```bash
python -m tft_model.train --quick --output-dir anexos/D_modelo_tft/models/run_quick
```

## Dashboard

```bash
pip install -r dashboard/requirements.txt
export DATABASE_URL=postgresql://satvire:satvire@localhost:5432/satvire
python dashboard/app.py
```

## Grafana

El servicio `grafana` del Compose expone el puerto 3000 con provisionamiento en `dashboard/grafana/provisioning/`.
