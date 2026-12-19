// Host test for firmware/common/tracker.h, run by tests/test_firmware.py (g++ -std=c++17).
#include <stdio.h>

#include "tracker.h"

using tracker::Measurement;
using tracker::Reading;

static int failures = 0;
#define CHECK(cond)                                          \
  do {                                                       \
    if (!(cond)) {                                           \
      printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
      failures++;                                            \
    }                                                        \
  } while (0)

// The sign's values (firmware/sign/src/main.cpp).
static const tracker::Config CFG{40.0f, 4.0f, 8.0f, 1000};
constexpr uint32_t FRAME_MS = 100;

// Vehicles at constant speed toward the sign; `startM` is each one's distance at t = 0.
struct Drive {
  int n;
  float speedKmh[4], startM[4];
  float at(int i, uint32_t ms) const { return startM[i] - speedKmh[i] / 3.6f * ms / 1000.0f; }
};

// Runs `d` for `ms` with the radar seeing out to 100 m; returns all measurements in order.
static int run(const Drive& d, uint32_t ms, Measurement* all, uint8_t* maxInZone = nullptr) {
  tracker::Tracker t(CFG);
  int total = 0;
  for (uint32_t now = 0; now <= ms; now += FRAME_MS) {
    Reading r[4];
    uint8_t n = 0;
    for (int i = 0; i < d.n; i++) {
      float dist = d.at(i, now);
      if (dist > 0 && dist <= 100) r[n++] = Reading{d.speedKmh[i], dist};
    }
    Measurement out[tracker::MAX_TRACKS];
    uint8_t m = t.update(r, n, now, out);
    for (uint8_t k = 0; k < m; k++) all[total++] = out[k];
    if (maxInZone && t.inZone() > *maxInZone) *maxInZone = t.inZone();
  }
  return total;
}

static void one_vehicle_is_measured_once() {
  Measurement all[16];
  int n = run(Drive{1, {55}, {90}}, 8000, all);
  CHECK(n == 1);
  CHECK(all[0].speedKmh == 55);
}

static void compliant_leader_does_not_hide_speeding_follower() {
  // 38 km/h leader, 55 km/h follower 20 m behind: the old 3 s re-arm rule never warned the follower.
  Measurement all[16];
  int n = run(Drive{2, {38, 55}, {60, 80}}, 8000, all);
  CHECK(n == 2);
  CHECK(all[0].speedKmh == 38 && all[1].speedKmh == 55);
  CHECK(all[0].trackId != all[1].trackId);
}

static void two_abreast_are_two_tracks_in_the_zone() {
  Measurement all[16];
  uint8_t maxInZone = 0;
  int n = run(Drive{2, {50, 30}, {70, 70}}, 8000, all, &maxInZone);
  CHECK(n == 2);
  CHECK(maxInZone >= 2);
}

static void vehicle_first_seen_inside_zone_is_measured_at_once() {
  tracker::Tracker t(CFG);
  Measurement out[tracker::MAX_TRACKS];
  Reading r{62, 25};
  CHECK(t.update(&r, 1, 0, out) == 1);
  CHECK(out[0].speedKmh == 62);
}

static void lost_track_is_dropped_and_next_vehicle_gets_new_id() {
  tracker::Tracker t(CFG);
  Measurement out[tracker::MAX_TRACKS];
  Reading a{50, 30};
  CHECK(t.update(&a, 1, 0, out) == 1);
  uint16_t first = out[0].trackId;
  CHECK(t.update(nullptr, 0, 2000, out) == 0);
  CHECK(t.inZone() == 0);
  Reading b{50, 30};
  CHECK(t.update(&b, 1, 2100, out) == 1);
  CHECK(out[0].trackId != first);
}

int main() {
  one_vehicle_is_measured_once();
  compliant_leader_does_not_hide_speeding_follower();
  two_abreast_are_two_tracks_in_the_zone();
  vehicle_first_seen_inside_zone_is_measured_at_once();
  lost_track_is_dropped_and_next_vehicle_gets_new_id();
  if (failures == 0) printf("tracker: all passed\n");
  return failures == 0 ? 0 : 1;
}
