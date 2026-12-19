// Multi-target tracking for the radar sign. The HLK-LD2451 reports several targets per frame (angle,
// distance, direction, speed, signal-to-noise ratio) but no persistent ID (serial protocol V1.03, Table 9),
// so the sign keeps its own tracks: a reading joins the track whose predicted distance and speed it fits,
// otherwise it starts a new track. Each track is measured once, when it first reaches the measurement
// line, so a compliant vehicle in the zone no longer hides a speeding vehicle right behind it.
// Header-only with no Arduino calls, so tests/firmware/tracker_test.cpp compiles it on the host.
// Track swaps, merged targets and lane changes still need the bench check in hardware/README.md.
#pragma once
#include <math.h>
#include <stdint.h>

namespace tracker {

constexpr uint8_t MAX_TRACKS = 8;
constexpr float KMH_PER_MS = 3.6f;

struct Reading {
  float speedKmh;   // approaching speed
  float distanceM;  // distance from the sign
};

struct Config {
  float measureM;      // measurement line, this far before the sign
  float gateM;         // a reading joins a track only within this distance of its predicted position
  float speedGateKmh;  // ... and within this speed of its last speed
  uint32_t dropMs;     // a track not seen for this long has left (or is lost)
};

struct Measurement {
  uint16_t trackId;
  float speedKmh;
};

class Tracker {
 public:
  explicit Tracker(const Config& c) : cfg_(c) {}

  // Feeds one radar frame of `n` readings. Writes the tracks that reached the measurement line in this
  // frame to `out` (room for MAX_TRACKS) and returns how many.
  uint8_t update(const Reading* r, uint8_t n, uint32_t nowMs, Measurement* out) {
    for (Track& t : t_)
      if (t.used && nowMs - t.lastMs > cfg_.dropMs) t.used = false;

    bool readingTaken[MAX_TRACKS] = {}, trackTaken[MAX_TRACKS] = {};
    if (n > MAX_TRACKS) n = MAX_TRACKS;
    uint8_t found = 0;
    // Greedy nearest-first assignment: at most 8 x 8 pairs, so a full scan per step is cheap.
    while (true) {
      int bestR = -1, bestT = -1;
      float bestErr = cfg_.gateM;
      for (uint8_t i = 0; i < n; i++) {
        if (readingTaken[i]) continue;
        for (uint8_t k = 0; k < MAX_TRACKS; k++) {
          const Track& t = t_[k];
          if (!t.used || trackTaken[k] || fabsf(r[i].speedKmh - t.speedKmh) > cfg_.speedGateKmh) continue;
          float predicted = t.distanceM - t.speedKmh / KMH_PER_MS * float(nowMs - t.lastMs) / 1000.0f;
          float err = fabsf(r[i].distanceM - predicted);
          if (err <= bestErr) bestErr = err, bestR = i, bestT = k;
        }
      }
      if (bestR < 0) break;
      readingTaken[bestR] = trackTaken[bestT] = true;
      found += observe(t_[bestT], r[bestR], nowMs, out + found);
    }
    for (uint8_t i = 0; i < n; i++) {
      if (readingTaken[i]) continue;
      Track& t = freeSlot();
      t = Track{true, nextId_++, r[i].distanceM, r[i].speedKmh, nowMs, false};
      // A vehicle first seen inside the zone (hidden behind a truck until now) is measured at once.
      found += observe(t, r[i], nowMs, out + found);
    }
    return found;
  }

  // Tracks inside the measurement zone now. More than one means a number on the sign could belong to
  // any of them, so the sign shows a generic warning instead.
  uint8_t inZone() const {
    uint8_t c = 0;
    for (const Track& t : t_) c += t.used && t.distanceM <= cfg_.measureM;
    return c;
  }

 private:
  struct Track {
    bool used;
    uint16_t id;
    float distanceM, speedKmh;
    uint32_t lastMs;
    bool measured;
  };

  uint8_t observe(Track& t, const Reading& r, uint32_t nowMs, Measurement* out) {
    t.distanceM = r.distanceM;
    t.speedKmh = r.speedKmh;
    t.lastMs = nowMs;
    if (t.measured || r.distanceM > cfg_.measureM) return 0;
    t.measured = true;
    *out = Measurement{t.id, r.speedKmh};
    return 1;
  }

  Track& freeSlot() {
    Track* oldest = &t_[0];
    for (Track& t : t_) {
      if (!t.used) return t;
      if (t.lastMs < oldest->lastMs) oldest = &t;
    }
    return *oldest;  // all 8 in use: the stalest track is the likeliest to have left
  }

  Config cfg_;
  Track t_[MAX_TRACKS] = {};
  uint16_t nextId_ = 1;
};

}  // namespace tracker
