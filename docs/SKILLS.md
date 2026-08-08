# Skill contracts and demo transcripts

Every skill resolves the repository through `{baseDir}/../..`, invokes `python -m offerpilot`, and treats JSON output as the only source of operational facts.

## `/pipeline`

Trigger: add, update, move, annotate, or inspect an application. Calls `app add|update|move|note|list|show` and `event add`. Illegal skips are rejected and every move is audited.

Demo excerpt:

```text
User: Show the two offers.
Agent → CLI: app list --stage offer --json
Agent: Google — Software Engineer, University Graduate; Jane Street — Quantitative Trader Intern.
```

Those companies and stages come from the committed 25-application demo database.

## `/drill`

Trigger: today's practice session. Calls `drill next`, asks one card at a time, grades against the returned rubric, and immediately calls `drill record`.

Demo excerpt from `scripts/simulate_drill.py`:

```text
Agent → CLI: drill next --limit 5 --json
CLI: session_id=drill-2026-08-03, count=5
Agent → CLI: drill record <card> 4 ...
CLI: recorded grades [4, 3, 5, 2, 4] for 5 cards
```

The quality-2 lapse resets that card's interval; the skill is not allowed to revise it later.

## `/mock`

Trigger: a 30–45 minute full mock. FAANG mode selects two technical cards plus one behavioral card; quant mode selects probability, market making, and a brainteaser or mental-math card. Every part is recorded and the final payload must pass the mock-report schema.

Demo excerpt from the stored reports:

```text
2026-07-12  faang-swe  3.3/5
2026-07-26  quant      4.0/5
```

The funnel presents that sequence as a trend rather than asking the model to remember prior performance.

## `/brief`

Trigger: pre-interview company research. Uses OpenClaw web tools, labels source confidence, then calls `brief validate` and `brief save`. Any invalid field must be corrected and retried.

Demo excerpt:

```text
Agent → CLI: brief validate --type company_brief --file data/demo/briefs/google_swe.json --json
CLI: valid=true, saved=false
Agent → CLI: brief save --type company_brief --file ... --json
CLI: valid=true, saved=true
```

The Google and Jane Street examples are explicitly dated `demo_fixture: true` and cite public first-party pages.

## `/pulse`

Trigger: daily digest or the 08:00 automation. Calls `cadence scan` then `render pulse`.

Real demo excerpt:

```text
7 actions due
Figma interview within 48 hours — run /brief
Google offer due in 4 days
Jane Street offer due in 2 days
25 drill cards due; 14 active applications
```

The renderer includes reasons and never adds model-authored urgency.

## `/funnel`

Trigger: weekly accountability or the Sunday 17:00 automation. Calls `funnel report`, `render funnel`, and `render dashboard`.

Real demo excerpt:

```text
Applications this week: 0/10; previous week: 3
Onsite → offer: 2/7 (29%); rough benchmark 20–35%
Drill adherence: 36/42 (86%); 6 scheduled days missed
Hard truth: velocity missed goal for two consecutive weeks
```

The skill must repeat bad numbers as returned. It may recommend actions afterward, but cannot soften the factual report.
