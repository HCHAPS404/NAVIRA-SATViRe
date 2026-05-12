#!/usr/bin/env python3
"""
Reenvio de paquetes LoRaWAN / LoRa a la API SAT-ViRe.

En produccion el concentrador SX1302 entrega frames JSON via packet_forwarder;
aqui se simula recepcion UDP o lectura desde stdin para pruebas de laboratorio.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request


def forward(payload: dict, api_url: str, api_key: str) -> None:
    data = json.dumps({"readings": [payload]}).encode("utf-8")
    req = urllib.request.Request(
        api_url.rstrip("/") + "/api/v1/ingest",
        data=data,
        headers={"Content-Type": "application/json", "X-API-Key": api_key},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310
        _ = resp.read()


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--api-url", default=os.environ.get("SATVIRE_API_URL", "http://localhost:8000"))
    p.add_argument("--api-key", default=os.environ.get("SATVIRE_API_KEY", "devkey"))
    args = p.parse_args()
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            payload = json.loads(line)
            forward(payload, args.api_url, args.api_key)
            print("ok", int(time.time()))
        except Exception as exc:  # pragma: no cover
            print("error", exc, file=sys.stderr)


if __name__ == "__main__":
    main()
