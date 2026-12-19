// Host test for the Place bytes and relevance rule in firmware/common/alert.h; the cases mirror
// tests/test_alerts.py. Run by tests/test_firmware.py.
#include <stdio.h>

#include "alert.h"

static int failures = 0;
#define CHECK(cond)                                          \
  do {                                                       \
    if (!(cond)) {                                           \
      printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
      failures++;                                            \
    }                                                        \
  } while (0)

constexpr double M_PER_DEG_LAT = 111195.0;
constexpr float R = 500.0f, CONE = 45.0f;
const uint8_t GNSS = alert::FLAG_GNSS_POSITION | alert::FLAG_GNSS_TIME;

static alert::Place north(double m, float heading = 0.0f, uint8_t flags = GNSS) {
  return alert::Place{31.0 + m / M_PER_DEG_LAT, 77.0, heading, flags};
}

int main() {
  alert::Place me = north(0);
  alert::Place p{31.4631234, 76.2945678, 271.25f, alert::FLAG_GNSS_POSITION};
  alert::Alert a{};
  a.len = alert::encodePlace(p, a.payload);
  alert::Place q{};
  CHECK(a.len == 11 && alert::decodePlace(a, q));
  CHECK(fabs(q.lat - p.lat) < 1e-7 && fabs(q.lon - p.lon) < 1e-7 && q.headingDeg == 271.25f && q.flags == p.flags);

  alert::Place ahead = north(200), behind = north(-200), opposite = north(200, 180.0f), far = north(2000);
  alert::Place beside{31.0, 77.0 + 60 / (M_PER_DEG_LAT * 0.857), 0.0f, GNSS};
  alert::Place noFix = north(200, 0.0f, 0);
  CHECK(alert::relevance(&ahead, &me, R, CONE) == alert::RELEVANT);
  CHECK(alert::relevance(&behind, &me, R, CONE) == alert::BEHIND);
  CHECK(alert::relevance(&opposite, &me, R, CONE) == alert::OTHER_DIRECTION);
  CHECK(alert::relevance(&far, &me, R, CONE) == alert::TOO_FAR);
  CHECK(alert::relevance(&beside, &me, R, CONE) == alert::BEHIND);
  CHECK(alert::relevance(&noFix, &me, R, CONE) == alert::UNVERIFIED);
  CHECK(alert::relevance(&ahead, nullptr, R, CONE) == alert::UNVERIFIED);
  if (failures == 0) printf("alert: all passed\n");
  return failures == 0 ? 0 : 1;
}
