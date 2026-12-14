# Assumptions in the simulation

Every model parameter lives here with its value and where it comes from. "Assumption" means we picked it; the README must say so. Change a value here first, then in the code.

| Parameter | Value | Range swept | Source |
|---|---|---|---|
| Radar range | 70 m | 30 to 70 m | Users' reports for HLK-LD2451 24 GHz radar (forum.arduino.cc thread 1328105); not a measured value |
| Radar speed noise | 1 km/h (standard deviation) | 0.5 to 3 km/h | Assumption |
| Radar detection rate, clear weather | 95% | 80 to 100% | Assumption |
| Radar detection rate, heavy rain | 80% | 60 to 95% | Assumption |
| FASTag read rate (4+ wheelers) | 90% | 70 to 100% | Assumption; no published read rate at speed found |
| Vehicles with FASTag | All four-wheelers and above; no two-wheelers | | Mandatory for M and N categories since Feb 2021 (SOURCES.md) |
| V2V-equipped share | swept | 0, 10, 25, 50, 100% | Only new vehicles from Oct 2028 (SOURCES.md) |
| V2V range | 300 m | 150 to 300 m | Assumption |
| Driver reaction time | 2.5 s | | Commonly used in Indian road design; IRC source to be added |
| Share of warned drivers who slow | swept | 0 to 100% | An input, never a result |
| Speed limit, village stretch | from the posted sign on the chosen road, else 40 km/h | | Posted sign, else assumption |
| Violation tolerance | limit + 10% | 5 to 15% | Assumption |
| Unit spacing (Flow 2) | 250 m | 150 to 500 m | Assumption |
| LoRa settings | SF7, 125 kHz | | Assumption; airtime from the Semtech formula |
| LoRa packet loss | 5% | 0 to 20% | Assumption |
| Tag ID kept for non-violators | 10 minutes | | Design choice |
| Traffic volume and mix | from our road video | | Our own count |
| Traffic speeds | from our road video | | Our own measurement |
