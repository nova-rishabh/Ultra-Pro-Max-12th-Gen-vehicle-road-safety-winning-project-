"""The roadside unit. Behaviour by role: docs/TRD.md section 4 (velink/unit.py).

Roles:
- "curve": one unit at each end of a blind zone. `allowed_direction` is the direction of traffic
  approaching the curve on the side this unit watches. A vehicle seen approaching is announced
  to `partner`, whose sign then warns the oncoming driver.
- "stretch": a chain of units along a village stretch. Measures each vehicle once at its
  measurement line, shows speeders their speed, matches the vehicle with the upstream unit's
  report, and builds a violation record when the same tagged vehicle is over the limit plus
  tolerance at three units in a row. `allowed_direction` (if set) enables wrong-way detection.

Records (violations, wrong-way) travel one hop at a time toward the gateway, which turns them
into AuthorityRecords. `log` keeps the unit's own decisions so the simulation can score them;
it holds no tag hashes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from typing import Any

from velink.match import KMH_PER_MS, match
from velink.messages import (AuthorityRecord, Detection, Envelope, Out, PassReport, Payload,
                             RadarReading, SignState, TagRead, Violation, WrongWay)
from velink.privacy import TagStore
from velink.rules import is_over_limit, is_violation, is_violation_speed, is_wrong_way

WRONG_WAY_READINGS = 2  # TRD: two consecutive readings against the allowed direction


@dataclass
class _Pending:
    """A vehicle measured at the line, waiting `tag_window_s` for a FASTag read."""
    track_id: int
    t: float
    speed_kmh: float
    direction: int
    over_limit: bool
    warned: bool


GENERIC_WARNING = "Slow down"  # no number: it could belong to another vehicle


@dataclass
class _Track:
    measured: bool = False
    distance_m: float = float("inf")
    last_t: float = float("-inf")
    announced: bool = False
    wrong_way_count: int = 0
    wrong_way_sent: bool = False


@dataclass
class _State:
    tracks: dict[int, _Track] = field(default_factory=dict)
    pending: list[_Pending] = field(default_factory=list)
    tags: list[TagRead] = field(default_factory=list)
    upstream_pool: list[PassReport] = field(default_factory=list)  # could still be matched by arrival time
    upstream_tagged: dict[str, PassReport] = field(default_factory=dict)  # by tag hash, oldest first
    history: dict[str, PassReport] = field(default_factory=dict)
    recent: list[float] = field(default_factory=list)  # measurement times of recently finalised passes
    sign: SignState | None = None
    msg_count: int = 0
    record_count: int = 0
    next_drop: float = -math.inf  # nothing held goes stale before this time, so there is nothing to scan for


class RoadsideUnit:
    def __init__(self, unit_id: str, role: str, position_m: float, config: dict[str, Any],
                 upstream: str | None, downstream: str | None, partner: str | None,
                 is_gateway: bool, allowed_direction: int | None) -> None:
        """role: "curve" or "stretch"."""
        if role not in ("curve", "stretch"):
            raise ValueError(f"Unknown role: {role}")
        if role == "curve" and (partner is None or allowed_direction is None):
            raise ValueError("A curve unit needs a partner and the approach direction")
        self.unit_id = unit_id
        self.role = role
        self.position_m = position_m
        self.upstream = upstream
        self.downstream = downstream
        self.partner = partner
        self.is_gateway = is_gateway
        self.allowed_direction = allowed_direction
        self.limit_kmh: float = config["rules"]["limit_kmh"]
        # The radar margin goes on top of the legal tolerance, so a reading that is only slightly high
        # can't turn a driver at the threshold into a violator.
        self.tolerance: float = (config["rules"]["tolerance"]
                                 + config["rules"]["radar_margin_kmh"] / config["rules"]["limit_kmh"])
        self.wrong_way_min_kmh: float = config["rules"]["wrong_way_min_speed_kmh"]
        self.stretch_cfg: dict[str, Any] = config["stretch"]
        self.match_cfg: dict[str, Any] = config["match"]
        self.curve_cfg: dict[str, Any] = config["curve"]
        self.keep_s: float = config["fastag"]["keep_s"]
        self.tag_store = TagStore(self.keep_s)
        self.log: list[dict[str, Any]] = []
        self.sign_enabled = True  # False: the unit measures but its sign stays dark (a recheck unit, or a sign-off window)
        self._state = _State()

    # ------------------------------------------------------------------ inputs

    def on_radar(self, r: RadarReading) -> list[Out]:
        track = self._state.tracks.setdefault(r.track_id, _Track())
        track.distance_m, track.last_t = r.distance_m, r.t
        if self.role == "curve":
            return self._curve_radar(r, track)
        return self._stretch_radar(r, track) + self._wrong_way_radar(r, track)

    def on_tag(self, r: TagRead) -> list[Out]:
        self._state.tags.append(r)
        self._expires(r.t + 2 * self.stretch_cfg["tag_window_s"])
        return []

    def on_message(self, env: Envelope, t: float) -> list[Out]:
        payload = env.payload
        if isinstance(payload, Detection):
            return [self._light_curve_sign(payload)]
        if isinstance(payload, PassReport):
            self._receive_pass_report(env, payload)
            return []
        if isinstance(payload, (Violation, WrongWay)):
            return self._route_record(payload, t, env.hops + 1)
        return []

    def tick(self, t: float) -> list[Out]:
        """Called every sim step: finalise measured passes, expire signs, purge tag hashes."""
        out: list[Out] = []
        tag_window = self.stretch_cfg["tag_window_s"]
        ready = [p for p in self._state.pending if t - p.t >= tag_window] if self._state.pending else []
        for p in ready:
            self._state.pending.remove(p)
            out += self._finalise_pass(p, t)
            self._state.recent.append(p.t)
            self._expires(p.t + 2 * tag_window)
        self._drop_stale(t)
        if self._state.sign is not None and self._state.sign.until_t <= t:
            self._state.sign = None
        self.tag_store.purge(t)
        return out

    def sign(self, t: float) -> SignState | None:
        s = self._state.sign
        return s if s is not None and s.until_t > t else None

    # ------------------------------------------------------------------ curve

    def _curve_radar(self, r: RadarReading, track: _Track) -> list[Out]:
        if track.announced or r.direction != self.allowed_direction or r.speed_kmh <= 0:
            return []
        track.announced = True
        eta_s = r.distance_m / (r.speed_kmh / KMH_PER_MS)
        det = Detection(self.unit_id, r.t, r.speed_kmh, eta_s, r.direction)
        self.log.append({"t": r.t, "kind": "detection", "track_id": r.track_id,
                         "speed_kmh": r.speed_kmh, "eta_s": eta_s, "dst": self.partner})
        return [self._envelope(self.partner, det, 0)]

    def _light_curve_sign(self, det: Detection) -> SignState:
        speed_ms = det.speed_kmh / KMH_PER_MS
        until = det.t + det.eta_s + self.curve_cfg["blind_zone_m"] / speed_ms + self.curve_cfg["extra_hold_s"]
        current = self._state.sign
        if current is not None and current.until_t > until:
            until = current.until_t
        text = f"Vehicle coming, {det.speed_kmh:.0f} km/h"
        self._state.sign = SignState(self.unit_id, det.t, text, until, f"detection:{det.src}")
        return self._state.sign

    # ------------------------------------------------------------------ stretch

    def _stretch_radar(self, r: RadarReading, track: _Track) -> list[Out]:
        if track.measured or r.distance_m > self.stretch_cfg["measure_offset_m"]:
            return []
        if self.allowed_direction is not None and r.direction != self.allowed_direction:
            return []
        track.measured = True
        over = is_over_limit(r.speed_kmh, self.limit_kmh)
        warn = over and self.sign_enabled
        self._state.pending.append(_Pending(r.track_id, r.t, r.speed_kmh, r.direction, over, warn))
        if not warn:
            return []
        text = (f"Your speed {r.speed_kmh:.0f} km/h. Slow down" if self._number_is_theirs(r)
                else GENERIC_WARNING)
        until = r.t + self.stretch_cfg["sign_hold_s"]
        self._state.sign = SignState(self.unit_id, r.t, text, until, f"speed:{r.track_id}")
        return [self._state.sign]

    def _number_is_theirs(self, r: RadarReading) -> bool:
        """A speed on the shared board only when it clearly belongs to one vehicle: it is alone in the
        measurement zone, and no other driver's number is still showing (19 Dec review; the sign
        firmware does the same and shows "----")."""
        zone, fresh = self.stretch_cfg["measure_offset_m"], r.t - self.stretch_cfg["zone_stale_s"]
        others = [tid for tid, tr in self._state.tracks.items()
                  if tid != r.track_id and tr.last_t >= fresh and tr.distance_m <= zone]
        current = self._state.sign
        showing_other = (current is not None and current.until_t > r.t and current.text != GENERIC_WARNING
                         and current.cause != f"speed:{r.track_id}")
        return not others and not showing_other

    def _wrong_way_radar(self, r: RadarReading, track: _Track) -> list[Out]:
        if self.allowed_direction is None or track.wrong_way_sent:
            return []
        if not is_wrong_way(r.direction, self.allowed_direction, r.speed_kmh, self.wrong_way_min_kmh):
            track.wrong_way_count = 0
            return []
        track.wrong_way_count += 1
        if track.wrong_way_count < WRONG_WAY_READINGS:
            return []
        track.wrong_way_sent = True
        record = WrongWay(self._record_id(), self.unit_id, r.t, r.speed_kmh, None)
        self.log.append({"t": r.t, "kind": "wrong_way", "track_id": r.track_id,
                         "record_id": record.record_id, "speed_kmh": r.speed_kmh})
        return self._route_record(record, r.t, 0)

    def _attach_tag(self, p: _Pending) -> str | None:
        """The nearest tag read within the window that no other measured vehicle is closer to.

        Without the second condition an untagged two-wheeler would take the next car's read.
        """
        window = self.stretch_cfg["tag_window_s"]
        others = [q.t for q in self._state.pending] + [t for t in self._state.recent if t != p.t]
        near = [tr for tr in self._state.tags if abs(tr.t - p.t) <= window
                and all(abs(tr.t - q) >= abs(tr.t - p.t) for q in others)]
        if not near:
            return None
        best = min(near, key=lambda tr: abs(tr.t - p.t))
        self._state.tags.remove(best)
        return best.tag_hash

    def _match_upstream(self, own: PassReport) -> tuple[str, PassReport | None]:
        if self.upstream is None:
            return "first", None
        # A tag match holds even when the time is off (TRD section 4): a driver who slows down for the
        # sign arrives later than their old speed predicts, after their report has left the time pool.
        same_tag = self._state.upstream_tagged.get(own.tag_hash) if own.tag_hash is not None else None
        candidates = self._state.upstream_pool if same_tag is None else [same_tag]
        result = match(own, candidates, self.stretch_cfg["gap_m"],
                       self.match_cfg["window_min_s"], self.match_cfg["window_frac"],
                       self.match_cfg["ambiguity_s"], self.match_cfg.get("warned_floor_kmh"))
        if result.report is not None:
            self._consume(result.report)
        return result.method, result.report

    def _consume(self, report: PassReport) -> None:
        """A matched report can't match again, by time or by tag."""
        if report in self._state.upstream_pool:
            self._state.upstream_pool.remove(report)
        if report.tag_hash is not None and self._state.upstream_tagged.get(report.tag_hash) == report:
            del self._state.upstream_tagged[report.tag_hash]

    def _finalise_pass(self, p: _Pending, t: float) -> list[Out]:
        tag = self._attach_tag(p)
        if tag is not None:
            self.tag_store.seen(tag, p.t)
        own = PassReport(self.unit_id, p.t, p.speed_kmh, p.direction, tag, p.over_limit, p.warned)
        method, matched = self._match_upstream(own)
        self.log.append({"t": p.t, "kind": "pass", "track_id": p.track_id, "speed_kmh": p.speed_kmh,
                         "direction": p.direction, "tagged": tag is not None, "over_limit": p.over_limit,
                         "warned": p.warned, "match": method,
                         "matched_src": matched.src if matched else None,
                         "matched_t": matched.t if matched else None,
                         "matched_speed_kmh": matched.speed_kmh if matched else None})
        out = self._check_chain(own, matched, t)
        if self.downstream is not None:
            out.append(self._envelope(self.downstream, own, 0))
        return out

    def _check_chain(self, own: PassReport, matched: PassReport | None, t: float) -> list[Out]:
        """Violation if three in a row; otherwise pass the upstream report on as history when the
        same tagged vehicle has been over the tolerance at two units in a row."""
        if matched is None or own.tag_hash is None or matched.tag_hash != own.tag_hash:
            return []
        prior = self._state.history.pop(own.tag_hash, None)
        chain = [prior, matched, own] if prior is not None else [matched, own]
        order = [r.src for r in chain]
        if is_violation(chain, self.limit_kmh, self.tolerance, order):
            return self._emit_violation(chain, t)
        both_fast = all(is_violation_speed(r.speed_kmh, self.limit_kmh, self.tolerance)
                        for r in (matched, own))
        if both_fast and self.downstream is not None:
            return [self._envelope(self.downstream, matched, 0)]
        return []

    def _emit_violation(self, chain: list[PassReport], t: float) -> list[Out]:
        tag = chain[-1].tag_hash
        if tag is None:
            return []
        self.tag_store.flag(tag)
        a, b, c = chain[-3:]
        record = Violation(self._record_id(), tag, (a.src, b.src, c.src), (a.t, b.t, c.t),
                           (a.speed_kmh, b.speed_kmh, c.speed_kmh), True)
        self.log.append({"t": t, "kind": "violation", "record_id": record.record_id,
                         "units": list(record.units), "times": list(record.times),
                         "speeds": list(record.speeds)})
        return self._route_record(record, t, 0)

    def _receive_pass_report(self, env: Envelope, report: PassReport) -> None:
        if env.src != self.upstream:
            return
        if report.src == env.src:
            self._state.upstream_pool.append(report)
            self._expires(self._pool_expires(report))
            if report.tag_hash is not None:
                self._state.upstream_tagged.pop(report.tag_hash, None)  # keeps the dict in time order
                self._state.upstream_tagged[report.tag_hash] = report
        elif report.tag_hash is not None:
            self._state.history[report.tag_hash] = report  # the upstream unit's own upstream report
            self._expires(self._history_expires(report))

    def _last_expected(self, report: PassReport, hops: int) -> float:
        """The latest time the vehicle in `report`, sent from `hops` units upstream, could be finalised here
        and still fit the time window."""
        if report.speed_kmh <= 0:
            return -math.inf
        travel = hops * self.stretch_cfg["gap_m"] / (report.speed_kmh / KMH_PER_MS)
        window = max(self.match_cfg["window_min_s"], self.match_cfg["window_frac"] * travel)
        floor = self.match_cfg.get("warned_floor_kmh")
        if report.warned and floor is not None and report.speed_kmh > floor:
            travel = hops * self.stretch_cfg["gap_m"] / (floor / KMH_PER_MS)  # a slowed driver arrives later
        return report.t + travel + window + self.stretch_cfg["tag_window_s"]

    def _pool_expires(self, report: PassReport) -> float:
        """A tag hash is never kept longer than keep_s, however slow its vehicle is."""
        last = self._last_expected(report, 1)
        return last if report.tag_hash is None else min(last, report.t + self.keep_s)

    def _tag_expires(self, report: PassReport) -> float:
        """Until when a tag match makes sense: later than this it is a stop or another trip."""
        slowest = self.stretch_cfg["gap_m"] / (self.stretch_cfg["tag_min_speed_kmh"] / KMH_PER_MS)
        return report.t + min(slowest + self.stretch_cfg["tag_window_s"], self.keep_s)

    def _history_expires(self, report: PassReport) -> float:
        """As above for history from two units upstream, which only a driver still over the violation
        threshold can turn into a record. They may have eased off since, but not to below it."""
        slowest = min(report.speed_kmh, self.limit_kmh * (1.0 + self.tolerance))
        return min(self._last_expected(replace(report, speed_kmh=slowest), 2), report.t + self.keep_s)

    def _expires(self, t: float) -> None:
        self._state.next_drop = min(self._state.next_drop, t)

    def _drop_stale(self, t: float) -> None:
        s = self._state
        while s.upstream_tagged and t > self._tag_expires(next(iter(s.upstream_tagged.values()))):
            del s.upstream_tagged[next(iter(s.upstream_tagged))]
        if t <= s.next_drop:
            return
        keep_tag_s = 2 * self.stretch_cfg["tag_window_s"]
        s.upstream_pool = [u for u in s.upstream_pool if t <= self._pool_expires(u)]
        # History comes from two units upstream; a stale entry must never join a later chain.
        s.history = {h: r for h, r in s.history.items() if t <= self._history_expires(r)}
        s.tags = [tr for tr in s.tags if t <= tr.t + keep_tag_s]
        s.recent = [r for r in s.recent if t <= r + keep_tag_s]
        s.next_drop = min([self._pool_expires(u) for u in s.upstream_pool]
                          + [self._history_expires(r) for r in s.history.values()]
                          + [tr.t + keep_tag_s for tr in s.tags] + [r + keep_tag_s for r in s.recent],
                          default=math.inf)

    # ------------------------------------------------------------------ records and radio

    def _route_record(self, record: Violation | WrongWay, t: float, hops: int) -> list[Out]:
        if self.is_gateway:
            kind = "violation" if isinstance(record, Violation) else "wrong_way"
            return [AuthorityRecord(kind, record, t)]
        if self.downstream is None:
            return []
        return [self._envelope(self.downstream, record, hops)]

    def _envelope(self, dst: str | None, payload: Payload, hops: int) -> Envelope:
        if dst is None:
            raise ValueError(f"{self.unit_id}: no destination for {type(payload).__name__}")
        self._state.msg_count += 1
        return Envelope(f"{self.unit_id}:{self._state.msg_count}", self.unit_id, dst, hops, payload)

    def _record_id(self) -> str:
        self._state.record_count += 1
        return f"{self.unit_id}-R{self._state.record_count}"
