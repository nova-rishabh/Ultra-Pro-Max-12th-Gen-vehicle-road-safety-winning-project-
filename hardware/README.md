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

Revised 19 Dec 2026 after a design review: the 5 W panel could not carry the radar alone, and one P10 module is too small to read early enough. See [Power budget](#power-budget-sign-unit) and [Display size](#display-size-and-reading-time) below.

| Part | Price (INR) | Shop | Notes |
|---|---|---|---|
| ESP32 38-pin DevKit | 412 | Robocraze | |
| HLK-LD2451 24 GHz radar | 876 incl. GST | Hubtronics | range 30 to 70 m from users' reports, not measured; no persistent target IDs, so the sign firmware tracks targets itself (see [Radar](#radar-one-count-per-vehicle)) |
| Waveshare Core1262-HF (SX1262 LoRa, 868 MHz band) | 775 | Robocraze | out of stock on 18 Dec; carries only the 16-byte speed advisory on a warning (passes are logged on an SD card or flash and compared offline) |
| 4 x P10 red LED panel, 32 x 16, as a 2 x 2 array (64 x 32 pixels, 640 x 320 mm) | 2,360 (4 x 590) incl. GST | Hubtronics | sign unit only; 320 mm digits. The firmware still drives a TM1637 speed display as a bench stand-in; the P10 driver is open work |
| 20 W, 12 V solar panel (Microtek) | 1,439 incl. taxes | Moglix | replaces the 5 W panel; final size after the 24-hour load measurement |
| 12 V lead-acid battery, at least 10 Ah | not checked | | replaces the 1.3 Ah battery, which held about one day of radar alone; size up after the display is measured |
| Charge controller, TM1637 display, MOSFET, pole mount, enclosure, calibration | not checked | | |
| **Priced parts, sign unit / recheck unit (no LED panel), without battery** | **5,862 / 3,502** | | was 4,139 / 3,549 with the 5 W panel, 1.3 Ah battery and one P10 |

The recheck unit is the same box without the sign. Installed cost per site (mounting, calibration, maintenance) is not estimated yet.

### Power budget (sign unit)

Do not finalise the solar parts until the whole unit has been measured: log current at 12 V for 24 hours with the sign switching as in traffic. Until then, the loads we can source:

| Load | Calculation | Wh per day |
|---|---|---|
| HLK-LD2451 radar, catalogue average | 5 V x 0.107 A x 24 h | 12.84 |
| ESP32, modem sleep at 240 MHz (radio off) | 3.3 V x 30 to 68 mA x 24 h | 2.4 to 5.4 |
| SX1262 listening | 3.3 V x 4.6 mA x 24 h | 0.36 |
| **Known loads, before regulator losses** | | **15.6 to 18.6** |
| LED display | lit 47.8% of the hour in the central simulated runs; watts per module not sourced for a red P10 | measure |

| Panel | Daily yield at 4 peak-sun hours and 75% overall efficiency | Left for the display |
|---|---|---|
| 5 W (old) | 5 x 4 x 0.75 = 15 Wh | none: below the known loads |
| 20 W (new) | 20 x 4 x 0.75 = 60 Wh | 41.4 to 44.4 Wh, about 1.7 W on average, or 3.6 W while lit |

If the measured display draw is higher, dim it (P10 brightness is set by the output-enable PWM) or fit a larger panel. Battery: three cloudy days of the known loads alone need 3 x 18.6 = 56 Wh, or 112 Wh of lead-acid at 50% depth of discharge, about 12 V 9.3 Ah; hence "at least 10 Ah" before the display is added. These are illustrative figures, not a solar survey: check the site's sun hours, shade, seasons, converter losses and battery ageing.

### Display size and reading time

Legibility depends on letter height. The usual traffic-sign rule is 30 ft of legibility per inch of letter height (9.14 m per 25.4 mm, a conservative figure for a driver with 20/40 vision), and FHWA asks for at least 12-inch (305 mm) characters on changeable message signs below 45 mph. The seller's "viewed easily from 12 m" for one P10 module is not a legibility limit; LED module sheets give a similar figure as the *nearest* comfortable distance ("best viewing distance ≥ 10 m").

| Display | Digit height (10 mm pixel pitch) | Legible to |
|---|---|---|
| One P10, 32 x 16 (old) | 16 pixels, 160 mm | about 58 m |
| 2 x 2 P10, 64 x 32 (new) | 32 pixels, 320 mm | about 115 m |

The number can only appear once the radar has measured the vehicle, at the measurement line 40 m before the sign. So the reading time is set by the radar, not the display: 2.4 s at 60 km/h and 1.8 s at 80 km/h. The larger display makes the number readable for that whole stretch in glare and rain; a longer reading time needs a longer-range radar (below). The "SLOW DOWN" panel and the posted limit stay visible throughout.

### Radar: one count per vehicle

Hi-Link's LD2451 serial protocol (V1.03, Table 9) gives angle, distance, direction, speed and signal-to-noise ratio per target, but no persistent target ID. The sign firmware therefore tracks targets itself ([`firmware/common/tracker.h`](../firmware/common/tracker.h), host-tested by `tests/test_firmware.py`): each vehicle is measured once at the measurement line, so a compliant vehicle no longer hides a speeding one right behind it, and with two vehicles in the zone the display shows "----" instead of a number that could belong to either. Track swaps, merged targets, lane changes, stationary queues, metal barriers and mount angle must still be checked against independent counts on the bench.

Upgrade option: RFbeam K-MD7 (24 GHz) tracks up to 8 moving targets itself, with a typical car detection range of 150 m (datasheet). Measuring at 100 m would give 6 s of reading time at 60 km/h. Price not checked; it is considerably more expensive than the LD2451. The simulation keeps the 40 m measurement line.

## Wiring

Wiring diagrams (**design, not yet built**), drawn from the pin numbers in the firmware by `python hardware/wiring_svg.py`:

- [Retrofit box](wiring_retrofit.svg)
- [Radar sign unit](wiring_sign.svg) (the recheck unit is the same box without the panel and display)

![Retrofit box wiring](wiring_retrofit.svg)

![Sign unit wiring](wiring_sign.svg)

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
| Radar TX, RX | ESP32 GPIO 16 (RX2), GPIO 17 (TX2) | firmware reads one ASCII line per frame, "speed,distance" per target separated by ";"; the LD2451 binary frame parser is not written |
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

5 V and 12 V only. The sign runs from its own solar panel and battery; the retrofit box from the car's 12 V socket through a fused adapter. LoRa transmit power is set to 14 dBm (25 mW conducted; antenna gain must keep e.r.p. within 25 mW), the limit for non-specific short-range devices in the DoT rule. That row (Table I) expects frequency hopping, and the better-fitting Table II needs adaptive power control, which the firmware does not have yet; see the README's radio rules and docs/SOURCES.md. Before anything transmits or is installed, confirm equipment approval (type approval or self-declaration) with WPC and fixed roadside use with the road authority. The study plan is in [docs/STUDY_PROTOCOL.md](../docs/STUDY_PROTOCOL.md).
