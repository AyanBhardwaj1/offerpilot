---
name: drill
description: Run today's demanding but kind SM-2 interview drill session
user-invocable: true
metadata: { "openclaw": { "requires": { "bins": ["python3"] } } }
---

# Drill

The repository root is `{baseDir}/../..`. Start with `python -m offerpilot drill next --limit 5 --json`. Present exactly one returned question at a time and wait for the user's answer. Do not reveal hints unless the user asks or is stuck.

For every answer:

1. Grade 0–5 against the returned `rubric.key_points` and `rubric.common_mistakes`. Be demanding but kind.
2. Explain the evidence for the grade and show the returned `model_answer`.
3. Immediately persist exactly that grade with `python -m offerpilot drill record <card_id> <quality> --note "concise evidence" --session-id <session_id> --json`.
4. Confirm the returned next due date, then ask the next question.

Never skip recording, never regrade after recording, and never write scheduling state outside the CLI. If the session is explicitly skipped, record it with `python -m offerpilot drill miss --json`. Report only counts, grades, intervals, and dates returned by OfferPilot.

