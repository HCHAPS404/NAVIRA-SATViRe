#include "lvdt.h"
#include "config.h"

static constexpr int SAMPLES = 32;

void lvdtSetup() { pinMode(PIN_LVDT_ADC, INPUT); }

float lvdtReadMillimeters() {
  long acc = 0;
  for (int i = 0; i < SAMPLES; ++i) {
    acc += analogRead(PIN_LVDT_ADC);
    delayMicroseconds(200);
  }
  float v = (acc / float(SAMPLES)) * (3.3f / 4095.0f);
  float mm = v * (25.0f / 5.0f);  // aproximacion lineal 0-5 V -> +/-25 mm
  (void)LVDT_ADC_SCALE_MM;
  return mm;
}
