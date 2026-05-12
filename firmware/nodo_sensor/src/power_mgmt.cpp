#include "power_mgmt.h"
#include "config.h"

void powerSetup() { pinMode(PIN_BATTERY_ADC, INPUT); }

float readBatteryVoltage() {
  int raw = analogRead(PIN_BATTERY_ADC);
  float v = raw * (3.3f / 4095.0f) * 4.2f;  // divisor resistivo externo requerido
  return v;
}
