# SAT-ViRe — Sistema de Alerta Temprana para Villarrica (NAVIRA)

Repositorio técnico del **SAT-ViRe** (Sistema de Alerta Temprana para Villarrica), orientado a la remoción en masa en la Comuna IV de Soacha (Altos de Cazucá / Villarrica). Integra red de sensores de bajo costo, transporte LoRaWAN, almacenamiento temporal en TimescaleDB, modelo de **Temporal Fusion Transformer (TFT)** según Lim et al. (2021) implementado con **Darts/PyTorch** (Unit8 Co., 2023), y un protocolo de alertas en cuatro niveles alineado a la Tabla 7 del informe de propuesta.

**Anexo B (esquemático eléctrico del nodo ESP32-LoRa)** no se incluye aquí por decisión explícita de alcance: el firmware documenta asignación de pines y supuestos de instrumentación sin diagrama de circuito impreso.

---

## Contexto y respuesta al riesgo

La ladera sobre la Formación Guaduas y depósitos cuaternarios, pendientes superiores a 30° y régimen pluviométrico bimodal, explican la susceptibilidad documentada por el Servicio Geológico Colombiano (SGC, 2022) y la UNGRD (2017, 2018). El inventario SIMMA cita, para el período 2010–2022 en la Comuna IV, **47 eventos** con saldo humano y de vivienda que el SAT-ViRe busca anticipar con horizonte **6–24 h**, combinando precipitación acumulada y desplazamiento tipo LVDT.

---

## Arquitectura operativa

1. **Nodos de campo** (`firmware/nodo_sensor/`): ESP32 + SX1276, pluviómetro de balancín (0,2 mm/pulso) y LVDT; telemetría JSON cada **5 min**.  
2. **Gateway** (`firmware/gateway/`): Raspberry Pi 4B + SX1302; reenvío a la API.  
3. **Nube** (`backend/` + `docker-compose.yml`): Flask 3.x, TimescaleDB, worker de inferencia.  
4. **Despacho** (`alerting/`): Twilio SMS/WhatsApp con plantillas por nivel.  
5. **Visualización** (`dashboard/`): Plotly Dash y Grafana con datasource PostgreSQL/Timescale.

Diagramas Mermaid del **Anexo C** (`anexos/C_diagramas_mermaid/`) formalizan flujo y secuencia hardware–software.

---

## Tabla de tecnologías de hardware (resumen)

| Componente | Referencia | Función |
|------------|------------|---------|
| Pluviómetro tipping bucket | Davis 7852 / Onset S-RGB-M002 / equivalente | 0,2 mm/pulso, contacto seco |
| LVDT serie FS | Salida 0–5 V → ADC ESP32 | Deformación / reptación |
| MCU + radio | ESP32 WROOM-32D + SX1276 | Ingesta y uplink LoRa 868 MHz |
| Energía | Panel 10 W + LiFePO₄ 12 V / 7 Ah | Autonomía ≥5 días sin sol (diseño) |
| Gateway | Raspberry Pi 4B + SX1302 | Hasta ~100 nodos (según planificación de canal) |

## Tabla de tecnologías de software (resumen)

| Componente | Herramienta | Función |
|------------|-------------|---------|
| Modelo | `TFTModel` (Darts) | Probabilidad multihorizonte |
| API | Flask + TimescaleDB | Ingesta JSON, predicciones, alertas |
| Orquestación | Docker Compose | DB, API, worker, Grafana |
| Tablero | Plotly Dash | Semáforo operativo comunitario |

---

## Presupuesto orientativo (mayo 2026, informe)

Totales aproximados en **USD 770** (~**$2.884.290 COP**, TRM **$3.747/USD**, dolarhoy.co, 10-may-2026) y operación anual **USD 120** en servidor y conectividad, según Tabla 8 del documento fuente. Los aranceles e IVA se modelaron con subpartidas DIAN (2022) citadas en el informe.

---

## Inicio rápido

### 1. Clonar y variables

```bash
git clone https://github.com/HCHAPS404/NAVIRA-SATViRe.git
cd NAVIRA-SATViRe
cp backend/.env.example backend/.env
```

### 2. Base de datos y API (Docker o Podman)

```bash
docker compose up -d --build
```

La API queda en `http://localhost:8000` con clave por defecto `devkey` (cámbiela antes de cualquier despliegue).

**Podman (p. ej. Arch Linux):** active el socket de usuario y apunte el cliente Docker al mismo:

```bash
systemctl --user start podman.socket
export DOCKER_HOST=unix:///run/user/$(id -u)/podman/podman.sock
docker compose up -d --build
```

Si `docker compose` falla con *connection refused* al socket, el servicio anterior no está en marcha.

### 3. Datos sintéticos y entrenamiento TFT (Anexo D)

Atajo (crea `.venv`, instala dependencias CPU, regenera datos, entrena en modo rápido e infiere):

```bash
./scripts/probar_ia.sh
```

Equivalente manual con Python 3.11+:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -U "pip>=24" "setuptools>=68,<82" wheel
pip install -e anexos/D_modelo_tft folium pandas pyarrow scikit-learn
python -m tft_model.data_generator --days 120 --output anexos/D_modelo_tft/data/synthetic.parquet
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install "darts>=0.29" "pytorch-lightning>=2.1"
python -m tft_model.train --quick --data anexos/D_modelo_tft/data/synthetic.parquet \
  --output-dir anexos/D_modelo_tft/models/run_quick
python -m tft_model.infer --model-dir anexos/D_modelo_tft/models/run_quick \
  --data anexos/D_modelo_tft/data/synthetic.parquet
```

Los artefactos (`tft_model/`, `scalers.pkl`, `model_meta.json`) quedan bajo `anexos/D_modelo_tft/models/run_quick/` en esta rama de referencia.

### 4. Poblar lecturas de prueba y verificar worker

El worker necesita **al menos ~400 lecturas** en las **últimas 36 h** (véase `backend/satvire/worker.py`). Con el compose en marcha:

```bash
# Opción A: Postgres expuesto en localhost (puerto 5432 del compose)
export DATABASE_URL=postgresql://satvire:satvire@localhost:5432/satvire
python backend/scripts/seed_readings.py 2500

# Opción B: sembrar desde el contenedor de la API (útil con Podman)
docker compose exec -T api python backend/scripts/seed_readings.py 1200
```

Tras sembrar, el worker puede tardar un ciclo (`WORKER_INTERVAL_SEC`, por defecto 120 s) o puede reiniciarse: `docker compose restart worker`. La API del modelo está en `TFT_MODEL_DIR` dentro del compose (`anexos/D_modelo_tft/models/run_quick`).

### 5. Panel Dash (consultas continuas a la API)

Instale dependencias, apunte a la API y abra **http://127.0.0.1:8050** (o el puerto que defina).

```bash
pip install -r dashboard/requirements.txt
export SATVIRE_API_URL=http://localhost:8000
export SATVIRE_API_KEY=devkey
# Opcional: intervalo entre consultas a la API en ms (por defecto 15000)
export DASH_POLL_MS=10000
export DASH_PREDICTIONS_LIMIT=280
export DASH_PORT=8050
python dashboard/app.py
```

El panel incluye **KPIs** (última probabilidad, nivel, lecturas en 36 h, **horizonte predictivo estimado** a partir de `model_meta.json`, **próximo ciclo de inferencia** aproximado), **serie contextual** de precipitación/LVDT (`GET /api/v1/readings/recent`), **mapa** de zonificación (Anexo A; el sector **Villarrica** está en **Soacha, Cundinamarca**, no en Tolima — el mapa base OSM muestra nombres locales de Soacha). GeoJSON opcional: `SATVIRE_GEOJSON=/ruta/al/archivo.geojson`. Gráfico de predicciones y tabla (hasta **200** filas visibles; la API admite `limit` hasta **500**). Variables útiles: `DASH_POLL_MS`, `DASH_PREDICTIONS_LIMIT` (p. ej. `300`). Estilos en `dashboard/assets/style.css`. Todo se **actualiza solo** según `DASH_POLL_MS`.

Endpoints útiles para integraciones (cabecera `X-API-Key`):

- `GET /api/v1/context` — hora del servidor, conteo de lecturas 36 h, última telemetría, última predicción GLOBAL, `next_inference_eta_utc` (estimado), horizonte del modelo.  
- `GET /api/v1/readings/recent?limit=400&node_id=NODO-01` — serie reciente para contexto (hasta 2000 puntos).  
- `GET /api/v1/predictions/latest?node_id=GLOBAL&limit=250` — historial de predicciones (por defecto 200 filas, máximo 500).

La **frecuencia de nuevos puntos** en el gráfico la marca el **worker** (`WORKER_INTERVAL_SEC` en `docker-compose.yml`, p. ej. 45 s en demo): cada ciclo inserta una fila en `predictions` si hay datos suficientes.

### 6. Orden mínimo para ver stack + Dash en local

1. Pasos del **§2** (compose arriba).  
2. **§4** (seed ≥1200 filas recomendado si prueba corta).  
3. Esperar al worker o `docker compose restart worker`.  
4. Comprobar `curl -s http://localhost:8000/health` y predicciones:  
   `curl -s -H 'X-API-Key: devkey' 'http://localhost:8000/api/v1/predictions/latest?node_id=GLOBAL'`.  
5. **§5** (Dash en otra terminal).

---

## Anexos en repositorio

| Anexo | Ruta | Contenido |
|-------|------|-----------|
| A | `anexos/A_zonificacion_amenaza/` | GeoJSON de amenaza, eventos ilustrativos, `mapa_amenaza.html` |
| B | — | Omitido (sin esquemático de circuitos) |
| C | `anexos/C_diagramas_mermaid/` | Diagramas `.mmd` + `render_diagrams.sh` |
| D | `anexos/D_modelo_tft/` | Código TFT, ETL IDEAM/SIMMA (stubs), notebook |
| E | `anexos/E_rutas_evacuacion/` | GeoJSON rutas 1–3, `mapa_rutas_evacuacion.html` |
| F | `anexos/F_protocolo_radio/` | Radio Nuevo Milenio 101,4 FM y Baofeng UV-5R |

---

## Niveles de alerta (Tabla 7)

| Nivel | Probabilidad TFT | Color | Acción |
|-------|------------------|-------|--------|
| 1 | *P* < 0,30 | Verde | Monitoreo rutinario |
| 2 | 0,30 ≤ *P* < 0,60 | Amarillo | SMS + WhatsApp al líder |
| 3 | 0,60 ≤ *P* < 0,80 | Naranja | Protocolo preventivo |
| 4 | *P* ≥ 0,80 | Rojo | Evacuación inmediata + OGRD |

La histéresis está implementada en `anexos/D_modelo_tft/src/tft_model/alert_levels.py`.

---

## Estructura del repositorio

```
├── README.md
├── LICENSE
├── docker-compose.yml
├── Dockerfile
├── scripts/
├── docs/
├── anexos/
├── backend/
├── alerting/
├── dashboard/
├── firmware/
├── capacitacion/
└── .github/workflows/ci.yml
```

---

## Referencias (APA 7, selección del informe)

- AliExpress. (2026, 10 de mayo). Cotización sensores LVDT y pluviómetros. https://www.aliexpress.com  
- Alcaldía de Soacha. (2023). *Plan municipal de gestión del riesgo de desastres*.  
- DANE. (2018). Censo Nacional de Población y Vivienda — Soacha. https://www.dane.gov.co  
- DIAN. (2022). Arancel de Aduanas de Colombia. https://www.dian.gov.co  
- dolarhoy.co. (2026, 10 de mayo). TRM $3.747 COP/USD. https://www.dolarhoy.co  
- IDEAM. (s. f.). FEWS y curvas IDF. http://www.ideam.gov.co  
- Lim, B., Arık, S. Ö., Loeff, N., & Pfister, T. (2021). Temporal Fusion Transformers for interpretable multi-horizon time series forecasting. *International Journal of Forecasting*, 37(4), 1748–1764. https://doi.org/10.1016/j.ijforecast.2021.03.012  
- MINTIC. (2010). Resolución 415 de 2010. https://www.mintic.gov.co  
- SGC. (2022). Inventario SIMMA. http://simma.sgc.gov.co  
- Unit8 Co. (2023). Darts — TFTModel. https://unit8co.github.io/darts/  
- UNGRD. (2016, 2017, 2018). Guías y atlas de riesgo.  
- Zhang, D., et al. (2022). Capture and prediction of rainfall-induced landslide warning signals… *Sensors*, 22(16), 6240. https://doi.org/10.3390/s22166240  

---

## Declaración de uso de inteligencia artificial

El informe original declara asistencia de IA para corrección gramatical y verificación de costos, sin generación de contenidos técnicos sustitutivos. En **este repositorio**, asistentes de código apoyaron la implementación de software, documentación técnica reproducible y pruebas automatizadas; las decisiones de diseño, umbrales y citas institucionales provienen del documento SAT-ViRe y fuentes públicas citadas. Las coordenadas cartográficas y rutas requieren **validación de campo** con el PMGRD de Soacha (2023) y IGAC antes de uso operativo.

---

## Créditos de equipo

- Helmut Chaparro Sandoval — ingeniería electrónica  
- Laura Daniela Ramírez Russi — economía  
- Angélica Sofía Racini Meza — ingeniería ambiental  

---

## Licencia

MIT (`LICENSE`). Los datos oficiales IDEAM/SGC/DANE conservan sus propias licencias y condiciones de uso.
