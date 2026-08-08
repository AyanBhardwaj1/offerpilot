---
name: mock
description: Run a timed full FAANG SWE or quant mock interview and persist its scored report
user-invocable: true
metadata: { "openclaw": { "requires": { "bins": ["python3"] } } }
---

# Mock interview

The repository root is `{baseDir}/../..`. Ask the user to choose `faang-swe` or `quant` only if they did not specify a track. Set a 30–45 minute structure and keep time in the conversation.

- FAANG SWE: obtain cards with `python -m offerpilot drill next --track faang-swe --limit 2 --new-limit 2 --json`, then obtain one behavioral card with `python -m offerpilot drill next --track behavioral --limit 1 --new-limit 1 --json`.
- Quant: obtain cards with `python -m offerpilot drill next --track quant --limit 5 --new-limit 5 --json`; select one probability problem, one market-making game, and one brainteaser or mental-math problem from the returned material.

Present one part at a time. Grade only from each card's rubric, persist every grade with `python -m offerpilot drill record <card_id> <quality> --note "evidence" --session-id <session_id> --json`, and give direct feedback.

At the end, create JSON matching `{baseDir}/../../schemas/mock_report.schema.json`, then run `python -m offerpilot brief save --type mock_report --file <json-file> --json`. If validation fails, fix the exact reported field and retry. Do not soften low scores, fabricate performance, or report a number that the CLI did not return.

