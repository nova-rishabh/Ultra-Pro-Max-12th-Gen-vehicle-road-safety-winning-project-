# Results

## ESP-NOW delivery on two boards · 19 December 2026

An ESP32 DevKit broadcast 300 test alerts on channel 1. An ESP32-C3 accepted all 300 unique alerts. The sender and receiver recorded the same sequence numbers in each run. The receiver reported zero duplicates and zero queue drops.

[VehiLink_Three_Run_Results.csv](VehiLink_Three_Run_Results.csv) · [VehiLink_Three_Run_Evidence.zip](VehiLink_Three_Run_Evidence.zip?raw=true)

| Trigger | Radio mode | Run ID | Sent | Received | Missed |
|---|---|---|---:|---:|---:|
| Automatic | Standard, 1 Mb/s | `e63192d7` | 100 | 100 | 0 |
| Automatic | Long range, 250 kb/s | `48312f1d` | 100 | 100 | 0 |
| BOOT button | Standard, 1 Mb/s | `e27567ef` | 100 | 100 | 0 |

The two automatic runs used a nominal 250 ms interval. The manual run ended after the sender registered 100 button presses. Each broadcast contained a four-byte test prefix and the project's 14-byte [hazard alert](../firmware/common/alert.h). Only the second run used long-range mode.

**Scope.** The boards communicated directly in one bench setup. Their separation was unmeasured. These runs establish delivery under those conditions. They do not establish 250 m coverage, in-car performance, one-way latency, mesh relaying or driver response. The complete retrofit, roadside units and separate LR V3 proposal remain untested by these runs.

### Verify the counts

The [sender](espnow_sender.log) and [receiver](espnow_receiver.log) files are excerpts transcribed from Arduino Serial Monitor. Each run has a summary and a 100-bit sequence map. Position 0 corresponds to the first attempt. The receiver map counts each accepted sequence once. USB timestamps come from the host, and the board clocks are independent.

Extract the evidence ZIP. In the extracted folder, run the following with Python 3.9 or newer, choosing a fresh output name each time.

```sh
python score.py --selftest
python score.py sender.log receiver.log recheck.csv
```

Compare `recheck.csv` with the published CSV. The first command checks the scorer with synthetic inputs. The second uses the recorded board summaries. The project's `hardware/bench_log.py` needs complete packet streams, so this test uses the summary scorer supplied in the ZIP.

### Repeat the bench test

The ZIP includes both sketches and the shared header. On two spare boards, use Arduino-ESP32 4.0.0 with these board profiles.

| Sketch | Board | Role |
|---|---|---|
| `firmware/VehiLinkSender` | ESP32 Dev Module | DevKit sender |
| `firmware/VehiLinkBench` | ESP32C3 Dev Module, USB CDC On Boot enabled | C3 receiver |

Open both serial monitors at 115200 baud. Send `?` to each and check for `READY` and a passing local check. Send `T` to the DevKit for the two automatic runs. After `DONE`, send `P` to the DevKit and press and release its BOOT button until it reports `DONE`. Send `?` to each board and save the matching summaries and bitmaps before disconnecting. The new run IDs will differ.

## Simulations

The crossing, recheck, bend and radio-load files in this directory describe modelled scenarios. See the [reproduction commands](../README.md#4-setup-and-run). Regenerate the output files with their scripts and keep measured data separate.
