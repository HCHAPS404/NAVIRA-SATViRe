#pragma once

// Asignacion de pines orientativa (validar contra PCB definitiva).
constexpr int PIN_RAIN_GPIO = 27;   // GPIO con pull-up interno (34/35 son solo ADC)
constexpr int PIN_LVDT_ADC = 35;
constexpr int PIN_LORA_SS = 5;
constexpr int PIN_LORA_RST = 14;
constexpr int PIN_LORA_DIO0 = 2;
constexpr int PIN_BATTERY_ADC = 33;

constexpr float LVDT_ADC_SCALE_MM = 0.0122f;  // calibrar en taller
constexpr float TIP_MM_PER_PULSE = 0.2f;

constexpr uint32_t TX_INTERVAL_MS = 300000;  // 5 minutos
constexpr uint32_t SLEEP_US = TX_INTERVAL_MS * 1000UL;

constexpr long LORA_FREQUENCY = 868E6;

#ifndef NODE_ID
#define NODE_ID "NODO-01"
#endif
