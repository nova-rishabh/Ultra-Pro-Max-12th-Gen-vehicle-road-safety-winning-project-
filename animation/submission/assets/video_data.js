// Written by sim/video_data.py from results/*.csv. Do not edit by hand.
window.VIDEO = {
 "crossing": {
  "off": {
   "share_over": {
    "mean": 77.3,
    "min": 74.2,
    "max": 80.4
   },
   "mean_kmh": 46.9,
   "p85_kmh": 56.4,
   "valid": 730,
   "eligible": 769,
   "valid_share": 95.0,
   "seeds": 10,
   "generic_share": null
  },
  "on": {
   "share_over": {
    "mean": 53.7,
    "min": 50.0,
    "max": 58.7
   },
   "mean_kmh": 43.5,
   "p85_kmh": 53.4,
   "valid": 728,
   "eligible": 768,
   "valid_share": 94.7,
   "seeds": 10,
   "generic_share": 55.4
  },
  "response": 0.3,
  "on_at_20": 62.3,
  "on_at_50": 39.8
 },
 "histogram": {
  "edges": [
   20,
   22,
   24,
   26,
   28,
   30,
   32,
   34,
   36,
   38,
   40,
   42,
   44,
   46,
   48,
   50,
   52,
   54,
   56,
   58,
   60,
   62,
   64,
   66,
   68,
   70,
   72,
   74,
   76,
   78,
   80
  ],
  "off": {
   "n": 7302,
   "share": [
    0.00192,
    0.00315,
    0.00438,
    0.00972,
    0.01369,
    0.0215,
    0.02588,
    0.03985,
    0.043,
    0.06396,
    0.07053,
    0.08258,
    0.08614,
    0.09025,
    0.0819,
    0.07532,
    0.06806,
    0.05902,
    0.0456,
    0.03287,
    0.02534,
    0.02082,
    0.01219,
    0.00753,
    0.00548,
    0.0037,
    0.00192,
    0.00151,
    0.00123,
    0.00096
   ],
   "over": 77.3
  },
  "on": {
   "n": 7277,
   "share": [
    0.00192,
    0.00261,
    0.00605,
    0.00811,
    0.0147,
    0.0224,
    0.03023,
    0.08108,
    0.15336,
    0.14292,
    0.07434,
    0.05332,
    0.05758,
    0.06033,
    0.05483,
    0.05208,
    0.04425,
    0.04123,
    0.0257,
    0.02034,
    0.01718,
    0.01292,
    0.00797,
    0.00481,
    0.00289,
    0.00179,
    0.00247,
    0.0011,
    0.00082,
    0.00069
   ],
   "over": 53.7
  }
 },
 "recheck": {
  "on": {
   "share_over": {
    "mean": 53.3,
    "min": 49.0,
    "max": 60.2
   },
   "mean_kmh": 43.2,
   "confident": 99,
   "ambiguous": 225,
   "unmatched": 6,
   "wrong": 18,
   "wrong_share": 17.8
  },
  "off": {
   "share_over": {
    "mean": 78.6,
    "min": 75.3,
    "max": 81.7
   },
   "mean_kmh": 47.3,
   "confident": 179,
   "ambiguous": 138,
   "unmatched": 14,
   "wrong": 25,
   "wrong_share": 13.9
  }
 },
 "radio": {
  "vehicles": [
   50,
   100,
   200,
   500
  ],
  "highest": {
   "fcfs": [
    {
     "delivery": 98.95,
     "p95_ms": 30.72
    },
    {
     "delivery": 99.7,
     "p95_ms": 40.99
    },
    {
     "delivery": 95.69,
     "p95_ms": 38.15
    },
    {
     "delivery": 84.03,
     "p95_ms": 44.46
    }
   ],
   "prio": [
    {
     "delivery": 100.0,
     "p95_ms": 3.97
    },
    {
     "delivery": 99.17,
     "p95_ms": 4.21
    },
    {
     "delivery": 97.35,
     "p95_ms": 4.41
    },
    {
     "delivery": 84.81,
     "p95_ms": 5.53
    }
   ],
   "prio3": [
    {
     "delivery": 100.0,
     "p95_ms": 3.55
    },
    {
     "delivery": 99.62,
     "p95_ms": 4.16
    },
    {
     "delivery": 99.49,
     "p95_ms": 4.07
    },
    {
     "delivery": 97.55,
     "p95_ms": 4.87
    }
   ],
   "slots": [
    {
     "delivery": 98.06,
     "p95_ms": 682.41
    },
    {
     "delivery": 95.03,
     "p95_ms": 677.46
    },
    {
     "delivery": 93.24,
     "p95_ms": 715.3
    },
    {
     "delivery": 77.18,
     "p95_ms": 827.55
    }
   ],
   "beacon_fcfs": [
    {
     "delivery": 68.84,
     "p95_ms": 60.17
    },
    {
     "delivery": 31.67,
     "p95_ms": 71.23
    },
    {
     "delivery": 7.37,
     "p95_ms": 64.39
    },
    {
     "delivery": 0.07,
     "p95_ms": 12.38
    }
   ],
   "beacon_prio": [
    {
     "delivery": 70.09,
     "p95_ms": 5.24
    },
    {
     "delivery": 32.78,
     "p95_ms": 5.55
    },
    {
     "delivery": 6.91,
     "p95_ms": 4.99
    },
    {
     "delivery": 0.07,
     "p95_ms": 3.06
    }
   ],
   "beacon_prio3": [
    {
     "delivery": 93.94,
     "p95_ms": 5.11
    },
    {
     "delivery": 80.39,
     "p95_ms": 5.38
    },
    {
     "delivery": 56.4,
     "p95_ms": 5.44
    },
    {
     "delivery": 12.64,
     "p95_ms": 5.79
    }
   ],
   "ch3": [
    {
     "delivery": 98.95,
     "p95_ms": 30.72
    },
    {
     "delivery": 100.0,
     "p95_ms": 38.28
    },
    {
     "delivery": 99.12,
     "p95_ms": 37.3
    },
    {
     "delivery": 97.46,
     "p95_ms": 41.1
    }
   ]
  },
  "beacon_prio3_low_500": {
   "delivery": 12.28,
   "p95_ms": 222.41
  },
  "lora": {
   "sf7": {
    "airtime_ms": 51.456,
    "alerts_per_hour": 699,
    "payload_bytes": 16
   },
   "sf12": {
    "airtime_ms": 1318.912,
    "alerts_per_hour": 27,
    "payload_bytes": 16
   }
  }
 },
 "rain": {
  "0.6": {
   "valid_share": 60.2,
   "warnings_per_hour": 357,
   "share_over_on": 62.0
  },
  "0.8": {
   "valid_share": 79.3,
   "warnings_per_hour": 482,
   "share_over_on": 57.2
  },
  "0.95": {
   "valid_share": 94.7,
   "warnings_per_hour": 577,
   "share_over_on": 53.7
  }
 },
 "bend": {
  "70": {
   "pairs": 5750,
   "both_warned": 37.4,
   "per_driver": 67
  },
  "100": {
   "pairs": 5750,
   "both_warned": 59.9,
   "per_driver": 79
  },
  "150": {
   "pairs": 5750,
   "both_warned": 81.3,
   "per_driver": 90
  }
 },
 "rebound": {
  "0": 53.7,
  "8": 77.5,
  "16": 77.3,
  "20": 77.3,
  "23": 66.5
 },
 "sourced": {
  "deaths_2024": {
   "value": 177175,
   "text": "1,77,175",
   "source": "MoRTH, Road Accidents in India 2024"
  },
  "overspeed_death_share": {
   "value": 70.28,
   "text": "70.28%",
   "source": "MoRTH, Road Accidents in India 2024, Table 3.1"
  },
  "rural_death_share": {
   "value": 70.8,
   "text": "70.8%",
   "source": "MoRTH, Road Accidents in India 2024, Table 7.1"
  },
  "cost_sign_unit_inr": {
   "value": 5862,
   "text": "₹5,862",
   "source": "README section 5, without battery"
  },
  "cost_recheck_unit_inr": {
   "value": 3502,
   "text": "₹3,502",
   "source": "README section 5, without battery"
  },
  "cost_crossing_inr": {
   "value": 9364,
   "text": "₹9,364",
   "source": "README section 5, before batteries"
  },
  "cost_box_inr": {
   "value": 606,
   "text": "₹606",
   "source": "README section 5"
  },
  "radar_rated_m": {
   "value": 100,
   "text": "100 m",
   "source": "HLK-LD2451 datasheet (docs/SOURCES.md)"
  }
 }
};
