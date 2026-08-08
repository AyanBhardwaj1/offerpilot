# OfferPilot automations

All recurring jobs live in the OpenClaw Gateway scheduler and use `America/Chicago` unless `OFFERPILOT_TZ` overrides it. Run `bash scripts/register_cron.sh <CHAT_ID>` from the repository root; the script prints every exact command before executing it.

| Local time | Schedule | Execution | Delivery | State effect |
|---|---|---|---|---|
| 07:30 daily | `30 7 * * *` | Deterministic command | Internal | Runs `cadence scan`, auto-flags 21-day silence, closes stale drill sessions as missed, and idempotently queues due tasks. |
| 08:00 daily | `0 8 * * *` | Isolated agent turn | Telegram | Runs `/pulse` and reports only persisted actions and counts. |
| 18:00 daily | `0 18 * * *` | Isolated agent turn | Telegram | Starts `/drill`, which creates today's session and asks one question. An unanswered open session becomes missed at the next cadence scan. |
| Sunday 17:00 | `0 17 * * 0` | Isolated agent turn | Telegram | Runs `/funnel`, renders both weekly Markdown and the HTML dashboard, and delivers the unsoftened report. |

OpenClaw stores schedules and run history in its own SQLite state. OfferPilot owns job-hunt state separately in `data/user/offerpilot.db`. Inspect with `openclaw cron list`, force a run with `openclaw cron run <job-id> --wait`, inspect history with `openclaw cron runs --id <job-id>`, and remove with `openclaw cron remove <job-id>`.

