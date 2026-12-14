"""Opt-in offline village replay. Only a toll crossing can create an inbox entry."""

from __future__ import annotations

import json
import sys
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
        return review if added else None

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

    def step(self, t: float, equipped: list[VehicleState]) -> list[str]:
        """Return IDs warned this step so the existing driver model can respond."""
        active = {v.vid: v for v in equipped}
        # Cars exiting before a toll cannot deliver. No synthetic guaranteed delivery.
        for vid in self.cars.keys() - active.keys():
            del self.cars[vid]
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
            for dst in sorted(approaching, key=lambda d: (abs(src.pos_m - d.pos_m), d.vid)):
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
        return {**counts, "unique_reviews": len(self.inbox),
                "duplicate_copies": counts["relay_delivery"] - len(self.inbox),
                "undelivered": counts["relay_incident"] - len(self.inbox)}
