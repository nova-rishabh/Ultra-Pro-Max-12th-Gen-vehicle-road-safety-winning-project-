// Hazard alert wire format, the same bytes as velink/messages.py (docs/TRD.md section 13).
// Little-endian, 14-byte header + at most 32 bytes of payload. Header-only so both firmwares share it.
#pragma once
#include <stdint.h>
#include <string.h>

namespace alert {

enum Type : uint8_t { ONCOMING_AT_BEND = 1, SLOW_VEHICLE_IN_FOG = 2, HAZARD_AHEAD = 3, SPEED_ADVISORY = 4, STATISTICS = 5 };
enum Priority : uint8_t { P_HIGHEST = 0, P_HIGH = 1, P_MEDIUM = 2, P_LOW = 3 };  // P_ prefix: Arduino defines HIGH and LOW as macros

constexpr size_t HEADER_BYTES = 14;
constexpr size_t MAX_PAYLOAD = 32;
constexpr size_t MAX_BYTES = HEADER_BYTES + MAX_PAYLOAD;
constexpr uint8_t HELD = 16;  // alerts a receiver keeps for duplicate checks

inline Priority priorityOf(uint8_t type) {
  switch (type) {
    case ONCOMING_AT_BEND: return P_HIGHEST;
    case SLOW_VEHICLE_IN_FOG: case HAZARD_AHEAD: return P_HIGH;
    case SPEED_ADVISORY: return P_MEDIUM;
    default: return P_LOW;
  }
}

struct Alert {
  uint8_t type;
  uint32_t sender;      // random per trip, never a plate
  uint16_t seq;
  uint32_t createdMs;   // GNSS time if available, else the sender's clock
  uint16_t lifetimeDs;  // tenths of a second; expiry = created + lifetime
  uint8_t len;
  uint8_t payload[MAX_PAYLOAD];
  uint32_t expiresMs() const { return createdMs + uint32_t(lifetimeDs) * 100; }
};

inline void put16(uint8_t* p, uint16_t v) { p[0] = v; p[1] = v >> 8; }
inline void put32(uint8_t* p, uint32_t v) { for (int i = 0; i < 4; i++) p[i] = v >> (8 * i); }
inline uint16_t get16(const uint8_t* p) { return p[0] | (p[1] << 8); }
inline uint32_t get32(const uint8_t* p) { return p[0] | (p[1] << 8) | (uint32_t(p[2]) << 16) | (uint32_t(p[3]) << 24); }

// Returns the number of bytes written, or 0 if the payload is too long.
inline size_t encode(const Alert& a, uint8_t* out) {
  if (a.len > MAX_PAYLOAD) return 0;
  out[0] = (a.type << 4) | (priorityOf(a.type) << 2);
  put32(out + 1, a.sender);
  put16(out + 5, a.seq);
  put32(out + 7, a.createdMs);
  put16(out + 11, a.lifetimeDs);
  out[13] = a.len;
  memcpy(out + HEADER_BYTES, a.payload, a.len);
  return HEADER_BYTES + a.len;
}

// False if the frame is short or truncated.
inline bool decode(const uint8_t* in, size_t n, Alert& a) {
  if (n < HEADER_BYTES) return false;
  a.type = in[0] >> 4;
  a.sender = get32(in + 1);
  a.seq = get16(in + 5);
  a.createdMs = get32(in + 7);
  a.lifetimeDs = get16(in + 11);
  a.len = in[13];
  if (a.len > MAX_PAYLOAD || n < HEADER_BYTES + a.len) return false;
  memcpy(a.payload, in + HEADER_BYTES, a.len);
  return true;
}

enum Verdict { ACCEPTED, EXPIRED, DUPLICATE };

// Drops expired alerts and repeats (same sender and sequence). A missing or stale alert means
// "no information", never "all clear": there is no clear state to show.
class Receiver {
 public:
  Verdict accept(const Alert& a, uint32_t nowMs) {
    forget(nowMs);
    if (int32_t(nowMs - a.expiresMs()) >= 0) return EXPIRED;
    for (uint8_t i = 0; i < HELD; i++)
      if (used_[i] && held_[i].sender == a.sender && held_[i].seq == a.seq) return DUPLICATE;
    uint8_t slot = 0;
    for (uint8_t i = 0; i < HELD; i++) if (!used_[i]) { slot = i; break; } else if (held_[i].expiresMs() < held_[slot].expiresMs()) slot = i;
    held_[slot] = a;
    used_[slot] = true;
    return ACCEPTED;
  }
  // The highest-priority unexpired alert, or nullptr (no information).
  const Alert* top(uint32_t nowMs) {
    forget(nowMs);
    const Alert* best = nullptr;
    for (uint8_t i = 0; i < HELD; i++)
      if (used_[i] && (!best || priorityOf(held_[i].type) < priorityOf(best->type))) best = &held_[i];
    return best;
  }

 private:
  void forget(uint32_t nowMs) {
    for (uint8_t i = 0; i < HELD; i++)
      if (used_[i] && int32_t(nowMs - held_[i].expiresMs()) >= 0) used_[i] = false;
  }
  Alert held_[HELD];
  bool used_[HELD] = {false};
};

}  // namespace alert
