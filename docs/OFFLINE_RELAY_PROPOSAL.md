# VE Link | Safer speeds where mobile coverage drops out

**Proposed for team review.** The current roadside simulation stays the baseline. This proposal describes an additional vehicle-to-vehicle (V2V) path. It does not change the existing test results or claim that the relay is implemented on main.

## The safety goal

Warn a driver at the point of risk, check whether the driver slows down, and make repeat speeding traceable for review. The warning must work even when the next vehicle is far away. Offline delivery is the advantage on stretches where the mobile connection drops out.

## One trip through the system

1. **Car A detects its own speeding.** An onboard device compares a local speed reading with a cached, location-specific limit. It warns the driver immediately. A missing or uncertain limit cannot produce an enforcement record.
2. **A meets Car B.** When the two equipped vehicles come within radio range, A transfers a signed event encrypted for a collection point. B acknowledges receipt and stores the sealed packet. No intermediate roadside unit or mobile data is required for this transfer.
3. **B carries the packet after the vehicles separate.** B can forward it later even if A takes a different route. If no peer appears, A retains its copy until a later contact or expiry. Delivery is not guaranteed.
4. **B reaches a toll plaza.** A compatible local reader collects the packet. A mock authority endpoint verifies the origin, time, limit version and event ID, rejects altered or duplicate packets, and associates the report with A. B is only the courier. The demo never charges a FASTag or issues a real challan.

## Where hardware helps

- On equipped vehicles, the local module handles speed input, driver feedback, storage and radio contact. An authenticated packet still cannot prove that a faulty or dishonest sensor supplied the correct speed.
- At selected village entrances or blind bends, roadside radar and signs can reach unequipped traffic and provide independent speed checks. The existing roadside test remains useful for measuring whether drivers stayed slow.
- Collection points need compatible readers. An ordinary toll transaction alone cannot retrieve a VE Link packet in this design.

## What would make the proposal convincing

Keep the safety result separate from the message-delivery result.

| Question | Comparison | Report |
| --- | --- | --- |
| Did drivers slow down? | Same traffic with one sign, linked roadside signs and an in-car warning where available | Speed at the next checkpoint, share above the limit, and share of trips that received a warning |
| Did the report arrive? | Vehicle-only, roadside-only and combined delivery at different equipment shares and traffic densities | Delivered before expiry, delay, missed contacts and duplicate copies |
| Did the right vehicle get flagged? | Compare against hidden trip IDs and include corrupted packets, wrong speed limits and missing readings | Wrong attribution, false flags and evidence rejected |

Count one event once even if several vehicles deliver it. Treat repeated reports of the same episode as duplicates. Keep the team's repeat-speeding rule distinct from packet delivery. No penalty should follow from a self-report alone. Use simulated records and separate authority review for the prototype.

## Decision requested

Keep the village speed warning and recheck as the lead story. Test the offline A-to-B-to-toll route as a separate extension, with roadside hardware optional along that route. If approved, record the decision in DECISIONS.md before revising the implementation plan or changing the current interfaces.
