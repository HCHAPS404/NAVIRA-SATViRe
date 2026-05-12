# Arquitectura del SAT-ViRe

El sistema SAT-ViRe (Sistema de Alerta Temprana para Villarrica) opera como cadena modular: captura en campo, transporte LoRaWAN, persistencia temporal y modelo de predicción, despacho de alertas y visualización.

## Componentes

1. **Nodos de campo** (`firmware/nodo_sensor/`): ESP32 con módulo LoRa SX1276, lectura de pluviómetro de balancín (GPIO) y LVDT (ADC), empaquetado JSON cada cinco minutos.
2. **Gateway** (`firmware/gateway/`): Raspberry Pi 4B con concentrador SX1302; reenvío seguro hacia la API.
3. **API y almacenamiento** (`backend/`): Flask 3.x, TimescaleDB (hipertablas para lecturas, predicciones y alertas).
4. **Motor de inferencia** (`backend/inference_service/`): worker periódico que invoca el paquete `tft_model` (Anexo D) y escribe probabilidades y niveles de alerta (Tabla 7 del informe técnico).
5. **Despacho** (`alerting/`): SMS y WhatsApp (Twilio), plantillas por nivel, registro de idempotencia.
6. **Tableros** (`dashboard/`): Plotly Dash para operación comunitaria; Grafana para supervisión técnica.

Los diagramas Mermaid del Anexo C documentan flujos y secuencias sin sustituir el esquemático de hardware (Anexo B, fuera de alcance de este repositorio).

## Decisiones de diseño

- **Horizonte de predicción**: configurable; el informe cita 6–24 h. El entrenamiento por defecto usa ventanas acotadas para viabilidad en CPU; producción debe alinear `output_chunk_length` con el horizonte institucional.
- **Datos**: arranque con serie sintética calibrada a umbrales de precipitación del contexto (25 mm/h, 80 mm/24 h). El módulo ETL del Anexo D admite sustitución por FEWS-IDEAM e inventario SIMMA cuando exista acceso contractual y técnico.

## Referencias

Ver `README.md` y el informe SAT-ViRe (PDF) para citas SGC, UNGRD, Lim et al. (2021) y Zhang et al. (2022).
