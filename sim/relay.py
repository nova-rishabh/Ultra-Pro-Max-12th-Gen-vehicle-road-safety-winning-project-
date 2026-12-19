"""Opt-in offline village replay. Only a toll crossing can create an inbox entry."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path

from sim.sensors import VehicleState
from velink.relay import Incident, Onboard
from velink.roadside import RoadsideZone
from velink.rules import CHAIN_LENGTH, is_over_limit


class TollLedger:
    """One mock authority ledger shared by the readers. A file also survives restarts."""

    def __init__(self, path: str | Path = ":memory:"):
        # SUMO ships its own SQLite DLL on Windows. Loading Python's DLL first
        # can prevent libsumo from starting later in the same process.
        if sys.platform == "win32":
            from sim.traffic import import_libsumo
            import_libsumo()
        import sqlite3

        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS reviews (event_id TEXT PRIMARY KEY, body TEXT NOT NULL)")
        self.conflicts: list[str] = []  # records whose copies disagree, for a person to look at

    def submit(self, incident: Incident, t: float) -> dict | None:
        if t < incident.created:
            raise ValueError("Receipt predates the incident")
        review = {"kind": "relay_review", "record_id": incident.event_id,
                  "subject_ref": incident.subject_ref, "t_created": incident.created,
                  "t_received": t, "times": list(incident.times), "speeds": list(incident.speeds)}
        with self.db:
            added = self.db.execute(
                "INSERT INTO reviews VALUES (?, ?) ON CONFLICT(event_id) DO NOTHING",
                (incident.event_id, json.dumps(review)),
            ).rowcount
        if not added and incident.event_id not in self.conflicts and not self._same(incident):
            self.conflicts.append(incident.event_id)
        return review if added else None

    def _same(self, incident: Incident) -> bool:
        """Does this copy say the same as the one already stored? The ledger can't tell which is genuine."""
        (body,) = self.db.execute("SELECT body FROM reviews WHERE event_id = ?", (incident.event_id,)).fetchone()
        stored = json.loads(body)
        return (stored["subject_ref"], stored["times"], stored["speeds"]) == (
            incident.subject_ref, list(incident.times), list(incident.speeds))

    def close(self) -> None:
        self.db.close()


class RelayRun:
    """Use the vehicle's own speed and simulated contacts.

    Inside a roadside unit's zone the unit sends the warnings and, at the third, records the case
    itself and sends a private receipt to that vehicle only: no relay copies (deck page 7).
    Elsewhere the vehicle's own device warns and the incident travels by relay (deck page 6).
    """

    def __init__(self, run_id: str, config: dict, toll_m: float, roadside: Iterable[RoadsideZone] = ()):
        self.run_id = run_id
        self.config = config
        self.toll_m = toll_m
        self.roadside = list(roadside)
        self.reader_online = config["relay"]["reader_online"]
        self.cars: dict[str, Onboard] = {}
        self.ledger = TollLedger()
        self.events: list[dict] = []
        self.inbox: list[dict] = []
        self.messages: list[dict] = []  # every radio message, so tests can check who received what
        self.cases: list[dict] = []  # cases roadside units recorded, kept on the unit
        self._contacts: dict[tuple[str, str], float] = {}  # pair -> time the unbroken contact began
        self._signs: set[tuple[str, str]] = set()
        for a, b in zip(self.roadside, self.roadside[1:]):
            limit = config["rules"]["limit_kmh"]
            for src, dst in ((a.unit, b.unit), (b.unit, a.unit)):
                self._send(0.0, src, dst, "zone_limit", limit_kmh=limit)

    def step(self, t: float, equipped: list[VehicleState], left: Iterable[str] = (),
             unequipped: Iterable[VehicleState] = ()) -> list[str]:
        """Return IDs warned this step so the existing driver model can respond.

        `left` names the vehicles that have left the road. One that is only missing from `equipped`
        for a step, such as while crossing a junction, keeps its warnings, records and cooldown.
        `unequipped` vehicles have no radio: a roadside unit's sign is all they see.
        """
        # Cars exiting before a toll cannot deliver. No synthetic guaranteed delivery.
        for vid in left:
            if self.cars.pop(vid, None) is not None:
                self.events.append({"kind": "relay_left", "t": t, "vid": vid})
        approaching = []
        warned = []
        for v in equipped:
            if v.pos_m >= self.toll_m:
                car = self.cars.pop(v.vid, None)
                if car is not None:
                    self._arrive(t, car)
                continue
            approaching.append(v)
            if v.vid not in self.cars:
                self.cars[v.vid] = Onboard(self.run_id, v.vid, self.config)
            if self._check(t, v):
                warned.append(v.vid)
        for v in unequipped:
            self._sign(t, v)
        self._share(t, approaching)
        return warned

    def _zone(self, pos_m: float) -> RoadsideZone | None:
        return next((z for z in self.roadside if z.covers(pos_m)), None)

    def _check(self, t: float, v: VehicleState) -> bool:
        car = self.cars[v.vid]
        number, incident = car.sample(t, v.speed_kmh)
        zone = self._zone(v.pos_m)
        source = zone.unit if zone else "onboard"
        if number:
            self.events.append({"kind": "relay_warning", "vid": v.vid, "t": t, "number": number,
                                "speed_kmh": v.speed_kmh, "source": source})
            if zone:
                self._sign(t, v)
                self._send(t, zone.unit, v.vid, "warning", number=number)
                self._send(t, v.vid, zone.unit, "confirm", number=number)
        if incident is not None:
            label = car.labels[incident.event_id]
            if zone:
                car.receipt(incident.event_id, zone.unit)
                case = {"unit": zone.unit, "vid": v.vid, "label": label, "t": t,
                        "record_id": incident.event_id, "times": list(incident.times),
                        "speeds": list(incident.speeds), "limit_kmh": self.config["rules"]["limit_kmh"]}
                self.cases.append(case)
                self._send(t, zone.unit, v.vid, "receipt", record_id=incident.event_id)
                self.events.append({**case, "kind": "roadside_record"})
            else:
                self.events.append({"kind": "relay_incident", "vid": v.vid, "t": t, "label": label,
                                    "record_id": incident.event_id, "subject_ref": incident.subject_ref})
        elif number == CHAIN_LENGTH:
            self.events.append({"kind": "relay_cooldown", "vid": v.vid, "t": t, "source": source,
                                "cooldown_left_s": car.cooldown_left(t)})
        return bool(number)

    def _sign(self, t: float, v: VehicleState) -> None:
        """The unit's radar sees every vehicle; its sign shows an over-limit speed, once per vehicle."""
        zone = self._zone(v.pos_m)
        if zone is None or not is_over_limit(v.speed_kmh, self.config["rules"]["limit_kmh"]):
            return
        if (zone.unit, v.vid) not in self._signs:
            self._signs.add((zone.unit, v.vid))
            self.events.append({"kind": "roadside_sign", "unit": zone.unit, "vid": v.vid, "t": t,
                                "speed_kmh": v.speed_kmh})

    def _share(self, t: float, approaching: list[VehicleState]) -> None:
        """Pass copies over contacts that have lasted long enough. Nearest first, deterministic."""
        rng = self.config["v2v"]["range_m"]
        by_id = {v.vid: v for v in approaching}
        in_range = set()
        for a in approaching:
            for b in approaching:
                # Vehicles going the other way never reach this toll.
                if a.vid < b.vid and a.direction == b.direction and abs(a.pos_m - b.pos_m) <= rng:
                    in_range.add((a.vid, b.vid))
                    self._contacts.setdefault((a.vid, b.vid), t)
        for pair in list(self._contacts):
            if pair not in in_range:
                del self._contacts[pair]
        for src in sorted(approaching, key=lambda v: v.vid):
            car = self.cars[src.vid]
            if not car.own and not car.carried:
                continue
            peers = [by_id[b if a == src.vid else a] for a, b in in_range if src.vid in (a, b)]
            for dst in sorted(peers, key=lambda d: (abs(src.pos_m - d.pos_m), d.vid)):
                distance = abs(src.pos_m - dst.pos_m)
                contact = t - self._contacts[tuple(sorted((src.vid, dst.vid)))]
                for incident in car.share(self.cars[dst.vid], distance, t, contact):
                    self._send(t, src.vid, dst.vid, "copy", record_id=incident.event_id)
                    self.events.append({"kind": "relay_copy", "t": t, "record_id": incident.event_id,
                                        "src": src.vid, "dst": dst.vid, "distance_m": distance})

    def _send(self, t: float, src: str, dst: str, kind: str, **body) -> None:
        self.messages.append({"t": t, "from": src, "to": dst, "kind": kind, **body})

    def _arrive(self, t: float, car: Onboard) -> None:
        for incident in (*car.own.values(), *car.carried.values()):
            if incident.event_id in car.receipts:
                continue  # a roadside unit already has this case
            base = {"t": t, "vid": car.vehicle, "record_id": incident.event_id}
            if not self.reader_online:
                self.events.append({**base, "kind": "relay_reader_offline"})
                continue
            if car.expired(incident, t):
                self.events.append({**base, "kind": "relay_expired"})
                continue
            self._send(t, car.vehicle, "reader", "copy", record_id=incident.event_id)
            review = self.ledger.submit(incident, t)
            if review is not None:
                self.inbox.append(review)
            self.events.append({**base, "kind": "relay_delivery", "duplicate": review is None})

    def summary(self) -> dict:
        kinds = ("relay_incident", "relay_copy", "relay_delivery", "relay_cooldown", "relay_expired",
                 "relay_reader_offline", "roadside_record", "roadside_sign")
        counts = {kind: sum(e["kind"] == kind for e in self.events) for kind in kinds}
        reviewed = {r["record_id"] for r in self.inbox}
        on_the_road = {key for car in self.cars.values() for key in (*car.own, *car.carried)
                       if key not in car.receipts}
        in_transit = len(on_the_road - reviewed)
        return {**counts, "unique_reviews": len(self.inbox),
                "duplicate_copies": counts["relay_delivery"] - len(self.inbox),
                "in_transit": in_transit,
                "undelivered": counts["relay_incident"] - len(self.inbox) - in_transit,
                "conflicting_copies": len(self.ledger.conflicts)}
