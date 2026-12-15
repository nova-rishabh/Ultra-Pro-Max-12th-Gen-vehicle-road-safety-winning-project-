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
| 15 Dec | A violation needs 2 km/h more than limit + 10% at all three units, to allow for radar error; reports with different tags never match by time; a tag match ends after 90 s for 250 m; a violation's times must be in order; `Link` takes the coding rate and preamble from the config | Review of PR #5: half of the false fines were drivers just under the threshold. In simulation with placeholder traffic the margin cut false fines from 22 to 5 in 10 hours, and repeat speeders caught fell from 60% to 52% | Shaurya asked for everything wrong in the PRs to be fixed; values chosen by Claude, for Rishabh to confirm |
| 15 Dec | Proposed opt-in V2V simulation on the core branch. Keep the roadside baseline. | "transfers this data to 4 other vehicles" and "the toll reader to read it as only 1 violation" with "4 min ( a cooldown time)" | User request in chat, pending team review |
| 15 Dec | Pitch and build: one system, two layers. Layer 1 (today): roadside units, as in PLAN/PRD/TRD, lead the README, deck and video. Layer 2 (as cars get V2V radios): the vehicle mesh and relay (PR #3, fixes in #6) carry warnings and reports between units. Headline: works on day one, gets better every year | V2V helps only when both cars have it: at 20% equipped, both have it in 4% of crashes (US DOT, 2020); draft rule fits radios only in new vehicles from Oct 2028; units can be tested on real roads now, the mesh only in simulation. Keeps Aaryav's relay as the growth layer | Rishabh |
| 15 Dec | The idea presentation (docs/VE_Link_Official_Idea_Presentation.pdf) is the final spec. The relay follows it: speed checked every 10 s against the limit itself, forwarding to further hops (at most 4 carriers in all), 0.8 s contact, 3-minute copy expiry, offline reader. Inside a roadside unit's zone the unit warns, records the case and sends a private receipt; no relay copy. sim/deck.py replays pages 5 to 8 and tests/test_deck.py holds the code to their times. Supersedes the one-hop rule and the 10% tolerance for the onboard device | "Adjust the code according to the spec. The PDF provided" | Shaurya, in chat |
| 15 Dec | Keep the FASTag village chain as the baseline for vehicles without a radio; the README leads with the presentation's vehicle mesh | The presentation does not mention FASTag, but says vehicles without a radio need roadside sensing | Shaurya, in chat |
