# The idea, in the 8 parts the organisers ask for

> **Earlier design, superseded by [FINAL_PLAN.md](FINAL_PLAN.md).** This file describes the first plan (working name VE Link, FASTag violation records and fines). The submission is VehiLink: a radar sign that warns everyone, a recheck at the crossing and an ESP32 ESP-NOW retrofit, with no fines, FASTag or toll reader. Kept as a record; where it disagrees with FINAL_PLAN.md or the README, they win.

Status: **first draft.** Aaryav polishes the wording, Rishabh approves. Gaps marked [TBD] are filled from `results/` or the cost table, never guessed. Working name: VE Link.

## 1. Theme
Theme 1: Safer speeds on rural roads and highways.

## 2. Problem
Over-speeding was linked to 68.1% of India's road deaths in 2023, and most deaths happen on rural roads. On those roads, drivers can't see a truck coming round a blind curve or through fog, and nothing checks whether a speed warning made anyone slow down. India will require vehicle-to-vehicle (V2V) radios only in new vehicles from October 2028, so the vehicles already on the road stay invisible to each other for years.

## 3. Road users and place
Drivers and riders of every vehicle type on two-lane rural highways: at blind curves on hill and ghat roads, and on stretches where a fast highway passes through a village.

## 4. Proposed solution
Solar roadside units that see every vehicle with radar and talk to each other over LoRa radio, with no mobile network.
- **Through a village,** a chain of units shows a speeding driver their speed, then checks at the next units whether the same vehicle stayed slow. A vehicle still over the limit at three units in a row gets a violation record with its FASTag ID and a plate photo, passed unit to unit to the nearest police post or toll plaza for an e-challan.
- **At a blind curve,** the same units can also warn: the unit on one side detects an oncoming vehicle and the sign on the other side shows "Vehicle coming, 40 km/h". Vehicles with V2V also get the warning by radio.
- **A dashboard** shows where and when people speed or drive the wrong way, and what share of drivers slowed after each sign.

## 5. Novelty
Full comparison: [PRIOR_ART.md](PRIOR_ART.md). We don't claim to be first at any single part.
- **It checks drivers after the sign, not just at it.** Speed signs that report how many drivers slowed at the sign exist (All Traffic Solutions). But drivers brake at a speed sign and speed up again after it. Our next units recognise the same vehicle and measure whether it stayed slow. We found no product that does this.
- **Warn first, fine only if ignored.** The driver is warned in the moment; only a vehicle still over the limit at three units in a row gets a record. Cities that warn before fining do it by post (Minneapolis, Los Angeles).
- **Section control for roads with no power or network.** Average-speed systems (Italy's Tutor, UK cameras) need mains power, plate cameras and a network; a UK camera costs about £40,000 to £45,000. Ours runs on solar over LoRa, with FASTag for identity. We found no offline or LoRa version.
- **Works for India's mixed fleet today.** V2V helps only when both vehicles have it: at 20% equipped, 4% of two-vehicle encounters are covered (US DOT, 2020). Our units sense every vehicle now and add V2V when it arrives.
- **Already exists, and we credit it:** blind-curve warning poles (Roads that Honk on the Jammu-Srinagar highway, 2017; Japan; China), roadside units for unconnected cars (ETSI Collective Perception), toll tags used against speeders (E-ZPass, 2014), V2V itself.

## 6. Road safety impact
- **Target outcomes:** more speeding drivers slowing down, and staying slow, through village stretches; repeat speeders identified; more hidden-vehicle encounters at curves warned in time.
- **Real-road evidence:** on [TBD: road], two cameras 250 m apart measured how many drivers sped up again after [TBD: the sign], and whether our matching software recognised the same vehicles [TBD from results/realmatch.csv].
- **How we measure it:** the units measure the share of drivers who slowed after each warning, per sign and per hour of day. In our simulation on real roads, with real traffic speeds we filmed: [TBD from results/mix.csv and results/measure.csv].

## 7. Evidence
- Over-speeding and road deaths: MoRTH 2023, via PTI (SOURCES.md).
- V2V rule: draft amendment to the Central Motor Vehicles Rules, 3 Aug 2026 (SOURCES.md).
- Our own data: one hour of traffic filmed on [TBD: road, place, date], speeds extracted by our software and checked against 30 hand-timed vehicles [TBD: error].

## 8. Feasibility
- **Who deploys:** state PWD or NHAI at blind curves and village stretches they already list as accident-prone; police receive the violation records.
- **Rough cost:** [TBD from Aaryav's cost table: radar, microcontroller, LoRa radio, FASTag reader, camera, LED sign, solar panel and battery, pole] per unit; [TBD] per curve (2 units) and per village stretch (4 units).
- **After the pilot:** units run on solar with no network bill; maintenance is cleaning and battery checks.
