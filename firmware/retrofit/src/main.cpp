// ESP32 retrofit box (FINAL_PLAN S1). Sends and receives hazard alerts over ESP-NOW broadcast:
// no router, no internet. The OLED shows the highest-priority alert held; the buzzer sounds for
// Highest and High, but only for an alert that is near, ahead and in this box's direction of travel
// (alert::relevance). Without a GNSS fix on both boxes nothing can be checked, so an alert is shown as
// an unverified report with no buzzer. A button sends a manual "hazard ahead" (no GNSS module on the bench).
// Serial log, one line per message, read by hardware/bench_log.py:
//   RX,<ms>,<sender hex>,<seq>,<priority>,<accepted|expired|duplicate>
//   TX,<ms>,<sender hex>,<seq>,<priority>,<ok|fail>
// Untested on hardware.
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <WiFi.h>
#include <Wire.h>
#include <esp_now.h>
#include <esp_random.h>
#include <esp_wifi.h>

#include "alert.h"

constexpr uint8_t PIN_BUTTON = 0;    // BOOT button on most DevKit boards, to GND when pressed
constexpr uint8_t PIN_BUZZER = 25;   // active 5 V buzzer through an NPN transistor (hardware/README.md)
constexpr uint8_t WIFI_CHANNEL = 1;  // all boxes on one channel (2.4 GHz channel 1)
constexpr uint16_t HAZARD_LIFETIME_DS = 50;  // 5 s, as life_high in config/default.toml
constexpr uint32_t DEBOUNCE_MS = 300;
constexpr uint32_t BEEP_MS = 150;
constexpr uint8_t BROADCAST[6] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};
constexpr uint8_t OLED_ADDR = 0x3C;
constexpr float RELEVANCE_RADIUS_M = 500.0;  // alerts.relevance_radius_m in config/default.toml
constexpr float RELEVANCE_CONE_DEG = 45.0;   // alerts.relevance_cone_deg

Adafruit_SSD1306 oled(128, 64, &Wire, -1);
alert::Receiver receiver;
uint32_t tripId;   // random per power-up, never a plate
uint16_t seq = 0;
volatile bool received = false;
uint8_t rxBuf[alert::MAX_BYTES];
// This box's GNSS position; null until the NEO-6M is read (not done yet), so every alert is unverified.
const alert::Place* myPlace = nullptr;
volatile size_t rxLen = 0;

void onReceive(const uint8_t* mac, const uint8_t* data, int len) {
  if (received || len > int(sizeof(rxBuf))) return;  // the loop hasn't taken the last one yet
  memcpy(rxBuf, data, len);
  rxLen = len;
  received = true;
}

void logLine(const char* dir, const alert::Alert& a, const char* verdict) {
  Serial.printf("%s,%lu,%08lx,%u,%u,%s\n", dir, (unsigned long)millis(), (unsigned long)a.sender, a.seq,
                alert::priorityOf(a.type), verdict);
}

void sendHazard() {
  alert::Alert a{};
  a.type = alert::HAZARD_AHEAD;
  a.sender = tripId;
  a.seq = seq++;
  a.createdMs = millis();
  a.lifetimeDs = HAZARD_LIFETIME_DS;
  // Where: no GNSS on the bench, so the flags say position and time are unknown.
  a.len = alert::encodePlace(myPlace ? *myPlace : alert::Place{0, 0, 0, 0}, a.payload);
  uint8_t buf[alert::MAX_BYTES];
  size_t n = alert::encode(a, buf);
  logLine("TX", a, esp_now_send(BROADCAST, buf, n) == ESP_OK ? "ok" : "fail");
}

const char* label(uint8_t type) {
  switch (type) {
    case alert::ONCOMING_AT_BEND: return "ONCOMING\nAT BEND";
    case alert::SLOW_VEHICLE_IN_FOG: return "SLOW CAR\nAHEAD";
    case alert::HAZARD_AHEAD: return "HAZARD\nAHEAD";
    case alert::SPEED_ADVISORY: return "SLOW\nDOWN";
    default: return "";
  }
}

void show(const alert::Alert* a) {
  oled.clearDisplay();
  oled.setCursor(0, 0);
  oled.setTextSize(a ? 2 : 1);
  // No alert held means no information, not "all clear".
  alert::Place where;
  bool relevant = a && alert::decodePlace(*a, where) &&
                  alert::relevance(&where, myPlace, RELEVANCE_RADIUS_M, RELEVANCE_CONE_DEG) == alert::RELEVANT;
  if (a && !relevant) {
    oled.setTextSize(1);
    oled.print("Unverified report:\n");
    oled.print(label(a->type));
    oled.print("\nnot checked against\nyour road.");
  } else {
    oled.print(a ? label(a->type) : "No alerts\nreceived.\nDrive with care.");
  }
  oled.display();
  // Buzzer only for a relevant Highest or High alert: a beep for a hazard on another road could cause one.
  digitalWrite(PIN_BUZZER, relevant && alert::priorityOf(a->type) <= alert::P_HIGH && (millis() / BEEP_MS) % 2);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  pinMode(PIN_BUZZER, OUTPUT);
  tripId = esp_random();
  if (!oled.begin(SSD1306_SWITCHCAPVCC, OLED_ADDR)) Serial.println("ERR,oled not found");
  oled.setTextColor(SSD1306_WHITE);
  WiFi.mode(WIFI_STA);
  esp_wifi_set_channel(WIFI_CHANNEL, WIFI_SECOND_CHAN_NONE);
  if (esp_now_init() != ESP_OK) {
    Serial.println("ERR,esp-now init failed");
    return;
  }
  esp_now_peer_info_t peer{};
  memcpy(peer.peer_addr, BROADCAST, 6);
  peer.channel = WIFI_CHANNEL;
  esp_now_add_peer(&peer);
  esp_now_register_recv_cb(onReceive);
  Serial.printf("BOOT,%lu,%08lx\n", (unsigned long)millis(), (unsigned long)tripId);
}

void loop() {
  static uint32_t lastPress = 0;
  if (digitalRead(PIN_BUTTON) == LOW && millis() - lastPress > DEBOUNCE_MS) {
    lastPress = millis();
    sendHazard();
  }
  if (received) {
    alert::Alert a;
    if (alert::decode(rxBuf, rxLen, a)) {
      // Without GNSS the boxes share no clock, so expiry is judged from receipt (docs/TRD.md section 13).
      a.createdMs = millis();
      static const char* names[] = {"accepted", "expired", "duplicate"};
      logLine("RX", a, names[receiver.accept(a, millis())]);
    } else {
      Serial.println("ERR,bad frame");
    }
    received = false;
  }
  show(receiver.top(millis()));
}
