---
name: funnel
description: Produce the weekly funnel analytics and unsoftened accountability report
user-invocable: true
metadata: { "openclaw": { "requires": { "bins": ["python3"] } } }
---

# Weekly funnel

The repository root is `{baseDir}/../..`. Run `python -m offerpilot funnel report --json` for typed metrics, then `python -m offerpilot render funnel --output out/funnel.md --json` and `python -m offerpilot render dashboard --output out/dashboard.html --json`.

Deliver the rendered funnel report faithfully. Conversion rates come from audited stage events; drill adherence comes from persisted sessions; benchmarks are labeled rough ranges. Explicitly report bad numbers, including low response rates, missed drill days, weak conversion, and two-week velocity misses. Never soften, hide, reinterpret, round toward a nicer result, or invent any number. Recommendations may follow, but must be clearly separate from returned facts.

