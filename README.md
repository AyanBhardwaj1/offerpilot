# OfferPilot

> **The agent converses; deterministic code owns all state.**

OfferPilot turns an OpenClaw workspace into a local job-hunt operations console for FAANG SWE and quantitative-finance recruiting. OpenClaw handles conversation, research, and Telegram delivery. Tested Python owns the application state machine, follow-up cadence, SM-2 scheduling, schema validation, funnel math, and reports. The LLM never “remembers” the pipeline; it queries SQLite through one CLI.

[Open the self-contained dashboard](out/dashboard_demo.html) · [Read the demo funnel](out/funnel_demo.md) · [Read the demo pulse](out/pulse_demo.md)

For a README image in a fork, open `out/dashboard_demo.html` at a 1440-pixel-wide viewport and capture the full page; the layout is self-contained and has no remote assets.

## Three-command offline demo

Python 3.11 or newer is required. The demo makes no network calls and does not need OpenClaw.

```bash
python3.11 -m venv .venv
.venv/bin/pip install pyyaml jsonschema jinja2 pytest hypothesis
make demo
```

Open `out/dashboard_demo.html`. The command rebuilds a fixed three-month, 25-application demo hunt; runs cadence, pulse, funnel, and dashboard pipelines; simulates and persists a five-card drill; and validates two sourced research fixtures. Run it repeatedly: the disposable demo database is rebuilt, so records never duplicate.

For a fresh private database, run `.venv/bin/python -m offerpilot init`. `OFFERPILOT_WEEKLY_GOAL` and `OFFERPILOT_GHOST_DAYS` configure the default velocity goal and silence threshold. For OpenClaw and Telegram, follow [deployment](docs/DEPLOY.md).

## System shape

```mermaid
flowchart LR
  Cron["OpenClaw cron"] --> Gateway["OpenClaw Gateway"]
  Telegram["Telegram"] <--> Gateway
  Gateway --> Skills["Thin skills"]
  Skills --> CLI["python -m offerpilot"]
  CLI --> SQLite[("Local SQLite")]
  CLI --> Schemas["JSON Schemas"]
  SQLite --> Renderers["Pure renderers"]
  Renderers --> Gateway
```

All mutations flow through `python -m offerpilot`. Stage changes append audit events. Agent-authored briefs and mock reports must pass JSON Schema before storage. Renderers consume database rows; they do not ask a model to reconstruct metrics.

## Skills

| Command | Purpose | Deterministic boundary |
|---|---|---|
| `/pipeline` | Add, update, move, annotate, and inspect applications | Validated stage machine and append-only events |
| `/drill` | Present one due card at a time and grade against its rubric | Exact SM-2 update persisted after every answer |
| `/mock` | Run a timed FAANG SWE or quant interview | Every grade recorded; final report schema-validated |
| `/brief` | Research a company and role with sources and confidence | Invalid company-brief JSON is rejected |
| `/pulse` | Deliver today's due actions and interviews | Pure cadence rules plus persisted task queue |
| `/funnel` | Report conversion, velocity, aging, practice, and mock trends | Event-derived math and unsoftened hard-truth rules |

See [the skill contract and real demo transcripts](docs/SKILLS.md).

## CLI map

The entrypoint is `python -m offerpilot`; add `--json` to a leaf command for agent-safe output.

```text
app add|update|move|note|list|show
event add|due
bank validate
drill next|record|stats|miss
cadence scan
funnel report
brief validate|save
render dashboard|pulse|funnel
```

Examples:

```bash
python -m offerpilot app add --company "Acme" --role "Software Engineer" --stage applied --channel referral --json
python -m offerpilot app move 1 oa --reason "assessment received" --json
python -m offerpilot drill next --limit 5 --json
python -m offerpilot cadence scan --json
python -m offerpilot funnel report
```

## Question bank and practice

The committed bank contains 156 validated cards: 72 FAANG SWE, 52 quant, and 32 behavioral. SWE coverage includes the requested data structures, algorithms, dynamic programming variants, and ten system-design prompts. Quant coverage spans probability, combinatorics, dice/coin/card problems, expected-value pricing, stopping intuition, market making, Fermi estimation, mental math, statistics, and light stochastic calculus. Behavioral cards use evidence-based STAR rubrics and explicitly forbid invented stories.

SM-2 uses the canonical easiness update with a 1.3 floor, 1-day and 6-day first intervals, multiplicative later intervals, and lapse resets. Property tests cover the floor, successful interval monotonicity, and every lapse grade. Twelve numeric bank answers are recomputed independently in tests.

## Automation

`scripts/register_cron.sh` registers four Gateway jobs in `America/Chicago`: deterministic cadence at 07:30, pulse at 08:00, drill kickoff at 18:00, and the Sunday funnel at 17:00. Top-of-hour jobs use current OpenClaw's `--exact` flag. See [automation definitions](automations/AUTOMATIONS.md) and [version notes](docs/OPENCLAW_NOTES.md).

## Privacy

Real data lives only in `data/user/`, which is ignored in full. Demo JSON is separate under `data/demo/`; its generated SQLite file is ignored. There is no telemetry, cloud sync, analytics call, or network client in the deterministic core. Real `.env` files and credentials are ignored. Read the complete [privacy contract](PRIVACY.md).

## Verification

```bash
make test
python scripts/validate_skills.py
make demo
bash -n scripts/install.sh scripts/register_cron.sh
```

The test suite covers the full legal/illegal stage matrix, ghosting and reversal, cadence timelines, SM-2 known answers and properties, bank content and numeric answers, hand-computed funnel math, HTML parsing, CLI round trips, and idempotent demo seeding.

## Limitations

- Agent grading is rubric-constrained but still a model judgment; persisted grades are never silently revised.
- Live company research depends on the web tools configured in the user's OpenClaw workspace. Demo briefs are dated examples, not current interview intelligence.
- Benchmarks are deliberately rough directional ranges, not promises; market, role, seniority, and sourcing mix change conversion rates.
- SQLite targets one person's local workflow, not concurrent recruiting teams or distributed writes.
- OfferPilot does not scrape applicant-tracking systems, send email, or submit applications. Those external actions remain explicit user decisions.

Design details live in [architecture](docs/ARCHITECTURE.md).
