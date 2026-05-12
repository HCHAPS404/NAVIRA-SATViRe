# Gateway SAT-ViRe

El script `lora_packet_forwarder.py` recibe líneas JSON (stdin) y las reenvía a `POST /api/v1/ingest`.

Ejemplo:

```bash
echo '{"node_id":"NODO-01","rain_mm":1.0,"lvdt_mm":0.2}' | \
  SATVIRE_API_URL=http://localhost:8000 SATVIRE_API_KEY=devkey \
  python3 lora_packet_forwarder.py
```

En producción, integrar con el *packet forwarder* del SX1302 según documentación Semtech.
