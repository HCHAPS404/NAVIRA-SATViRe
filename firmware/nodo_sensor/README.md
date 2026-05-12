# Firmware nodo SAT-ViRe (ESP32 + LoRa)

Proyecto **PlatformIO** (`platformio.ini`). Objetivo: muestrear pluviómetro por interrupción GPIO con *debounce*, LVDT por ADC promediado y transmitir JSON por LoRa 868 MHz cada cinco minutos.

## Pines (orientativos)

| Señal | GPIO |
|-------|------|
| Pulso pluviómetro | 27 (pull-up interno) |
| ADC LVDT | 35 |
| LoRa SS / RST / DIO0 | 5 / 14 / 2 |
| Batería (divisor externo) | 33 |

## Comandos

```bash
cd firmware/nodo_sensor
pio run -t upload
pio device monitor
```

`USE_LORA_AES=0` por defecto: habilite cifrado en producción tras validar claves y *packaging* legal de telecomunicaciones.
