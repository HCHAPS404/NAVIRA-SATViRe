#include <Arduino.h>
#include <ArduinoJson.h>
#include "config.h"
#include "lvdt.h"
#include "lora_node.h"
#include "power_mgmt.h"
#include "rain_gauge.h"

static String buildPayload(uint32_t pulses, float lvdtMm, float vbat) {
  JsonDocument doc;
  doc["node_id"] = NODE_ID;
  doc["ts_ms"] = millis();
  doc["rain_pulses"] = pulses;
  doc["rain_mm"] = pulses * TIP_MM_PER_PULSE;
  doc["lvdt_mm"] = lvdtMm;
  doc["battery_v"] = vbat;
  doc["fw"] = "0.1.0";
  String out;
  serializeJson(doc, out);
  return out;
}

void setup() {
  Serial.begin(115200);
  rainGaugeSetup();
  lvdtSetup();
  powerSetup();
  if (!loraSetup()) {
    Serial.println("LoRa init fallo");
  }
}

void loop() {
  uint32_t pulses = rainPulseCount();
  float lvdt = lvdtReadMillimeters();
  float vbat = readBatteryVoltage();
  String json = buildPayload(pulses, lvdt, vbat);
  if (!loraSendJson(json.c_str())) {
    Serial.println("Envio LoRa fallo");
  } else {
    Serial.println(json);
  }
  rainPulseReset();
  delay(TX_INTERVAL_MS);
}
