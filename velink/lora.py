"""LoRa airtime and an unreliable link with retries. Design: docs/TRD.md section 4 (velink/lora.py)."""

from __future__ import annotations

from numpy.random import Generator

from velink.messages import Envelope


def airtime_s(payload_bytes: int, sf: int = 7, bw_hz: float = 125e3, cr: int = 1,
              preamble: int = 8, crc: bool = True, explicit_header: bool = True) -> float:
    """Semtech AN1200.13 time on air. Check value: 20 bytes, SF7, 125 kHz, CR 4/5 -> about 0.0566 s."""
    raise NotImplementedError("T05: Shaurya")


class Link:
    """One radio hop. Each attempt is lost with probability `loss`; up to `retries` retries."""

    def __init__(self, loss: float, retries: int, backoff_s: float, rng: Generator,
                 sf: int = 7, bw_hz: float = 125e3) -> None:
        raise NotImplementedError("T05: Shaurya")

    def send(self, env: Envelope, t: float) -> float | None:
        """Delivery time at the next hop (airtime + ack airtime + backoffs), or None if every attempt was lost."""
        raise NotImplementedError("T05: Shaurya")
