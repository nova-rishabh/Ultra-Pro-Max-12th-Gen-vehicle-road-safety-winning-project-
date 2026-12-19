"""Bench log to results/bench.csv (FINAL_PLAN S2). hardware/bench_log.py."""

from hardware.bench_log import summarise

SENDER = ["BOOT,10,0000abcd", "TX,1000,0000abcd,0,1,ok", "TX,2000,0000abcd,1,1,ok", "TX,3000,0000abcd,2,1,ok"]
RECEIVER = ["BOOT,5,00001234", "RX,1004,0000abcd,0,1,accepted", "RX,1010,0000abcd,0,1,duplicate",
            "RX,3007,0000abcd,2,1,accepted", "ERR,bad frame"]


def test_counts_received_missed_duplicates_and_latency():
    s = summarise(SENDER, RECEIVER, clock_offset_ms=0)
    assert (s["sent"], s["received"], s["missed"], s["duplicates"], s["expired"]) == (3, 2, 1, 1, 0)
    assert s["median_latency_ms"] == 5.5
