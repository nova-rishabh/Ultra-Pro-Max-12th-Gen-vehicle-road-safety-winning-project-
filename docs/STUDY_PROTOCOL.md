# Roadside study protocol (proposed, not run)

What it would take to show that the radar sign helps at a real crossing. Written after the 19 Dec 2026 design review. Nothing here has been carried out, and no permission to deploy is implied. Thresholds, approvals and engineering treatments need site-specific decisions with the road authority.

## The one question

At a verified crossing with all ordinary protections in place, does adding speed feedback reduce high approach speeds where people cross, without increasing dangerous braking, unsafe passing or conflicts with pedestrians?

The ESP32 retrofit box (C) and the bend warning stay out of this decision. Each needs its own safety case and is tested off public roads first.

## Stages

| Stage | What to do | Stop or change course if |
|---|---|---|
| 1. Site diagnosis | Review incidents. Observe both approaches. Map where people actually walk and cross, including bus stops and median gaps, lighting, queues and side entries. Confirm the posted limit, road ownership and sight distance. | Excess speed is not the main failure, or a sight line, refuge, lighting or crossing treatment is more urgent. A speed display cannot create a safe gap. |
| 2. Passive study | Install the radars with the display off. Compare them with approved independent reference equipment: count, speed, direction and duplicate rate by lane, vehicle class, darkness, weather and headway. Check under- and over-reading. | A vehicle class is systematically missed (for example motorcycles beside trucks), or measurement error could explain the benefit being sought. |
| 3. Closed course | Test two vehicles abreast, a bus screening a motorcycle, fast followers, glare and rain, a stuck number, a reset, battery depletion and link loss. Record who saw which message and what they did. | Drivers act on another vehicle's number, misread a blank sign, or brake abruptly. Suppress any feedback that misleads. |
| 4. Controlled trial | With approval, vary only the display. Randomise comparable on and off blocks across days, not only alternating 10-minute windows. Use travel times to set the gap after each switch. Log actual display uptime, approach speeds and crossing speeds. | A serious new conflict, an unsafe display, a biased outage or worse crossing conditions appear. Pause and investigate. |
| 5. Persistence | Repeat after the novelty fades, in other traffic and weather, and at a second location. Compare against a simpler treatment at full cost. | The effect disappears at the crossing, the fastest drivers get faster, or no one owns repairs and follow-up. |

## Where to measure

Map the pedestrian path first, then place the units. In the model the crossing is B's measurement line: B's pole stands 40 m past the crossing and its radar faces approaching traffic, so B measures speed where people cross (210 m after the sign). Measuring 40 m upstream of the crossing would miss drivers who speed up in the last few seconds.

## Define success before looking at results

- Pick one primary endpoint, for example the 85th-percentile speed at the crossing.
- Agree a minimum useful improvement and acceptable harm limits with the authority, using baseline data.
- Size the study around independent time blocks (days), not individual vehicles. Report uncertainty by block, with the full speed distribution, the share above 60 km/h, coverage by vehicle class and outages.
- A weak or imprecise result is inconclusive, not a success.
- Also count failures to yield per crossing opportunity, evasive actions, hard braking, passing near a stopped vehicle, and delays for people crossing. Have serious events reviewed independently.
- Do not stage hazardous interactions on public roads. Keep required signs and protections active throughout. Keep any reference footage only for its approved purpose and retention period.

**Decision rule.** Expand only if the benefit holds at the pedestrian path, clears the agreed threshold with reasonable uncertainty, and meets the safety and reliability limits. A favourable speed result supports a speed claim. Preventing crashes needs separate long-term evidence.

## How the numbers can mislead

| Failure | What could happen | Check before interpreting |
|---|---|---|
| Wrong outcome | 41 to 39 km/h counts as success; 75 to 50 still counts as speeding; a queue lowers the mean while hiding someone crossing. | Report high speeds, yielding, conflicts and rear-end risk alongside the share above the limit. |
| Selective misses | Radar loses motorcycles beside trucks, the far lane, or vehicles in spray. A and B can both miss the same rider. | Compare each radar with independent observations by lane, class, speed and conditions. |
| Time imbalance | Bus cycles, school release, enforcement or rain coincide with one sign state. | Randomise comparable blocks across days. Record demand, turning movements and weather. |
| Mixed exposure | A queued vehicle reaches B in the other state; a side-road entrant never saw A; a commuter remembers yesterday's warning. | Measure travel times and spillover. Keep entrants in a site-wide estimate and study exposure separately. |
| Radar coverage | With 80 readings for 100 vehicles and 40 over the limit, the display says 50%; the true share could be anywhere from 40 to 60% even if every reading is correct. | An independent reference count; a coverage rule alone cannot remove bias. |
| Small offset | Adding 1 km/h to every B reading moves the modelled sign-on share from 53.7% to 60.6%, because responders cluster just under 40. | Calibrate B against reference equipment and report the share above 40 with its calibration uncertainty. |
| Rebound | Drivers who slow at the sign and speed up again are not caught if B measures too early (`results/rebound.csv`). | Measure at the crossing itself and along the approach. |

The offset and coverage examples come from the 19 Dec design review's checks on our synthetic runs, not from `results/`.
