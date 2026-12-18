// Radar sign unit (FINAL_PLAN S3). Warns at once: the first radar reading over the limit lights
// the "SLOW DOWN" panel and shows the driver's speed. Also sends a Medium-priority speed advisory
// over LoRa (SX1262, 866 MHz) to the next unit. Compile-only; untested on hardware.
//
// Radar input: the HLK-LD2451's binary frame format has not been checked against its manual, so this
// firmware reads ASCII lines "<speed km/h>,<distance m>\n" on the radar UART (a USB-serial adapter can
// feed them for a bench test). Replacing readRadar() with the real frame parser is open work.
#include <Arduino.h>
#include <RadioLib.h>
#include <TM1637Display.h>

#include "alert.h"

constexpr float LIMIT_KMH = 40.0;          // rules.limit_kmh in config/default.toml (placeholder limit)
constexpr float MEASURE_M = 40.0;          // stretch.measure_offset_m: measure 40 m before the sign
constexpr uint32_t SIGN_HOLD_MS = 4000;    // stretch.sign_hold_s
constexpr uint16_t ADVISORY_LIFETIME_DS = 100;  // 10 s, life_medium
constexpr float LORA_MHZ = 866.0;          // inside 865 to 867 MHz (docs/SOURCES.md, DoT rule)
constexpr float LORA_BW_KHZ = 125.0;
constexpr uint8_t LORA_SF = 7;
constexpr uint8_t LORA_CR = 5;             // 4/5
constexpr int8_t LORA_DBM = 14;            // below the rule's power limit (docs/SOURCES.md)
constexpr uint8_t PIN_PANEL = 26;          // MOSFET gate for the "SLOW DOWN" LED panel
constexpr uint8_t PIN_DISP_CLK = 13, PIN_DISP_DIO = 14;  // TM1637 4-digit display (18, 19 are SPI)
constexpr uint8_t PIN_RADAR_RX = 16, PIN_RADAR_TX = 17;
// SX1262 on the VSPI bus: NSS, DIO1, RESET, BUSY
SX1262 radio = new Module(5, 33, 32, 27);
TM1637Display display(PIN_DISP_CLK, PIN_DISP_DIO);
uint32_t unitId;
uint16_t seq = 0;
uint32_t signUntil = 0;

bool readRadar(float& speedKmh, float& distanceM) {
  if (!Serial2.available()) return false;
  String line = Serial2.readStringUntil('\n');
  int comma = line.indexOf(',');
  if (comma < 0) return false;
  speedKmh = line.substring(0, comma).toFloat();
  distanceM = line.substring(comma + 1).toFloat();
  return speedKmh > 0;
}

void sendAdvisory(float speedKmh) {
  alert::Alert a{};
  a.type = alert::SPEED_ADVISORY;
  a.sender = unitId;
  a.seq = seq++;
  a.createdMs = millis();
  a.lifetimeDs = ADVISORY_LIFETIME_DS;
  a.len = 2;
  a.payload[0] = uint8_t(speedKmh);
  a.payload[1] = uint8_t(LIMIT_KMH);
  uint8_t buf[alert::MAX_BYTES];
  size_t n = alert::encode(a, buf);
  int state = radio.transmit(buf, n);
  Serial.printf("TX,%lu,%08lx,%u,%u,%s\n", (unsigned long)millis(), (unsigned long)unitId, a.seq,
                alert::MEDIUM, state == RADIOLIB_ERR_NONE ? "ok" : "fail");
}

void setup() {
  Serial.begin(115200);
  Serial2.begin(115200, SERIAL_8N1, PIN_RADAR_RX, PIN_RADAR_TX);
  pinMode(PIN_PANEL, OUTPUT);
  display.setBrightness(7);
  unitId = esp_random();
  int state = radio.begin(LORA_MHZ, LORA_BW_KHZ, LORA_SF, LORA_CR, RADIOLIB_SX126X_SYNC_WORD_PRIVATE, LORA_DBM);
  Serial.printf("BOOT,%lu,%08lx,lora=%d\n", (unsigned long)millis(), (unsigned long)unitId, state);
}

void loop() {
  float speed, distance;
  // Measure once per approach, at the measurement line; warn at once if over the limit.
  if (readRadar(speed, distance) && distance <= MEASURE_M && speed > LIMIT_KMH) {
    signUntil = millis() + SIGN_HOLD_MS;
    display.showNumberDec(int(speed + 0.5f));
    sendAdvisory(speed);
  }
  bool lit = int32_t(signUntil - millis()) > 0;
  digitalWrite(PIN_PANEL, lit);
  if (!lit) display.clear();
}
