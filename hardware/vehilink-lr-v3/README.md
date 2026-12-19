# VehiLink LR V3

Standalone source and test kit for the classic 38-pin ESP32-WROOM-32 DevKit. This revision keeps the separate SX1262 LoRa receiver and adds a local map, signed one-hop messages and a simultaneous multi-board test. Use this separate proposal for a controlled demo.

[ESP32 hardware, wiring and costs (PDF)](VehiLink_ESP32_Hardware.pdf) · [Download the original V3 kit](VehiLink_LR_V3.zip?raw=true) · [Browse the sketch](VehiLinkBox/) · [See the submission firmware](../../firmware/retrofit/)

The submission uses M1, which cannot exchange packets with V3. The kit requires separate enrolment. Keep generated identities outside the repository. The ZIP preserves the original handoff, including its original introduction. The source, test fixtures and report here match that snapshot.

**Start without hardware.** Open [the offline results](results/VehiLink_Test_Results.html) in a browser. Try 52 km/h, then Live logic, then GPS lost. Compare 20 cars starting within 5 ms and within one second. Only your browser runs the display preview. The included C++ tests exercise the device logic itself.

**Build status on 19 December 2026.** The host tests passed. The Xtensa C++ front end generated assembly for the unprovisioned box, a provisioned box and the USB sign fixture using Arduino-ESP32 4.0.0 headers. The full Arduino CLI build stopped with a Windows illegal system DLL relocation error when launching the Xtensa driver. No linked binary is included. The physical boards, flash writes, GPS, ESP-NOW PHY, LoRa and range have yet to be tested. Use no part of this prototype for driving decisions, enforcement or live road safety.

## 1. Build and demonstrate the box

1. Install the Espressif ESP32 board core 4.0.0, Adafruit SSD1306 2.5.17, Adafruit GFX 1.13.0 and Adafruit BusIO 1.17.4. Select **ESP32 Dev Module**. Keep all headers with the sketch. Starting with USB alone is sufficient for a serial demonstration.
2. For the local demo, compile `VehiLinkBox/VehiLinkBox.ino` in Arduino IDE or run `arduino-cli compile --fqbn esp32:esp32:esp32 VehiLinkBox`. Verify the board and port before uploading. The empty default identity deliberately disables authenticated traffic. The board may show KEY? until provisioned.
3. Open serial at 115200 baud. Send `?` to inspect status, then `T` for a ten-second local demo. The serial log should show the sequence 36 → 52 → 38 km/h with a simulated 40 km/h limit. The display labels DEMO. A visual warning starts above the limit and a chirp becomes eligible after two consecutive above-limit fixes. T exits early. Manual sending is blocked during the demo. Received messages can still be processed in the background.
4. For real radio testing, make new per-device sketches as described below. All participating boxes must run V3 and share the same public roster. Flashing the same private sketch on multiple boards invalidates the test.

| Serial command | Action |
|---|---|
| ? | Inspect ID, group, key status, active profile, rate, GPS, OLED, receiver and queue flags |
| T | Toggle local speed demo. Its positions and limit never enter outbound messages |
| M | Mixed mode, the default. Immediate LR, then standard and LR copies |
| L | LR only, one requested 250 kb/s broadcast |
| N | Standard only, one requested 1 Mb/s broadcast |
| H or GPIO4 button | One signed manual hazard. At least 900 ms between events |
| A on USB sign fixture | Print a signed generic advisory in hex over USB |

The requested ESP-NOW modes use channel 1 on every board. In M the copies carry the same event ID. Their retry windows are 35–185 ms and 215–415 ms after creation. The sender waits for the previous callback and stops scheduling at 450 ms. A callback timeout disables further transmission until a restart. Inspect DONE, WARN, ERR and receiver logs. The configuration result and a successful send callback cannot tell you how many listeners received the packet.

### Bench pin map

Use USB bench power and compatible 3.3 V logic. Disconnect power before wiring. Keep the unit off the vehicle power bus. An automotive installation needs a separately reviewed power supply, enclosure, mounting and RF design.

| Module | Signals on this board |
|---|---|
| 128 × 64 SSD1306, address 0x3C | SDA 21, SCL 22 |
| NEO-6M or compatible GPS | GPS TX to GPIO16, 9600 baud, UART2 TX 17 reserved. Use checksum-bearing RMC and GGA at 1 Hz |
| Active buzzer with transistor driver | Active-high input 25. Avoid a bare magnetic buzzer on a GPIO |
| Normally open button | GPIO4 to ground, internal pull-up |
| Waveshare Core1262-HF | SCK 18, MISO 19, MOSI 23, CS 26, DIO1 33, reset 32, BUSY 27, RXEN 13, TXEN 14 |
| Antennas | DevKit PCB antenna for ESP-NOW, separate 866 MHz antenna for LoRa, satellite patch facing skyward |

Use a common ground. Before powering an SX1262, verify the exact breakout and switch truth table. The existing driver assumes RXEN low, TXEN high for receive and a DIO3-controlled 1.8 V TCXO. A revision mismatch needs driver changes. For a USB-only build without that breakout, you can set `radio.ok=false;` in place of `radio.begin();` in App.h before provisioning.

## 2. Offline speed limits

GPS obtains position, ground speed, course and UTC locally. The box needs satellite reception. It needs no phone, cellular data, Wi-Fi access point or online map service. With poor sky visibility or a cold start, wait for a new fix. The parser pairs valid GGA and RMC sentences for the same second. It requires at least five satellites, HDOP above zero and at most 2.5, and age below 2.2 s. A stale fix clears the speed and limit. A signed report by itself cannot trigger a personal speeding warning.

| Table | Data and behaviour |
|---|---|
| DemoRoads.h | 42 directional segments on NH-503 near Una. Only T uses the fixed date, sample speeds, first-segment midpoint and 40 km/h assumption |
| Roads.h | 68 geometry records, including NH-503 and NH-5. All 68 have unknown limits. Real fixes use this table alone and show LIMIT -- where no verified limit exists |

The firmware carries constant arrays in the firmware image. No geographic database download is required in the car. The project road remains demo-only. No official posted speed has been confirmed. The NH-5 OpenStreetMap hint is also excluded. The matcher checks heading within 30 degrees, a 12 m corridor, date and direction, with speed at least 8 km/h. Ambiguity between different applicable limits, an unknown applicable record or a date outside validity suppresses the limit. A simple line match cannot resolve every service road, parallel lane or overpass.

To reproduce the supplied tables in the extracted VehiLink directory with Python 3.11 or newer, run

```sh
python tools/corridor.py build maps/review.csv VehiLinkBox/Roads.h
python tools/corridor.py demo VehiLinkBox/DemoRoads.h
```

For a separate future pilot, make a private copy first. `python tools/corridor.py draft maps/new.csv` exports blank review rows. Keep geometry and direction intact. Only after checking a current posted sign or road-authority source for that specific section, a reviewer can mark status verified, fill posted_kmh, checked and expires in YYYY-MM-DD format, evidence reference and reviewer. The guard accepts a date difference of 0 to 90 days as a pilot setting. It checks the fields, while a person must confirm the evidence. Rebuild, provision and reflash the updated copy. There is no remote map update service. See [map sources](maps/NOTICE.md).

## 3. Enrol a private test group

In a Python 3.11+ environment, install the two Python dependencies. Use a fresh local directory outside the extracted kit, outside synced folders and outside source control. For example, from PowerShell

```powershell
python -m pip install -r requirements.txt
python tools/provision.py "$env:LOCALAPPDATA\VehiLinkBench01" --cars 3
```

The generator makes a different private key and complete public roster for each car plus one roadside fixture. The car folders contain VehiLinkBox sketches. Compile and flash the correct sketch for each numbered car. Check AUTH,1 and inspect key=1, now=1, rateOK=1 and the shared group by sending ?. Each ID should be different. The camera-free system has no automatic enrolment. Supported group size is 2–127 cars plus one sign. One broadcast can reach many enrolled listeners. No pairing table of active cars is necessary. Unrelated ESP32s and the earlier unsigned boxes are excluded.

Position sharing is **off by default**. With it off, a signed car report can appear as REPORT ? with no hazard chirp. To evaluate location-based warnings with consenting test operators, generate a different group with `--include-position`. A fresh moving fix can then add location and heading to manual events. There are no continuous position beacons. The receiver checks for a timed report from 10–500 m ahead, within a 45° forward cone, with sender heading within 45° of its own course. Both need usable moving fixes. A location filter of 500 m is just a software condition. Physical range has not been measured. This filter can miss hazards on a bend or oncoming traffic. It is a bench experiment.

### Message format and remaining risks

* Every VL3 frame has a 32-byte signed body and a 64-byte P-256 ECDSA signature over SHA-256. The device uses PSA Crypto. The host checks independent Python signatures with OpenSSL 3. The body includes the version, kind, flags, heading, group, sender, monotonic sequence, UTC and optional coordinates. Multi-byte body values use little-endian order. Signature scalars r and s use 32-byte big-endian values.
* The car accepts enrolled car messages on ESP-NOW and a generic advisory from the enrolled sign over raw LoRa. The button sends a manual hazard. The sign can never set a personal speed limit. A verified identity cannot establish whether a report is true. The stable ID, radio metadata and any shared position are observable. There is no encryption or automatic forwarding.
* With comparable UTC the validity window is five seconds and future tolerance is one second. Without usable time, a previously unseen signed report could be old. It stays generic and quiet for at most five seconds after receipt. Repeated or older counters are rejected. The receiver rate limit is 750 ms per sender. It retains 12 display entries and shows one highest-priority alert. Acceptance does not mean every event was separately displayed.
* The device stores high-water counters in NVS before accepting a message or sending a newly numbered event. The host test uses a simulated persistent store. Erasure or rollback can destroy replay history. A sender reset after erasing NVS can leave peers rejecting its events. Regenerate all test identities together after a storage wipe. Provisioning embeds secrets in each private source folder and compiled binary. Never share either. Keep the USB fixture private too. Before deployment, address secure key storage, enrolment and revocation, flash wear, overload, clock trust, privacy, independent review and field validation.

### LoRa integration boundary

The receiver uses raw LoRa at 866 MHz, SF7, 125 kHz bandwidth, coding 4/5, explicit header, CRC, normal IQ, eight-symbol preamble and sync 0x12. The supplied sign sketch emits SIGN followed by a comma and 192 hexadecimal characters over USB only. It has no RF transmitter code. A separate approved test source would need to decode the hex and send the exact 96 binary bytes with the matching radio profile. Recheck airtime and applicable permissions before any transmission. The older unsigned sign payload will be ignored. Only the host’s signed-advisory path has been exercised.

## 4. Measure simultaneous delivery

Use a closed, stationary bench with three enrolled boards. Close other serial monitors and replace the sample ports below with the actual USB ports. Only run the recorder with the intended test devices connected. It sends H repeatedly. Do not run this around road users.

```sh
python tools/field.py record baseline COM7 COM8 COM9 --rounds 20 --senders first --mode M
python tools/field.py record burst COM7 COM8 COM9 --rounds 20 --senders all --mode M
python tools/field.py score burst
```

Repeat in new directories for L and N. The first run has 40 planned sender–listener pairs. The second has 120. The recorder opens one file per box, sends near-simultaneous commands using a host barrier and includes missed triggers in the denominator. USB start times can differ. No claim of strict radio synchrony is made. Compare accepted_pct with all_other_listeners_pct. Check planned, issued and queued counts, any ERR or WARN messages, overflow counters and each receiver. Inspect the saved logs for resets or missing final status. Keep failed trials. No real serial session has been run here.

For parked vehicles with separate laptops, capture one complete 115200-baud log per box. Use one sender and keep every listening file, including silent ones. For example, `node tools/fleet.cjs tx.txt rx1.txt rx2.txt` reports results for logged sender events. Separately note any attempted triggers that never produced EVENT. The multi-port Python logger handles this automatically. After the bench test, compare 50, 100, 250 and 500 m under clear and obstructed conditions at a permitted test site. Use the same location, mounting, channel and number of attempts across profiles. Log GPS and LoRa checks separately. No distance guarantee follows from the software tests.

## 5. Reproduce the software checks

Use Python 3.11+, cryptography, a C++17 compiler named g++, POSIX threads and OpenSSL 3 headers and libcrypto. The physical logging utility also needs pyserial. Node.js is only for the separate one-sender scorer.

```sh
python tests/test_tools.py
python tests/test_signed.py
g++ -std=c++17 -O2 tests/check.cpp -o checks
./checks
python tests/contention.py
```

The signed test uses fresh in-memory keys. The 51 additional checks include legacy M1 regression cases enabled only for that host test. The V3 firmware refuses M1. The contention script generates a reproducible overlap model with seed 9473 and 1,000 trials per case. It cannot predict RF range or delivery to individual cars. See [raw rows](results/contention.csv) and [verification notes](results/verification.txt).

### Engineering references

[Espressif ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/network/esp_now.html) · [NVS](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/storage/nvs_flash.html) · [PSA signatures](https://arm-software.github.io/psa-api/crypto/1.2/api/ops/sign.html) · [Waveshare breakout](https://www.waveshare.com/wiki/Core1262-868M)
