"""LoRa airtime and an unreliable link with retries. Design: docs/TRD.md section 4 (velink/lora.py)."""

from __future__ import annotations

import math

from numpy.random import Generator

from velink.messages import Ack, Envelope

LOW_DATA_RATE_SYMBOL_S = 0.016  # Semtech: low data-rate optimisation above 16 ms symbols
BITS_PER_BYTE = 8
HEADER_SYMBOLS = 8
PREAMBLE_EXTRA_SYMBOLS = 4.25


def airtime_s(payload_bytes: int, sf: int = 7, bw_hz: float = 125e3, cr: int = 1,
              preamble: int = 8, crc: bool = True, explicit_header: bool = True) -> float:
    """Semtech AN1200.13 time on air. Check value: 20 bytes, SF7, 125 kHz, CR 4/5 -> about 0.0566 s."""
    t_sym = 2 ** sf / bw_hz
    t_pre = (preamble + PREAMBLE_EXTRA_SYMBOLS) * t_sym
    de = 1 if t_sym > LOW_DATA_RATE_SYMBOL_S else 0
    numerator = (BITS_PER_BYTE * payload_bytes - 4 * sf + 28 + 16 * int(crc)
                 - 20 * int(not explicit_header))
    n_payload = HEADER_SYMBOLS + max(math.ceil(numerator / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return t_pre + n_payload * t_sym


class Link:
    """One radio hop. Each attempt is lost with probability `loss`; up to `retries` retries."""

    def __init__(self, loss: float, retries: int, backoff_s: float, rng: Generator,
                 sf: int = 7, bw_hz: float = 125e3, cr: int = 1, preamble: int = 8) -> None:
        self.loss = loss
        self.retries = retries
        self.backoff_s = backoff_s
        self.rng = rng
        self.sf = sf
        self.bw_hz = bw_hz
        self.cr = cr
        self.preamble = preamble

    def send(self, env: Envelope, t: float) -> float | None:
        """Delivery time at the next hop (airtime + ack airtime + backoffs), or None if every attempt was lost.

        The ack is assumed to arrive when the message does (ack loss is not modelled separately).
        """
        msg_air = airtime_s(env.size_bytes(), self.sf, self.bw_hz, self.cr, self.preamble)
        ack_air = airtime_s(Ack.PAYLOAD_BYTES + Envelope.HEADER_BYTES, self.sf, self.bw_hz, self.cr, self.preamble)
        elapsed = 0.0
        for attempt in range(self.retries + 1):
            if attempt > 0:
                elapsed += self.backoff_s
            elapsed += msg_air
            if self.rng.random() >= self.loss:
                return t + elapsed + ack_air
        return None
