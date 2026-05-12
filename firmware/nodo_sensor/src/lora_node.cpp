#include "lora_node.h"
#include <LoRa.h>
#include <SPI.h>
#include "config.h"

bool loraSetup() {
  LoRa.setPins(PIN_LORA_SS, PIN_LORA_RST, PIN_LORA_DIO0);
  if (!LoRa.begin(LORA_FREQUENCY)) {
    return false;
  }
  LoRa.setSpreadingFactor(7);
  LoRa.setSignalBandwidth(125E3);
  LoRa.setCodingRate4(5);
  return true;
}

bool loraSendJson(const char *json) {
  LoRa.beginPacket();
  LoRa.print(json);
  return LoRa.endPacket() == 1;
}
