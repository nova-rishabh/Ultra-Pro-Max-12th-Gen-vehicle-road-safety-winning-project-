# Firmware (compiles, untested on boards)

| Folder | Board | What it does |
|---|---|---|
| `common/alert.h` | | Hazard-alert bytes, the same layout as `velink/messages.py` (docs/TRD.md section 13), and the receiver that drops expired and repeated alerts |
| `retrofit/` | ESP32 DevKit | ESP-NOW send and receive, OLED warning, buzzer on Highest and High, button as a manual hazard, one serial log line per message |
| `sign/` | ESP32 DevKit | Radar over UART, warns at once over the limit, speed display and "SLOW DOWN" panel, Medium-priority advisory over LoRa (SX1262, 866 MHz) |

Build with PlatformIO: `pio run -d firmware/retrofit` and `pio run -d firmware/sign`. Both build with PlatformIO 6.9.0 for the ESP32 DevKit (retrofit: 58% flash, 14% RAM; sign: 24% flash, 7% RAM). Untested on hardware; wiring and parts in [hardware/README.md](../hardware/README.md).
