# Log

Newest at the bottom. Append one line at the end of every work session, human or AI.
Format: `YYYY-MM-DD HH:MM | who | what | where`

- 2026-12-13 | Team | Picked Theme 1 after reviewing 16 ideas | WhatsApp, call
- 2026-12-14 19:30 | Rishabh, Shaurya, Aaryav | Call: chose Aaryav's VE Link idea; set roles | call
- 2026-12-14 22:00 | Claude (Rishabh's) | Checked the facts (V2V draft rule, FASTag, prior art, event rules); refined the idea | docs/SOURCES.md, docs/IDEA.md
- 2026-12-14 23:00 | Claude (Rishabh's) | Wrote the build plan, assumptions, decisions, README skeleton and agent rules | docs/, README.md, AGENTS.md
- 2026-12-15 00:30 | Claude (Rishabh's) | Wrote PRD, TRD (architecture, fixed interfaces, algorithms, sim design, file formats), TEST_PLAN, TASKS (T01 to T32); set up config/default.toml, velink/ messages and config (working) plus stubs, sim/, road-video/, dashboard/ placeholders, pyproject, tests; pytest 4 passed on Python 3.11 | docs/, config/, velink/, tests/
- 2026-12-15 01:00 | Claude (Rishabh's) | Setup check on Python 3.11 (Windows): pip install -r requirements.txt, all imports, sumo 1.29.0, a 50-step libsumo run and pytest (4 passed) all work. Added libsumo and traci to requirements (not bundled with eclipse-sumo) | requirements.txt, README.md
- 2026-12-15 01:45 | Claude (Rishabh's) | Prior-art check: every part exists somewhere, the combination doesn't; downstream check and warn-then-fine-if-ignored not found. Wrote PRIOR_ART.md, rewrote IDEA.md novelty (removed the wrong claim that no sign measures its own effect), added sources | docs/PRIOR_ART.md, docs/IDEA.md, docs/SOURCES.md
- 2026-12-15 02:10 | Claude (Rishabh's) | Flow 2 now leads everywhere; two-phone filming and the real matching test added (PLAN 8, PRD V4/M8, TRD 7, TEST_PLAN 4, TASKS T06/T13/T14/T19b); plan frozen | docs/
- 2026-12-14 21:15 | Claude (Shaurya's, subagent) | T19/T19b: road-video tools (speed_from_video.py MOG2 + centroid tracking, check.py, match_real.py, shared calib.py), [video] config section and ASSUMPTIONS rows, tests/test_video.py on a synthetic clip; pytest 69 passed; no real video run yet, no results written | road-video/, config/, docs/ASSUMPTIONS.md, tests/
- 2026-12-14 21:27 | Claude (Shaurya's, peer session) | Dashboard (T24: Map, Village, Curve, Records, Results; placeholder banner; empty-state hints; 18 tests), README sections 3 to 5, video script draft (T20, Flow 2 first, numbers [TBD] unless in SOURCES), library credits | dashboard/, tests/test_dashboard.py, README.md, docs/VIDEO_SCRIPT.md, docs/SOURCES.md
- 2026-12-14 21:40 | Claude (Shaurya's) | velink (privacy, rules, match, lora, unit), SUMO simulation of both flows on placeholder roads and traffic, scoring and six experiments, review fixes; merged the dashboard, README 3 to 5 and video script from Claude (Shaurya's, second session); pytest 88 passed on Python 3.11 (Linux); PR to main | velink/, sim/, tests/, config/, docs/
- 2026-12-15 01:03 | Codex | Proposed optional offline toll relay from feat/core-sim. Added four-carrier sharing, incident IDs, 240 s cooldown, mock review deduplication and dashboard trace. Local suite passed 97 tests. Placeholder traffic only. | velink/relay.py, sim/relay.py, sim/run.py, tests/test_v2v_relay.py, dashboard/app.py, docs/TRD.md
