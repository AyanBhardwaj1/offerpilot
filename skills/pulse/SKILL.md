---
name: pulse
description: Deliver today's deterministic job-hunt actions and pipeline health digest
user-invocable: true
metadata: { "openclaw": { "requires": { "bins": ["python3"] } } }
---

# Daily pulse

The repository root is `{baseDir}/../..`. Run `python -m offerpilot cadence scan --json`, then `python -m offerpilot render pulse --output out/pulse.md --json`. Read the rendered file and deliver it without adding invented tasks, dates, counts, or pipeline interpretations.

Keep the digest concise. Preserve every due-action reason, include upcoming interviews and drill cards due, and state the pipeline-health line plainly. If there are no actions, say so exactly; do not manufacture urgency. All numbers must come from CLI or rendered output.

