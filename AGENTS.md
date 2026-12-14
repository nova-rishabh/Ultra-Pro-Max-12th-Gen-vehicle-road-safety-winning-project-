# Rules for AI agents working in this repo (Claude, Codex, ChatGPT, Cursor)

Read this before doing anything. These rules exist because AI tools drifted away from the plan last time.

## Before you start
1. Read [docs/PLAN.md](docs/PLAN.md), [docs/DECISIONS.md](docs/DECISIONS.md) and the last 10 lines of [docs/LOG.md](docs/LOG.md). For code, also [docs/TRD.md](docs/TRD.md) (interfaces are fixed there), [docs/TEST_PLAN.md](docs/TEST_PLAN.md) and your task in [docs/TASKS.md](docs/TASKS.md).
2. Do only the task you were given, and only if it is in PLAN.md. If it isn't, stop and say so. A new feature needs a line in DECISIONS.md, written by a human, first.

## While you work
- `velink/` is pure Python with no SUMO, pandas, Streamlit or OpenCV import (a test enforces this). The simulation calls it; it never calls the simulation.
- Keep the function signatures in TRD.md. Changing one needs a line in DECISIONS.md and an update to TRD.md in the same pull request.
- Every parameter is read from `config/default.toml` with `velink.config.load_config()`.
- Every model parameter comes from [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md). Don't add a magic number in the code; add a row there and a key in `config/default.toml`.
- Never invent a number, result, source or citation. A number in the README, deck or video comes from `results/` or [docs/SOURCES.md](docs/SOURCES.md). If it doesn't exist yet, write [TBD].
- The share of drivers who slow down after a warning is an **input** we sweep, never a result we claim.
- Count and report failures: false fines, missed vehicles, wrong matches, rain, dusk. The rules require it.
- Write tests in `tests/` for every rule in `velink/rules.py` and `velink/match.py`.
- Credit every library, dataset and source in [docs/SOURCES.md](docs/SOURCES.md).
- Never commit raw road video, number plates or faces.

## When you finish
- Small commits with real messages, on a branch, then a pull request. Don't merge your own work.
- Append one line to [docs/LOG.md](docs/LOG.md): date, time, who, what, where.
