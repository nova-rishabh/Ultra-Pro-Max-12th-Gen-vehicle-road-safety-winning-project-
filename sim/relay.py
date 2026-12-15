"""Opt-in offline village replay. Only a toll crossing can create an inbox entry."""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path

from sim.sensors import VehicleState
from velink.relay import Incident, Onboard
from velink.rules import CHAIN_LENGTH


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
    """Use the vehicle's own speed and simulated contacts, independent of roadside radar."""

    def __init__(self, run_id: str, config: dict, toll_m: float):
        self.run_id = run_id
        self.config = config
        self.toll_m = toll_m
        self.cars: dict[str, Onboard] = {}
        self.ledger = TollLedger()
        self.events: list[dict] = []
        self.inbox: list[dict] = []

    def step(self, t: float, equipped: list[VehicleState], left: Iterable[str] = ()) -> list[str]:
        """Return IDs warned this step so the existing driver model can respond.

        `left` names the vehicles that have left the road. One that is only missing from `equipped`
        for a step, such as while crossing a junction, keeps its warnings, records and cooldown.
        """
        # Cars exiting before a toll cannot deliver. No synthetic guaranteed delivery.
        for vid in left:
            self.cars.pop(vid, None)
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
            number, incident = self.cars[v.vid].sample(t, v.speed_kmh)
            if number:
                warned.append(v.vid)
                self.events.append({"kind": "relay_warning", "vid": v.vid, "t": t,
                                    "number": number, "speed_kmh": v.speed_kmh})
            if incident is not None:
                self.events.append({"kind": "relay_incident", "vid": v.vid, "t": t,
                                    "record_id": incident.event_id, "subject_ref": incident.subject_ref})
            elif number == CHAIN_LENGTH:
                self.events.append({"kind": "relay_cooldown", "vid": v.vid, "t": t})

        for src in approaching:
            car = self.cars[src.vid]
            if not car.own:
                continue
            # Deterministic nearest-first selection for simultaneous contacts.
            same_way = [v for v in approaching if v.direction == src.direction]  # others never reach this toll
            for dst in sorted(same_way, key=lambda d: (abs(src.pos_m - d.pos_m), d.vid)):
                distance = abs(src.pos_m - dst.pos_m)
                for incident in car.share(self.cars[dst.vid], distance):
                    self.events.append({"kind": "relay_copy", "t": t, "record_id": incident.event_id,
                                        "src": src.vid, "dst": dst.vid, "distance_m": distance})
        return warned

    def _arrive(self, t: float, car: Onboard) -> None:
        for incident in (*car.own.values(), *car.carried.values()):
            review = self.ledger.submit(incident, t)
            if review is not None:
                self.inbox.append(review)
            self.events.append({"kind": "relay_delivery", "t": t, "vid": car.vehicle,
                                "record_id": incident.event_id, "duplicate": review is None})

    def summary(self) -> dict:
        counts = {kind: sum(e["kind"] == kind for e in self.events)
                  for kind in ("relay_incident", "relay_copy", "relay_delivery", "relay_cooldown")}
        reviewed = {r["record_id"] for r in self.inbox}
        on_the_road = {key for car in self.cars.values() for key in (*car.own, *car.carried)}
        in_transit = len(on_the_road - reviewed)
        return {**counts, "unique_reviews": len(self.inbox),
                "duplicate_copies": counts["relay_delivery"] - len(self.inbox),
                "in_transit": in_transit,
                "undelivered": counts["relay_incident"] - len(self.inbox) - in_transit,
                "conflicting_copies": len(self.ledger.conflicts)}
