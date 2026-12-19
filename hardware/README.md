# Hardware: parts, wiring and bench test

**Status: designed, not built.** No one on the team is building boards (FINAL_PLAN section 9). The firmware in [`firmware/`](../firmware) is written for these parts. It compiles with PlatformIO but is untested on boards. There are no build photos.

### Optional VehiLink LR V3 bench kit

[Browse the source and setup](vehilink-lr-v3/) · [Download the kit](vehilink-lr-v3/VehiLink_LR_V3.zip?raw=true) · [Offline test report](vehilink-lr-v3/results/VehiLink_Test_Results.html)

V3 is a separate review prototype for the ESP32 upgrade. Its 96-byte signed packets require other enrolled V3 devices. The submission firmware in `firmware/retrofit` and `firmware/sign` uses M1 and cannot exchange alerts with V3. Keep the wiring separate too. The V3 button uses GPIO4 and its LoRa receiver uses a dedicated module. The parts totals below describe the original design.

Download the HTML file and open it locally to try the NH-503 demo. Its 40 km/h setting is simulated. Live speed limits remain disabled. The V3 host tests ran, but a Windows toolchain issue blocked the full V3 firmware build. Reception, range and delivery in vehicles still need hardware tests.

## Parts and prices

Prices seen on 18 Dec 2026 at Indian retail shops (links in [docs/SOURCES.md](../docs/SOURCES.md)). "Not checked" means we have no price with a source.

### C. ESP32 retrofit box (one per vehicle)

| Part | Price (INR) | Shop |
|---|---|---|
| ESP32 38-pin DevKit (ESP32-WROOM-32) | 412 | Robocraze |
| 0.96" SSD1306 OLED, I2C | 167 | Robocraze |
| Active buzzer module, 3.3 to 5 V | 27 | Robocraze |
| NEO-6M GNSS module (optional; the bench test uses a button instead) | 286 | Robocraze |
| Push button, wires, enclosure, 12 V to 5 V car adapter | not checked | |
| **Priced parts, without GNSS / with GNSS** | **606 / 892** | |

### A and B. Radar sign unit and recheck unit (one each per site)

| Part | Price (INR) | Shop | Notes |
|---|---|---|---|
| ESP32 38-pin DevKit | 412 | Robocraze | |
| HLK-LD2451 24 GHz radar | 876 incl. GST | Hubtronics | range 30 to 70 m from users' reports, not measured |
| Waveshare Core1262-HF (SX1262 LoRa, 868 MHz band) | 775 | Robocraze | out of stock on 18 Dec |
| P10 red LED panel, 32 x 16 | 590 incl. GST | Hubtronics | sign unit only; firmware drives a lit "SLOW DOWN" panel through a MOSFET and a TM1637 speed display, not the P10 yet |
| 5 W, 12 V solar panel | 759 | Quartz Components | |
| 12 V 1.3 Ah lead-acid battery | 727 | Robocraze | or a 12 V 1200 mAh Li-ion pack with BMS, 389 |
| Charge controller, TM1637 display, MOSFET, pole mount, enclosure, calibration | not checked | | |
| **Priced parts, sign unit / recheck unit (no LED panel)** | **4,139 / 3,549** | | power sizing not checked |

The recheck unit is the same box without the sign. Installed cost per site (mounting, calibration, maintenance) is not estimated yet.

## Wiring

### Retrofit box (`firmware/retrofit`)

| From | To | Note |
|---|---|---|
| OLED VCC, GND | ESP32 3V3, GND | |
| OLED SDA, SCL | ESP32 GPIO 21, GPIO 22 | default I2C pins |
| Buzzer module VCC, GND, IN | ESP32 5V (VIN), GND, GPIO 25 | the module has its own transistor |
| Button | ESP32 GPIO 0 (BOOT) and GND | internal pull-up |
| NEO-6M TX (optional) | ESP32 GPIO 16 | not used by the firmware yet |

### Sign unit (`firmware/sign`)

| From | To | Note |
|---|---|---|
| Radar TX, RX | ESP32 GPIO 16 (RX2), GPIO 17 (TX2) | firmware reads ASCII "speed,distance" lines; the LD2451 binary frame parser is not written |
| SX1262 NSS, SCK, MOSI, MISO | ESP32 GPIO 5, 18, 23, 19 | VSPI |
| SX1262 DIO1, RESET, BUSY | ESP32 GPIO 33, 32, 27 | |
| TM1637 CLK, DIO | ESP32 GPIO 13, 14 | |
| MOSFET gate (panel) | ESP32 GPIO 26 | logic-level N-MOSFET, 12 V panel on the drain |

## Bench test (not run)

Two retrofit boxes, no router, no internet. Press the button on one at least 100 times; log both serial ports on one laptop; then:

```bash
python hardware/bench_log.py sender.log receiver.log --case "direct, one hop"
```

writes a row to `results/bench.csv` (sent, received, missed, duplicates, expired, latency). Repeat with an expired alert (lifetime 0), a repeated sequence number, and the receiver unplugged. A two-board test is a one-hop test, not a mesh.

## Safety

5 V and 12 V only. The sign runs from its own solar panel and battery; the retrofit box from the car's 12 V socket through a fused adapter. LoRa transmit power is set to 14 dBm (25 mW conducted; antenna gain must keep e.r.p. within 25 mW), the limit for non-specific short-range devices in the DoT rule. That row (Table I) expects frequency hopping, and the better-fitting Table II needs adaptive power control, which the firmware does not have yet; see the README's radio rules and docs/SOURCES.md.
