# Architecture

## Thesis

The agent converses; deterministic code owns all state. Skills gather intent and present results, but only the CLI may mutate OfferPilot. This keeps retries, new model sessions, and Telegram conversations from becoming an implicit database.

```mermaid
flowchart TD
  User["User in Telegram or shell"] --> Agent["OpenClaw agent"]
  Agent --> Skill["OfferPilot skill instructions"]
  Skill --> CLI["Typed CLI command"]
  CLI --> Validation{"Deterministic validation"}
  Validation -->|valid| DB[("SQLite audit state")]
  Validation -->|invalid| Error["Exact error; fix and retry"]
  DB --> Analytics["Cadence / SRS / funnel"]
  Analytics --> Reports["Markdown + self-contained HTML"]
  Reports --> Agent
```

## State ownership

`offerpilot/tracker/db.py` creates companies, applications, stage events, interviews, contacts, tasks, drill cards, drill reviews, drill sessions, and briefs. Foreign keys are enabled per connection. State-changing helpers run inside commit-or-rollback sessions. Stage events are append-only; application rows store the current projection for fast reads.

The default database is `data/user/offerpilot.db`. `OFFERPILOT_HOME=data/demo` selects the disposable offline fixture database without changing code. No component infers durable state from a chat transcript.

## Stage machine

```mermaid
stateDiagram-v2
  [*] --> wishlist
  wishlist --> applied
  applied --> oa
  applied --> phone
  applied --> ghosted: 21 days silent
  ghosted --> applied: response
  ghosted --> oa: late OA
  ghosted --> phone: late screen
  oa --> phone
  phone --> onsite
  onsite --> offer
  wishlist --> rejected
  applied --> rejected
  oa --> rejected
  phone --> rejected
  onsite --> rejected
  wishlist --> withdrawn
  applied --> withdrawn
  oa --> withdrawn
  phone --> withdrawn
  onsite --> withdrawn
```

Every validated move writes `from_stage`, `to_stage`, timestamp, and reason. The funnel checks whether each application ever reached a stage, so later rejection or ghosting cannot erase conversion history. `cadence scan` marks only applied records whose last activity never advanced beyond application time. Recording a response restores `ghosted → applied` and appends the reversal event.

## Cadence rules

`offerpilot/cadence/rules.py` exposes a pure evaluator over application and interview rows. Rules produce due actions plus stable fingerprints:

- seven silent days after application: one polite follow-up;
- one day after a completed interview: thank-you;
- interview inside 48 hours: pre-interview brief;
- open offer: daily deadline countdown;
- active OA: daily deadline tracking.

`scan` performs the small stateful boundary: ghosting, stale drill-session closure, and `INSERT OR IGNORE` into tasks. Repeated scans cannot duplicate the queue.

## SM-2

For quality `q` from 0 through 5:

```text
EF' = max(1.3, EF + 0.1 - (5-q) × (0.08 + (5-q) × 0.02))
```

A grade below 3 resets repetitions to zero and interval to one day. Successful reviews use intervals 1 day, 6 days, then `round(previous interval × EF')`. The CLI persists the grade, evidence note, updated EF, repetition count, interval, and due date in one transaction. Skills forbid skipped recording and retrospective regrading.

## LLM gathers, code validates

Company research and mock-interview feedback are necessarily fuzzy agent work. OfferPilot converts them into typed handoffs:

```mermaid
sequenceDiagram
  participant A as Agent
  participant J as JSON file
  participant C as OfferPilot CLI
  participant D as SQLite
  A->>J: Gather facts or scoring evidence
  A->>C: brief validate --type ... --file ...
  alt invalid
    C-->>A: Exact JSON path and validation error
    A->>J: Correct the rejected field
  else valid
    A->>C: brief save --type ... --file ...
    C->>D: Store validated payload
  end
```

`schemas/company_brief.schema.json` requires company, role, dated sources with URLs, confidence-labeled sections, generation time, and fixture status. `schemas/mock_report.schema.json` requires timed parts, rubric-grounded evidence, 0–5 scores, strengths, and next actions. Funnel analytics reads mock scores only after this validation boundary.

## Reporting and honesty

Pulse, funnel, and dashboard renderers consume pure data structures. The weekly renderer always prints the full conversion table, application velocity, missed drill count, aging outliers, and rule-generated hard truths. Skill instructions explicitly prohibit hiding, softening, or inventing numbers. Benchmarks are code constants labeled as rough ranges and linked to their source publications.

