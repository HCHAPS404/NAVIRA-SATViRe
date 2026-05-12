# Operación

## Ciclo de cinco minutos

1. El gateway inserta lecturas vía `POST /api/v1/ingest`.
2. El worker consulta la ventana móvil de 24 h mínimo, ejecuta inferencia y escribe en `predictions`.
3. El motor de alertas compara la probabilidad máxima del horizonte con los umbrales de la Tabla 7 (histéresis incluida).
4. Si cambia el nivel, el despacho emite SMS/WhatsApp según plantilla y registra `alerts`.

## Roles

- **Operador técnico**: valida Grafana, baterías de nodos y colas de alertas.
- **Líder comunitario**: confirma en campo ante nivel ≥2; activa megáfono y radio según protocolo (Anexo F).

## Calibración

Los primeros seis meses de operación deben ajustar umbrales con evidencia local (Lim et al., 2021; UNGRD, 2016). Documentar cada cambio en bitácora institucional, no solo en código.

## Respaldo

- Volúmenes Docker de TimescaleDB: política de snapshot diario recomendada.
- Modelo versionado (`models/`): etiquetar commit y hash de dataset de entrenamiento.
