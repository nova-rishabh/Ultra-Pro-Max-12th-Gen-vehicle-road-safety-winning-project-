# Decisions

One line per decision, newest at the bottom. Never edit an old line; a reversal is a new line.

| Date | Decision | Why | Who |
|---|---|---|---|
| 13 Dec | Theme 1: safer speeds on rural roads and highways. Theme 3 out | Too many teams will pick emergency care | Team call |
| 14 Dec | Build Aaryav's VE Link idea, refined | Strongest idea of the round | Team call |
| 14 Dec | The roadside unit is the core and senses every vehicle by radar; V2V is an upgrade path | V2V comes only in new vehicles from Oct 2028 and only helps when both vehicles have it | Rishabh |
| 14 Dec | Penalties stay in, through FASTag plus a plate photo | Every four-wheeler already carries FASTag | Rishabh |
| 14 Dec | Build both flows: blind-curve warning and village speed stretch | Rishabh's call | Rishabh |
| 14 Dec | No physical hardware before 20 Dec; proof of concept = simulation on real roads with real filmed speeds | Hardware not needed for the submission; rubric asks for realistic conditions | Rishabh |
| 14 Dec | Roles: Shaurya builds, Aaryav creative and other work, Rishabh reviews and merges | Rishabh's call | Rishabh |
| 14 Dec | Stack and experiments as in PLAN.md sections 6 and 7 | Set by Claude, which Rishabh asked to own the plan | Rishabh |
| 14 Dec | Repo stays public; no licence file (all rights reserved) | Rishabh's answers | Rishabh |
| 14 Dec | Claude writes PRD, TRD, test plan, task list and the repo skeleton (interfaces, config, stubs, pytest); Shaurya writes all the code from Tue 15 | Rishabh: plan and set up everything before coding starts | Rishabh |
| 15 Dec | Lead the pitch, README and video with Flow 2 (village stretch); Flow 1 (curve) is secondary | Straight roads ~67% of accidents vs curves+potholes+grades 14.47% (2023, press); curve warnings already exist | Rishabh |
| 15 Dec | Film with two phones about 250 m apart (A at a sign, B after it); new real matching test (T19b, results/realmatch.csv) | Real data on drivers speeding up after a sign; tests velink.match on real traffic | Rishabh |
| 15 Dec | Plan frozen: no more doc changes unless a task can't be done as written | Rishabh: stop changing, let Shaurya start | Rishabh |
| 15 Dec | Roads (T03): village = NH-503 south-east of Una, HP (31.4631 N, 76.2945 E to 31.4602 N, 76.3062 E); curve = NH-5 at Kharaban, between Kufri and Theog, HP (31.0936 N, 77.2849 E) | Village: divided, buildings on both sides. Curve: about 100° turn, hillside on the inside. Found by a search of OpenStreetMap; replaced if Aaryav films another road | Claude (Shaurya's), for Shaurya to confirm |
| 15 Dec | Pitch and build: one system, two layers. Layer 1 (today): roadside units, as in PLAN/PRD/TRD, lead the README, deck and video. Layer 2 (as cars get V2V radios): the vehicle mesh and relay (PR #3, fixes in #6) carry warnings and reports between units. Headline: works on day one, gets better every year | V2V helps only when both cars have it: at 20% equipped, both have it in 4% of crashes (US DOT, 2020); draft rule fits radios only in new vehicles from Oct 2028; units can be tested on real roads now, the mesh only in simulation. Keeps Aaryav's relay as the growth layer | Rishabh |
| 18 Dec | Submission = radar sign that warns every driver, downstream speed recheck at the crossing, ESP32 ESP-NOW retrofit for offline hazard alerts; no fines, FASTag or toll reader; docs/FINAL_PLAN.md overrides earlier docs | Agreed with Angad sir on the 17 Dec call (Aaryav's Final idea review) | Rishabh |
| 18 Dec | No real road footage. Results come from the simulation and the bench test, and the README says so | Not enough time to film; no usable online footage (Indian datasets lack fixed cameras and speeds; BrnoCompSpeed needs author approval) | Rishabh |
