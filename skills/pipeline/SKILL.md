---
name: pipeline
description: Manage job applications and audited pipeline stages through OfferPilot
user-invocable: true
metadata: { "openclaw": { "requires": { "bins": ["python3"] } } }
---

# Pipeline

The repository root is `{baseDir}/../..`. Interpret the user's natural-language request, confirm ambiguous company or application identifiers with `python -m offerpilot app list --json`, and perform state changes only through the CLI. The model must never claim that a record changed until the CLI returns the changed record.

Use these operations from the repository root:

- `python -m offerpilot app add --company "..." --role "..." --stage applied --channel referral --json`
- `python -m offerpilot app update <id> --offer-deadline <ISO-8601> --json`
- `python -m offerpilot app move <id> oa --reason "OA received" --json`
- `python -m offerpilot app note <id> "..." --json`
- `python -m offerpilot app list --json` and `python -m offerpilot app show <id> --json`
- `python -m offerpilot event add <id> response --json` for a reply; this reverses an automatic ghosted state when appropriate.

Never bypass an illegal transition, edit SQLite directly, delete audit events, or invent a field. Report only values returned by the CLI.

