// Radar sign unit (FINAL_PLAN S3). Warns at once: every vehicle is tracked (firmware/common/tracker.h)
// and measured once at the measurement line; one over the limit lights the "SLOW DOWN" panel. The
// display shows that driver's speed only when that vehicle is alone in the zone; with two or more
// (two abreast, a close follower) it shows "----", because a number could belong to anyone. Also sends
// a Medium-priority speed advisory over LoRa (SX1262, 866 MHz) to the next unit. Compiles; untested on hardware.
//
// Radar input: the HLK-LD2451's binary frame format has not been checked against its manual, so this
// firmware reads one ASCII line per radar frame on the radar UART, one "<speed km/h>,<distance m>" pair
// per target separated by ';' (a USB-serial adapter can feed them for a bench test). Replacing
// readRadar() with the real frame parser is open work; the tracker does not change.
#include <Arduino.h>
#include <RadioLib.h>
#include <TM1637Display.h>

#include "alert.h"
#include "tracker.h"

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
// Tracking (docs/ASSUMPTIONS.md, radar sign tracker): the LD2451 gives no target IDs, so the sign keeps its own.
constexpr float TRACK_GATE_M = 4.0;        // a 100 km/h vehicle moves 2.8 m between 10 Hz frames
constexpr float TRACK_SPEED_GATE_KMH = 8.0;
constexpr uint32_t TRACK_DROP_MS = 1000;
constexpr float DUTY_CYCLE = 0.01;         // our own limit, the stricter of G.S.R. 853(E) Tables I and II (docs/SOURCES.md); no adaptive power control yet
constexpr uint32_t AIRTIME_WINDOW_MS = 3600000;  // judged over an hour
// SX1262 on the VSPI bus: NSS, DIO1, RESET, BUSY
SX1262 radio = new Module(5, 33, 32, 27);
TM1637Display display(PIN_DISP_CLK, PIN_DISP_DIO);
uint32_t unitId;
uint16_t seq = 0;
uint32_t signUntil = 0;
int32_t shownTrack = -1;    // the track whose speed is on the display, or -1 for none or "----"
tracker::Tracker tracks({MEASURE_M, TRACK_GATE_M, TRACK_SPEED_GATE_KMH, TRACK_DROP_MS});
const uint8_t DASHES[] = {SEG_G, SEG_G, SEG_G, SEG_G};
uint32_t airtimeUsedMs = 0, windowStartMs = 0;

// Reads one frame; returns false if no line is waiting. `n` approaching targets are written to `r`.
bool readRadar(tracker::Reading* r, uint8_t& n) {
  if (!Serial2.available()) return false;
  String line = Serial2.readStringUntil('\n');
  n = 0;
  int start = 0;
  while (start < (int)line.length() && n < tracker::MAX_TRACKS) {
    int end = line.indexOf(';', start);
    if (end < 0) end = line.length();
    String pair = line.substring(start, end);
    int comma = pair.indexOf(',');
    if (comma > 0) {
      float speed = pair.substring(0, comma).toFloat(), distance = pair.substring(comma + 1).toFloat();
      if (speed > 0) r[n++] = tracker::Reading{speed, distance};
    }
    start = end + 1;
  }
  return true;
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
  // Airtime budget: skip the LoRa advisory (the sign still lights) if it would pass 1% this hour.
  if (millis() - windowStartMs > AIRTIME_WINDOW_MS) { windowStartMs = millis(); airtimeUsedMs = 0; }
  uint32_t onAirMs = radio.getTimeOnAir(n) / 1000;
  if (airtimeUsedMs + onAirMs > DUTY_CYCLE * AIRTIME_WINDOW_MS) {
    Serial.printf("TX,%lu,%08lx,%u,%u,skipped-duty-cycle\n", (unsigned long)millis(), (unsigned long)unitId, a.seq, alert::P_MEDIUM);
    return;
  }
  airtimeUsedMs += onAirMs;
  int state = radio.transmit(buf, n);
  Serial.printf("TX,%lu,%08lx,%u,%u,%s\n", (unsigned long)millis(), (unsigned long)unitId, a.seq,
                alert::P_MEDIUM, state == RADIOLIB_ERR_NONE ? "ok" : "fail");
}

void setup() {
  Serial.begin(115200);
  Serial2.begin(115200, SERIAL_8N1, PIN_RADAR_RX, PIN_RADAR_TX);
  Serial2.setTimeout(20);  // never stall the loop on a partial line
  pinMode(PIN_PANEL, OUTPUT);
  display.setBrightness(7);
  unitId = esp_random();
  int state = radio.begin(LORA_MHZ, LORA_BW_KHZ, LORA_SF, LORA_CR, RADIOLIB_SX126X_SYNC_WORD_PRIVATE, LORA_DBM);
  Serial.printf("BOOT,%lu,%08lx,lora=%d\n", (unsigned long)millis(), (unsigned long)unitId, state);
}

void loop() {
  tracker::Reading frame[tracker::MAX_TRACKS];
  tracker::Measurement measured[tracker::MAX_TRACKS];
  uint8_t n;
  // Each tracked vehicle is measured once, at the measurement line; warn at once if over the limit.
  if (readRadar(frame, n)) {
    uint8_t m = tracks.update(frame, n, millis(), measured);
    for (uint8_t i = 0; i < m; i++) {
      if (measured[i].speedKmh <= LIMIT_KMH) continue;
      bool wasLit = int32_t(signUntil - millis()) > 0;
      signUntil = millis() + SIGN_HOLD_MS;
      // A number only when it clearly belongs to one vehicle: alone in the zone, and not replacing
      // another driver's number that is still on the display.
      bool alone = tracks.inZone() == 1 && (!wasLit || shownTrack < 0 || shownTrack == measured[i].trackId);
      if (alone) {
        shownTrack = measured[i].trackId;
        display.showNumberDec(int(measured[i].speedKmh + 0.5f));
      } else {
        shownTrack = -1;
        display.setSegments(DASHES);
      }
      sendAdvisory(measured[i].speedKmh);
    }
  }
  bool lit = int32_t(signUntil - millis()) > 0;
  digitalWrite(PIN_PANEL, lit);
  if (!lit) {
    display.clear();
    shownTrack = -1;
  }
}
