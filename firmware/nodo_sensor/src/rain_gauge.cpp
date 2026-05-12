#include "rain_gauge.h"
#include "config.h"

static volatile uint32_t pulseCount = 0;
static uint32_t lastIsrMs = 0;

static void IRAM_ATTR onRainPulse() {
  uint32_t now = millis();
  if (now - lastIsrMs > 40) {  // debounce ms
    pulseCount++;
    lastIsrMs = now;
  }
}

void rainGaugeSetup() {
  pinMode(PIN_RAIN_GPIO, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_RAIN_GPIO), onRainPulse, FALLING);
}

void rainGaugeLoop() {}

uint32_t rainPulseCount() {
  return pulseCount;
}

void rainPulseReset() {
  noInterrupts();
  pulseCount = 0;
  interrupts();
}
