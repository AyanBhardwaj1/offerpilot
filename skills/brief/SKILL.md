---
name: brief
description: Research and save a typed, sourced pre-interview company brief
user-invocable: true
metadata: { "openclaw": { "requires": { "bins": ["python3"] } } }
---

# Company brief

The repository root is `{baseDir}/../..`. Research the named company and role with OpenClaw's available web tools. Cover recent company news, relevant technology or trading-desk focus, publicly described interview process, recurring candidate-reported themes, and a clearly caveated compensation range when a credible public source exists.

Prefer first-party sources for company facts and label candidate reports as anecdotal. Record the source title, URL, and access date. Never turn an inference into a fact; use `low`, `medium`, or `high` confidence on every section.

Write JSON matching `{baseDir}/../../schemas/company_brief.schema.json`. Set `demo_fixture` to false for live research. Validate with `python -m offerpilot brief validate --type company_brief --file <json-file> --json`, then persist with `python -m offerpilot brief save --type company_brief --file <json-file> --json`. If the CLI rejects it, fix the exact validation error and retry. State only sourced findings and values present in the saved payload.

