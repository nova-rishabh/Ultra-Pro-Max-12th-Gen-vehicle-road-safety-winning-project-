# Sources

Every number we quote, with where it came from. Press reports are marked; check the primary document before a number goes in the deck. Credits for code and data are at the end.

## Road deaths
- **Use these (MoRTH 2024) in the README, deck and video.** MoRTH, *Road Accidents in India 2024* (released 15 Jun 2026): 4,87,707 accidents, 1,77,175 deaths, 4,71,441 injured. Over-speeding: 70.74% of accidents and 70.28% of deaths (1,24,522), Table 3.1. Rural areas: 1,25,422 deaths, 70.8%, Table 7.1. morth.gov.in/backend/documents/uploaded/1781177676_V1gUW8tJWT.pdf
- WHO publishes both reported and modelled road deaths for India: 153,972 reported and 216,618 estimated (95% CI 193,271 to 239,965) for 2021. WHO, Global status report on road safety 2023, country profiles, p.74 (who.int/publications/i/item/9789240087712).
- Older figures below are kept for the record; do not quote them.
- Over-speeding linked to 68.1% of road deaths in 2023: MoRTH, reported by PTI. [Add the exact PTI link and the MoRTH report.]
- Two-wheeler riders 46.2% of road deaths; rural areas 70.8%: event page, coers.iitm.ac.in/road-safety-hackathon-2027 (check the year it states).
- 70.8% of road deaths in 2024 in rural areas: MoRTH, Road Accidents in India 2024, Table 7.1 (cited in the idea presentation, p.1).
- Road traffic deaths in India, 2021: 153,972 reported; WHO estimate 216,618 (95% CI 193,271 to 239,965): WHO India country profile, 2023 (cited in the idea presentation, p.9).

## V2V in India
- Draft amendment to the Central Motor Vehicles Rules issued by MoRTH on 3 Aug 2026, 30 days for comments. Two stages: from 1 Oct 2027 for vehicles fitted with V2V (standard AIS-230); from 1 Oct 2028 for all new L, M and N category vehicles. Band 5.875 to 5.925 GHz. Press: businesstoday.in (3 Aug 2026); business-standard.com (3 Aug 2026). Industry response: 5gaa.org (26 Aug 2026). No final notification found as of 14 Dec 2026.
- Not evidence: the 8 Jan 2026 statement that V2V could cut accidents by 80% (indiatvnews.com) is a minister's claim, not a study.

## FASTag
- FASTag-only toll lanes from 15/16 Feb 2021; M and N category vehicles (four wheels or more); G.S.R. 690(E), 6 Nov 2020. Press: autocarindia.com (Feb 2021); morth.gov.in legislation page.
- 11.86 crore issued, about 5.9 crore active, Dec 2025: Rajya Sabha reply, via business-standard.com.
- Barrier-free tolling reading FASTag and plates on moving traffic: Choryasi plaza, NH-48, Gujarat, from 1 May 2026 (businesstoday.in).
- Toll-timestamp speeding fine, Mumbai-Pune Expressway, 2020: business-standard.com (20 Jul 2020).
- Hyderabad considering deducting challans from FASTag balance: trak.in (30 Aug 2026).

## Existing systems (prior art)
- TiHAN V2X testbed, IIT Hyderabad: tihan.iith.ac.in.
- Roads that Honk, Jammu-Srinagar highway (HP Lubricants): digit.in; team-bhp.com.
- IIT Mandi blind-turn warning system (2021): dailypioneer.com.
- Speed feedback signs, downstream effect: NHTSA DOT HS 813 170 (rosap.ntl.bts.gov); University of Wisconsin TOPS Lab (2012).
- Variable speed limits, Delhi-Meerut Expressway pilot from 15 Aug 2026: businesstoday.in (6 Aug 2026).
- Wrong-way detection: Connecticut DOT (2026, 300th system); Massachusetts DOT.
- Vehicles carrying roadside sensor data: Virginia Tech, symbiotic highway sensor network (2005).

## Added 15 Dec (prior-art check, see PRIOR_ART.md)
- V2V benefit scales with the square of the equipped share (20% gives 4%): US DOT, Connected Vehicle Deployment Decision Support, Summary Report, Mar 2020 (transportation.gov).
- Speed-sign "sign effectiveness" chart: All Traffic Solutions StreetSmart reporting guide (Dec 2022, via townsend.delaware.gov). Unverified.
- Drivers brake at a radar pédagogique and re-accelerate after it: French Senate report r16-644 (2016), citing a parliamentary question.
- Average-speed camera cost about £40,000 to £45,000 per fixed camera: Oxfordshire County Council paper, Sep 2021.
- E-ZPass suspensions for repeat speeders in MD, NY, PA: Washington Times, 20 Dec 2014.
- Warnings before fines by post: Minneapolis (minneapolismn.gov), Los Angeles (laist.com).
- LoRa traffic-flow detection: Asiain and Antolin, Sensors 21(2):338, 2021. Virginia DOT VTRC 21-R24, 2021.
- Roads that Honk, Jammu-Srinagar NH1: drivespark.com, 26 Apr 2017.
- Curves, potholes and steep grades 14.47% of accidents in 2023 (press, via Vikaspedia); MoRTH Road Accidents in India 2023, Table 3.5 to be read.

## Added 18 Dec for the submission (FINAL_PLAN)
- **Radio band and limits.** DoT G.S.R. 853(E), 10 Dec 2021, "Use of Low Power Equipment in the Frequency Band 865-868 MHz for Short Range Devices (Exemption from Licence) Rules, 2021". Gazette text via thc.nic.in (Central Governmental Rules), checked 19 Dec 2026. The two rows, word for word (columns: power | channel access and occupation rules | other usage restrictions):
  - Table-I, Non-Specific Short Range Devices, 865-868 MHz: "25 mW e.r.p." | "Duty cycle limit : 1%" | "FHSS; Maximum occupied bandwidth ≤ 50 kHz for 58 or more hop channels"; footnote "The duty cycle applies to the entire transmission (not to each hop channel)". EN 300 220.
  - Table-II, Tracking, Tracing and Data Acquisition Devices, 865-868 MHz: "500 mW e.r.p." | "Adaptive Power Control (APC) required and the following Duty Cycle restrictions: Duty cycle ≤ 10% for network access points; ≤ 2.5% otherwise" | "≤ 200 kHz". EN 300 220. Its note includes "Sensors (water, gas, electricity, meteorology, pollution, etc.) and actuators (controlling devices such as street or traffic lights, etc.)".
  - Our 125 kHz single-channel LoRa does not hop, so it does not clearly meet Table I; Table II fits a sign unit better but needs adaptive power control, which the firmware does not have. We use 865 to 867 MHz (866 MHz in the firmware) at 14 dBm and 1%.
- **Speed feedback signs.** NHTSA DOT HS 813 170-A, Vol. I meta-analysis (Fisher et al., Aug 2021): speeds at the sign fell 2 to 4 mph; 88.3% of sites showed fewer drivers over the limit downstream (rosap.ntl.bts.gov/view/dot/57513). Hallmark, Iowa State tech brief, Oct 2014 (FHWA-HRT-14-020 sites, 22 curves): share 5 mph or more over the limit fell 12 to 20% at the point of curvature and 20 to 28% at the centre of the curve (Table 3, 1 to 24 months after), mean speed 1.8 to 2.6 mph (cwims.intrans.iastate.edu). FHWA-HRT-14-020 (Jan 2015): crash modification factors 0.93 to 0.95 on curves (rosap.ntl.bts.gov/view/dot/36546).
- **ESP-NOW.** Espressif ESP-IDF docs, ESP-NOW: 250-byte payload (v1.0), 1470 (v2.0); default bit rate 1 Mbit/s; delivery to the application not guaranteed (docs.espressif.com, esp_now).
- **LoRa time on air.** Semtech SX1276/77/78/79 datasheet Rev. 7 (May 2020), section 4.1.1.7, the same formula as AN1200.13.
- **2028 V2V.** India's draft rule (3 Aug 2026) for newly made vehicles from 1 Oct 2028, at 5.875 to 5.925 GHz, standard AIS-230 (policyedge.in; tribuneindia.com). Not a final notification.
- **Part prices (18 Dec 2026).** Robocraze: ESP32 38-pin DevKit 412, 0.96" OLED 167, active buzzer 27, NEO-6M 286, Waveshare Core1262-HF 775 (out of stock), 12 V 1.3 Ah lead-acid 727, 12 V 1200 mAh Li-ion pack 389. Hubtronics: HLK-LD2451 876 incl. GST, P10 red 32x16 590 incl. GST. Quartz Components: 5 W 12 V solar panel 759. (robocraze.com, hubtronics.in, quartzcomponents.com product pages.)
- **Hardware revision (19 Dec 2026).** Moglix: Microtek 20 W 12 V multi-crystalline solar panel 1,439 incl. taxes (moglix.com/microtek-20w-12v-multi-crystalline-silicon-solar-panel-899-300-0212/mp/msnq94p70zwnk0). Hubtronics P10 red 32x16 product page: 320 x 160 mm, "can be viewed easily from a distance of 12 meters" outdoors (hubtronics.in/P10-led-panel-india). EagerLED P10 outdoor module specification: "Best Viewing Distance ≥10m", i.e. a nearest comfortable distance (eagerled.com, P10 Outdoor SMD3535 4S 320x160mm LED Module Specification PDF). FHWA: 30 ft of legibility per inch of letter height for static signs, and at least 12-inch characters on changeable message signs below 45 mph (MUTCD 2009 section 2L.04, mutcd.fhwa.dot.gov/HTM/2009/part2/part2l.htm). Hi-Link product catalogue: HLK-LD2451 average operating current 107 mA at 5 V. Hi-Link LD2451 serial protocol V1.03, Table 9: per-target angle, distance, direction, speed and SNR, no target ID. Espressif ESP32 datasheet: modem sleep at 240 MHz, 30 to 68 mA. Semtech SX1262 datasheet: receive current 4.6 mA (DC-DC). RFbeam K-MD7 datasheet: up to 8 tracked moving targets, typical detection 150 m for cars and 50 m for persons, 3.2 to 5.5 V (endrich.com/Datenblätter/Sensoren/K-MD7_Datasheet.pdf; mouser.in/new/rfbeam/rfbeam-k-md7-transceiver).

## Tools and credits
- PlatformIO, Apache 2.0; Arduino core for ESP32 (Espressif), LGPL-2.1; Adafruit SSD1306 and GFX, BSD; RadioLib (Jan Gromeš), MIT; TM1637Display (Avishay Orpaz), LGPL-3.0: firmware in `firmware/`, compiled only.
- SUMO, Eclipse Foundation, EPL-2.0: sumo.dlr.de.
- OpenStreetMap data, ODbL, © OpenStreetMap contributors: both road shapes (exported 15 Dec 2026) and the road search, using Geofabrik's northern India extract (download.geofabrik.de).
- Terrain Tiles on AWS (Mapzen/Tilezen, registry.opendata.aws/terrain-tiles): ground heights used to choose the curve. Not used in the simulation.
- pydeck 0.9.4, Apache 2.0: the dashboard map. Background map © CARTO, © OpenStreetMap contributors.
- OpenCV (opencv-python 5.1.0.95), Apache 2.0. Streamlit, Apache 2.0.
- Versions below are the ones we tested on Python 3.11 (licences from each package's metadata).
- SUMO 1.29.0 via `eclipse-sumo`, `libsumo` and `traci` (pip), EPL-2.0 or GPL-2.0-or-later: simulation and its Python control interface (eclipse.dev/sumo).
- Streamlit 1.68.0, Apache 2.0: the dashboard (streamlit.io).
- Altair 6.4.0 (installed with Streamlit), BSD 3-Clause: the dashboard charts (altair-viz.github.io).
- Overpass font, SIL Open Font License 1.1, from Google Fonts: the dashboard and the phone demo (overpassfont.org). Descended from the US highway sign alphabet.
- pandas 3.1.2, BSD 3-Clause: tables in the dashboard (pandas.pydata.org).
- NumPy 2.4.6, BSD 3-Clause: random numbers and maths in the simulation (numpy.org).
- Matplotlib 3.11.2, Matplotlib licence (PSF-based): experiment charts in `results/` (matplotlib.org).
- pytest 9.2.0, MIT: tests (pytest.org).
- Inter (Rasmus Andersson), SIL Open Font License 1.1, via Fontsource: the pitch deck in `deck/` (rsms.me/inter). python-pptx, MIT: builds docs/VehiLink_Pitch.pptx. Playwright's chrome-headless-shell (Chromium, BSD-3-Clause): renders the slides.
- Added 19 Dec (reproducibility pass), completing the list above:
  - Python 3.11 (PSF licence). SUMO's companion packages `sumolib` 1.29.0 and `sumo-data` 1.29.0 (EPL-2.0 or GPL-2.0-or-later), pinned in `requirements.txt` (`requirements-core.txt` holds everything except SUMO).
  - PyArrow 23.0.1, Apache 2.0: table transfer for Streamlit. Altair 6.4.0 is now pinned directly.
  - Vega, Vega-Lite and Vega-Embed (BSD 3-Clause, loaded from cdn.jsdelivr.net): render the Altair charts on the static results site (`dashboard/static_site.py`).
  - HyperFrames 0.10.43 (HeyGen), Apache 2.0, run with `npx`: renders the crossing animation in `animation/`. GSAP 3.15.0 (GreenSock standard "no charge" licence, loaded from cdn.jsdelivr.net): the animation's timeline. Node.js and its built-in test runner: `phone/rules.test.mjs`. FFmpeg (LGPL/GPL, system install): `sim/replay_video.py`.
  - Inter font (Rasmus Andersson), SIL Open Font License 1.1, from Google Fonts: the dashboard, results site and simulator. Charts in `results/` use Noto Sans (SIL OFL 1.1) when installed, else DejaVu Sans (Bitstream Vera licence, bundled with Matplotlib).
  - PlatformIO platform `espressif32@6.9.0` (Apache 2.0) and the exact library versions the firmware compiles with: Adafruit SSD1306 2.5.18, Adafruit GFX Library 1.13.0 (both BSD), RadioLib 7.8.1 (MIT), `smougenot/TM1637` (TM1637Display by Avishay Orpaz, LGPL-3.0).
  - This repository's own code is MIT-licensed (`LICENSE`). The OpenStreetMap extracts and the SUMO networks built from them stay under the ODbL.

## ESP32 retrofit in the pitch deck

- [VehiLink Box Guide, revision 01](https://github.com/nova-rishabh/Ultra-Pro-Max-12th-Gen-vehicle-road-safety-winning-project-/blob/a3c748a9789e2d517b961f716c760a023fb8c8fb/hardware/VehiLink_Box_Guide.pdf), pp. 1–5. The CAD model shows the proposed 88 × 55 × 25.5 mm box with GPS and a receive-only LoRa radio. Hardware and range tests are pending.
- The [README parts list](../README.md#5-data-and-components) gives ₹606 for the ESP32, OLED and buzzer. Adding GPS (₹286) and LoRa (₹775) gives ₹1,667. The guide uses ₹699 for LoRa, giving ₹1,591 for the same five modules. Both estimates exclude the case, wiring, antenna, power supply and any future C-V2X gateway.

## Hardware and cost check

The 19 December 2026 pitch uses the [README prices recorded on 18 December](../README.md#5-data-and-components) and the [hardware list](../hardware/README.md#parts-and-prices). These are component subtotals. They do not establish current stock, an installed price or a working solar power budget. Revised after the 19 Dec design review: a 20 W panel and a 2 x 2 P10 display replace the 5 W panel and single P10, and the battery (at least 10 Ah) is not priced yet; with the old 5 W panel, 1.3 Ah battery and one P10 the subtotals were ₹3,549, ₹4,139 and ₹7,688 (superseded).

| Configuration | Priced components in rupees | Subtotal |
|---|---|---:|
| Crossing sensor (recheck unit) | ESP32 412 + radar 876 + LoRa 775 + 20 W solar panel 1,439; battery not priced | ₹3,502 |
| Radar sign | Same parts as the crossing sensor plus four P10 panels (2 x 2) at 590 each, 2,360 | ₹5,862 |
| One crossing | One radar sign and one crossing sensor, before batteries | ₹9,364 |
| Optional box per vehicle | ESP32 412 + OLED 167 + buzzer 27 | ₹606 |
| Box with GPS | Basic box + NEO-6M 286 | ₹892 |
| Box with GPS and LoRa | GPS version + Core1262-HF 775 | ₹1,667 |

The three vehicle rows are alternatives. The case, button, wiring, antenna, vehicle power adapter and any future gateway are extra. The box guide uses a different radio quote. At review, [Robocraze’s ₹775 radio](https://robocraze.com/products/waveshare-core1262-hf-lora-module-with-sx1262-chip-long-range), [Hubtronics’ ₹699 radio](https://hubtronics.in/core1262-868m) and [Hubtronics’ ₹876 radar](https://hubtronics.in/hlk-ld2451-24ghz-radar-module) showed no stock. Recheck availability and prices before procuring parts.

- Supplier references for the [ESP32](https://robocraze.com/products/esp32-development-board), [OLED](https://robocraze.com/products/0-96in-oled-display-module-4pin), [buzzer](https://robocraze.com/products/active-buzzer-module), [GPS](https://robocraze.com/products/neo-6m-gps-module), [P10 panel](https://hubtronics.in/P10-led-panel-india), [20 W solar panel](https://www.moglix.com/microtek-20w-12v-multi-crystalline-silicon-solar-panel-899-300-0212/mp/msnq94p70zwnk0) (earlier [5 W panel](https://quartzcomponents.com/products/5w-12v-solar-panel-outdoor-portable-polysilicon-epoxy-charger-165-200mm) and [1.3 Ah battery](https://robocraze.com/products/12v-lead-acid-battery-1-3ah), superseded). Retail prices vary.
- The [sign firmware](../firmware/sign/src/main.cpp) accepts test text over serial and switches a panel alongside a TM1637. It still needs an LD2451 binary parser and a driver for the priced P10 panel. The current three-second reset interval may miss close followers. Site pricing excludes display electronics, power controls, enclosures, installation, calibration and upkeep.
- The [retrofit firmware](../firmware/retrofit/src/main.cpp) broadcasts a manual alert on one [ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-reference/network/esp_now.html) channel. It uses GPIO0 for the button. The guide’s external button on GPIO4, GPS, offline map and receive-only LoRa refer to the separate upgrade design. The team has no physical range or delivery measurements.
- The [LD2451 datasheet](https://hubtronics.in/docs/HLK-LD2451.pdf) specifies up to 100 m. The 70, 100 and 150 m values in [bend.csv](../results/bend.csv) are simulation inputs. The 150 m case exceeds the selected radar’s rating.
- The [load test](../results/radio_load.csv) simulates vehicle messages. The [LoRa airtime calculation](../results/lora_budget.csv) uses a separate 1% assumption. A 16-byte transmission takes 51.456 ms at SF7 or 1,318.912 ms at SF12 in this model. The team still needs to resolve the channel and power conditions under [G.S.R. 853(E), Tables I and II](https://thc.nic.in/Central%20Governmental%20Rules/use%20of%20low%20power%20Equipment%20in%20the%20frequency%20band%20865%20to%20868%20MHz%20for%20Short%20Range%20Devices%20Exemption%20from%20Licence%20Rules%2C2021.pdf) before field use.
- The [MoRTH announcement](https://www.pib.gov.in/PressReleasePage.aspx?PRID=2293692&lang=1&reg=22) describes a draft for vehicles manufactured from 1 October 2028. Connecting an older car to factory V2V radios would require compatible hardware, translation, testing and approval.

### VehiLink LR V3 bench materials

The [optional retrofit kit](../hardware/vehilink-lr-v3/) is a separate proposal for bench evaluation. The baseline submission uses the M1 format in [TRD section 13](TRD.md#13-hazard-alerts-with-priorities-final_plan-m1-velinkmessagespy). Its radio costs and results do not describe the V3 packet.

- [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL. The [map notice](../hardware/vehilink-lr-v3/maps/NOTICE.md) identifies the same NH-503 and NH-5 extracts as [the project road network](../sim/network/). The 40 km/h example comes from the [village scenario](../sim/scenarios/village.toml) and stays in demo mode.
- The board uses [Arduino-ESP32](https://github.com/espressif/arduino-esp32), [ESP-NOW](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/network/esp_now.html), [NVS](https://docs.espressif.com/projects/esp-idf/en/latest/esp32/api-reference/storage/nvs_flash.html), [PSA Crypto](https://arm-software.github.io/psa-api/crypto/1.2/api/ops/sign.html), Adafruit [SSD1306](https://github.com/adafruit/Adafruit_SSD1306), [GFX](https://github.com/adafruit/Adafruit-GFX-Library) and [BusIO](https://github.com/adafruit/Adafruit_BusIO). The separate receiver targets [Waveshare Core1262](https://www.waveshare.com/wiki/Core1262-868M) with the [Semtech SX1262](https://www.semtech.com/products/wireless-rf/lora-connect/sx1262).
- [Python cryptography](https://cryptography.io/), [OpenSSL](https://docs.openssl.org/3.0/), [pySerial](https://pyserial.readthedocs.io/) and [Node.js](https://nodejs.org/) support the host tools. See the [software checks](../hardware/vehilink-lr-v3/results/verification.txt) and [simulated overlap results](../hardware/vehilink-lr-v3/results/contention.csv). The [overlap model](../hardware/vehilink-lr-v3/tests/contention.py) uses assumed timing and excludes carrier sensing, fading and receiver processing. Its clean-copy metric does not measure vehicle reach.
