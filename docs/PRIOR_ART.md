# What already exists, and what is ours

> **Earlier design, superseded by [FINAL_PLAN.md](FINAL_PLAN.md).** This file describes the first plan (working name VE Link and a warn-then-fine design; the part-by-part survey is still valid). The submission is VehiLink: a radar sign that warns everyone, a recheck at the crossing and an ESP32 ESP-NOW retrofit, with no fines, FASTag or toll reader. Kept as a record; where it disagrees with FINAL_PLAN.md or the README, they win.

Checked 15 Dec 2026 from web searches. Most sources were read as search summaries, not opened in full; treat each as a lead to confirm before quoting it in the deck.

## Summary
Every part of VE Link exists somewhere on its own. We found **no product or project that combines them**, and two parts we found nowhere: checking the same vehicle **downstream** of a speed sign, and warning a driver in the moment and fining only if they **ignore the warning**. Our pitch says this plainly and never claims "first".

## Part by part
| Part | Already exists | Source |
|---|---|---|
| Oncoming-vehicle warning at a blind curve | **Yes, in India and abroad.** HP Lubricants' "Roads that Honk" on the Jammu-Srinagar highway (2017): 24 GHz radar poles, wireless link, solar, NHAI-approved pilot. Japan: Kochi Prefecture and Sobu highway systems (about 2000). China: curve radar products and a 2024 group standard. A student team won a Karnataka road-safety hackathon with ESP32 blind-curve warnings | drivespark.com (26 Apr 2017); mlit.go.jp ITS Handbook 2000; trid.trb.org 901919; LinkedIn post (undated) |
| Roadside unit that tells connected cars about unconnected ones | **Yes, as a European standard** (ETSI Collective Perception) and in research pilots | ETSI TR 103 562 |
| "V2V only helps when both vehicles have it" | **Yes, it's the official US view:** the chance both vehicles in a crash are equipped is the square of the share equipped (20% gives 4%) | US DOT, CV Deployment Decision Support, Summary Report (Mar 2020) |
| Speed sign that reports how many drivers slowed **at the sign** | **Yes.** All Traffic Solutions' software has a "sign effectiveness" chart (share of drivers who slowed within the sign's range) | ATS StreetSmart reporting guide (Dec 2022) |
| Checking the **same vehicle further down the road** after a sign | **Not found** as a product or project. A French parliamentary question says drivers brake at the "radar pédagogique" and speed up again after it, so its effect doesn't last | senat.fr report r16-644 (2016) |
| Average-speed enforcement over a stretch | **Yes:** Italy's Tutor, UK average-speed cameras. Plate cameras, mains power, network. A fixed UK camera about £40,000 to £45,000 | autostrade.it; Oxfordshire County Council paper (Sep 2021) |
| Solar, offline or LoRa section control | **Not found** | |
| Warnings before fines | **Yes, by post:** Minneapolis and Los Angeles mail a warning for a first offence, then fine | minneapolismn.gov; laist.com |
| Warning **in the moment**, fine only if the driver doesn't slow within the next units | **Not found** | |
| Toll tags used against speeders | **Yes:** Maryland, New York and Pennsylvania suspended E-ZPass tags of repeat speeders (2014); privacy objections followed. In India: Mumbai-Pune toll-timestamp fines (2020), Hyderabad considering FASTag challans (2026) | washingtontimes.com (20 Dec 2014); autoblog.com (27 Jun 2011); SOURCES.md |
| LoRa traffic sensors on roads | **Yes, in research:** LoRa traffic-flow detection on a motorway (Sensors, 2021); Virginia DOT LoRa field tests (2021). No LoRa speed sign found | mdpi.com/1424-8220/21/2/338; vtrc.virginia.gov 21-R24 |

## What is ours
1. **Downstream check:** the next units recognise the same vehicle and measure whether it stayed slow, not just whether it braked at the sign.
2. **Warn, then fine only if ignored:** the driver gets a chance in the moment; only three units in a row over the limit makes a record.
3. **Low-cost section control for roads with no power or network:** solar units over LoRa, FASTag for identity, no data centre.
4. **Built for India's mixed fleet:** works with zero V2V cars today, counts two-wheelers (no FASTag) honestly, and adds V2V when the 2028 rule arrives.
5. **The curve warning is not new** (Roads that Honk, Japan, China). We include it because the same unit does it at no extra cost, and we credit the earlier systems.

## Impact, honestly
- India's 2023 figures (press-reported): curves, potholes and steep grades together were 14.47% of accidents; straight roads about 67%. So **speed on straight stretches (Flow 2) is the bigger problem**; the curve flow is secondary. Read MoRTH "Road Accidents in India 2023", Table 3.5, before quoting.
