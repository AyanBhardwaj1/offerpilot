# OpenClaw compatibility notes

Checked against the official documentation on 2026-08-03.

## Confirmed contracts

- Workspace `skills/` has highest precedence, followed by `.agents/skills`, `~/.agents/skills`, `~/.openclaw/skills`, bundled skills, and extra directories.
- A skill is a directory containing `SKILL.md` with YAML frontmatter. `metadata.openclaw.requires.bins` remains the current binary gate.
- Local installation remains `openclaw skills install ./path/to/skill --as <name>`; `--global` targets shared managed skills.
- Cron jobs persist in the Gateway's shared SQLite state, and isolated runs support announce fallback delivery to Telegram.

## Current CLI difference from the original build brief

Current cron examples put the schedule and agent prompt first as positional arguments:

```bash
openclaw cron create "0 8 * * *" "Run the pulse skill." --tz America/Chicago --session isolated
```

The earlier `--cron ... --message ...` form in the build brief is not used by `scripts/register_cron.sh`. The script also passes `--exact`, because current OpenClaw may stagger top-of-hour schedules by up to five minutes unless exact execution is requested. Deterministic jobs use `--command` and `--no-deliver`.

Official references: [Skills](https://docs.openclaw.ai/skills), [Skills CLI](https://docs.openclaw.ai/cli/skills), [Cron CLI](https://docs.openclaw.ai/cli/cron), and [Scheduled tasks](https://docs.openclaw.ai/automation/cron-jobs).

