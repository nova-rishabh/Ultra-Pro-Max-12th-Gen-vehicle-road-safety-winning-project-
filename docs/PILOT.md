# Pilot plan: one rural highway crossing

A proposal for the first field trial of VehiLink's radar sign (A) and recheck unit (B), written 19 Dec 2026 (FINAL_PLAN item C3). **The field pilot has not started.** The [two-board ESP-NOW bench test](../results/README.md) used dedicated sketches. The complete roadside units are unbuilt. Crossing results below come from **simulation with placeholder traffic**. The pilot measures crossing speeds. It does not issue fines, read FASTag or identify anyone, and it makes no claim about crashes.

The staged method, the decision rule and the ways the numbers can mislead are in [STUDY_PROTOCOL.md](STUDY_PROTOCOL.md). This page adds who approves, where, how the sign is switched, what is measured and what one site costs.

## 1. Approvals

Nothing goes on a pole, and nothing transmits, until each of these has agreed in writing.

| Who | Why | What they decide |
|---|---|---|
| **Road owner**: NHAI or the MoRTH regional office for a national highway; the state PWD for a state highway or a national highway it maintains | They own the right of way | Site, pole positions, sign wording and size, the fixed posted limit, permission to switch the display on and off, removal at the end |
| **District road safety committee** | Local coordination across departments | Whether the crossing is a priority, and that no other speed treatment (humps, new signs, enforcement drives) starts at the site during the study |
| **Police** (district traffic police) | A speed display on their road; they may be asked about it | Agreement that the pilot is advisory only, that no data is used for enforcement, and a contact for incidents |
| **Gram panchayat** of the village at the crossing | People who walk and cross there | Where people actually cross; consent to the poles and the study |
| **Radio**: WPC, through the road owner | The A-to-B LoRa link at 865 to 867 MHz | Which row of G.S.R. 853(E) applies (README section 5). Until settled, the LoRa link stays off; B logs independently and A's and B's logs are compared offline |

The road owner sets the success threshold and harm limits before any sign-on data is seen ([STUDY_PROTOCOL.md](STUDY_PROTOCOL.md), "Define success before looking at results").

## 2. Choosing the site

- A village crossing on a rural national or state highway, with people walking or riding across, and excess speed as the main problem (protocol stage 1). If sight lines, lighting or a refuge are the bigger problem, fix those first: a speed display cannot create a safe gap.
- One posted limit, already signed, that stays the same for the whole study.
- A straight approach long enough for A about 250 m before the crossing, with clear radar view of at least 70 m (the range users report for the HLK-LD2451, not measured by us).
- B's measurement line at the pedestrian path itself, mapped first.
- Few side roads or bus stops between A and B, so most vehicles at B have passed A.
- Pole positions out of the carriageway, unshaded for the solar panel, and reachable for maintenance.
- No toll plaza, police checkpoint or planned road works within the study area or period.

## 3. Design

- **Fixed:** the posted limit, every other sign, the road layout and both radars, which log in both states.
- **Varied:** only A's display (on, or blank and covered).
- **Randomised blocks.** The simulation alternates 10-minute windows with a 60 s guard after each switch (ASSUMPTIONS.md). The pilot instead draws the state for each block at random, balanced across days of the week and times of day, as the protocol asks. The guard after each switch is set from travel times measured at the site.
- **Stages:** passive study with the display off (protocol stage 2), then the randomised trial (stage 4), then a repeat after the novelty fades and at a second site (stage 5). Closed-course checks (stage 3) happen off the public road first.

## 4. What is measured

**Primary metric (the same as simulation experiment M2):** the crossing-speed distribution at B, and the share above the posted limit, in sign-on blocks against sign-off blocks:

> share above the limit = vehicles above the limit ÷ eligible vehicles with a valid crossing reading

Valid ÷ eligible and the number of missing readings are always reported beside it. "Eligible" comes from an independent reference count, because a radar that misses some vehicles more than others can bias the share (protocol, "Radar coverage"). In the simulation the sign-off share was 77.3% and the sign-on share 53.7%, with 95% valid readings (`results/crossing.csv`); that drop is larger than published signs achieve and depends on an assumed driver response.

**Secondary metrics:**
- Mean and 85th-percentile crossing speed; share well above the limit.
- Approach speed at A, to see braking at the sign and speeding up after it.
- Readings by lane, vehicle class, daylight and rain, against the reference count.
- Display uptime, battery voltage and outages, by sign state.
- Harms: hard braking, failures to yield, conflicts with people crossing, overtaking near the crossing.
- Individual slowdown for confidently matched vehicles only, with ambiguous and unmatched counts. The simulation shows many confident matches can be wrong (README section 6), so no conclusion rests on them.

## 5. Sample size and duration

The unit of analysis is the block (a day or part of one), not the vehicle. The number of days comes from the passive study's day-to-day spread of the primary metric and the minimum useful improvement the road owner agrees. Method and decision rule: [STUDY_PROTOCOL.md](STUDY_PROTOCOL.md). "A few weeks" is a working guess until that baseline exists. For scale only: across ten simulated one-hour runs the sign-on share ranged from 50.0% to 58.7%.

## 6. Installed cost per site

Prices from Indian retail product pages, with the shops named in [SOURCES.md](SOURCES.md) and [hardware/README.md](../hardware/README.md). Parts were priced on 18 Dec 2026; the 20 W panel and the 2 x 2 display come from the 19 Dec design review. "Not priced" means we have no price with a source. **No total below is an installed cost.**

| Item | Sign unit (A) | Recheck unit (B) | Source |
|---|---:|---:|---|
| ESP32 38-pin DevKit | 412 | 412 | Robocraze |
| HLK-LD2451 24 GHz radar | 876 | 876 | Hubtronics, incl. GST |
| Waveshare Core1262-HF LoRa | 775 | 775 | Robocraze, out of stock on 18 Dec |
| Sign: 4 x P10 red LED panel, 2 x 2 array | 2,360 (4 x 590) | | Hubtronics, incl. GST |
| 20 W 12 V solar panel (Microtek) | 1,439 | 1,439 | Moglix, incl. taxes, 19 Dec ([product page](https://www.moglix.com/microtek-20w-12v-multi-crystalline-silicon-solar-panel-899-300-0212/mp/msnq94p70zwnk0)) |
| 12 V battery, at least 10 Ah | not priced | not priced | size from the power budget in hardware/README.md, after a 24-hour load measurement |
| Charge controller, 12 V to 5 V converter, display driver parts, antenna | not priced | not priced | |
| Enclosure, pole and mounting | not priced | not priced | |
| **Priced parts** | **₹5,862** | **₹3,502** | |

**Priced parts per site (A + B), before batteries: ₹9,364.**

Also not priced, per site: installation labour; calibration of both radars against reference equipment, and the reference equipment itself; maintenance visits (panel cleaning, battery checks and replacement, log collection); repairs; and approvals. A pilot budget must quote these before procurement, and recheck stock and prices: at the 19 Dec review the radar and both LoRa listings showed no stock.

**Retrofit box (C), priced separately, per vehicle:** ₹606 (ESP32 412, OLED 167, buzzer 27); ₹892 with NEO-6M GPS (286); ₹1,667 with GPS and a Core1262-HF LoRa receiver (775). Case, button, wiring, antenna and 12 V vehicle adapter not priced. The box is **not part of the site pilot**: it gets its own safety case and is tested off public roads first.

## 7. Beyond one site

1. **Second site.** Repeat at another crossing with different traffic, after the novelty has faded at the first (protocol stage 5).
2. **Expand only on the decision rule.** The benefit must hold at the pedestrian path, clear the agreed threshold and stay inside the harm and reliability limits. A favourable result supports a speed claim, not a crash claim.
3. **A corridor.** The road owner picks crossings from its own list of high-risk sites. Each site needs no mains power and no mobile network. Each new site keeps a short randomised on/off period, so every sign measures its own effect.
4. **Cost per extra site** is the parts list above plus installation, calibration and upkeep, which the first pilot must price. One set of reference equipment can calibrate many sites.
5. **Retrofit box** only after its own off-road tests, as an optional add-on.
