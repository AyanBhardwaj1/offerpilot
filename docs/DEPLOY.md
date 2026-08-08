# Deploy with OpenClaw and Telegram

Offline verification never needs OpenClaw or network access. Live delivery does.

## 1. Install and configure OpenClaw

Follow the current [OpenClaw installation guide](https://docs.openclaw.ai/install), then run onboarding and verify the Gateway:

```bash
openclaw --version
openclaw doctor
openclaw gateway status
```

Configure Telegram with the current [channel documentation](https://docs.openclaw.ai/channels/telegram). Keep the bot token in OpenClaw's secret/config flow, never in this repository. Send the bot a message and obtain the destination chat id through OpenClaw's documented channel diagnostics.

## 2. Install OfferPilot

From this repository:

```bash
bash scripts/install.sh /absolute/path/to/your/openclaw/workspace
export OFFERPILOT_CHAT_ID=123456789
bash scripts/register_cron.sh
```

The install creates `.venv`, installs the five declared Python packages, initializes private state under `data/user/`, and installs or links the six skills into the selected workspace. If this repository is itself the OpenClaw workspace, omit the argument; `skills/` is already in the correct location.

## 3. Verify delivery

```bash
openclaw skills check
openclaw cron list
openclaw cron run <pulse-job-id> --wait
openclaw cron runs --id <pulse-job-id>
```

In Telegram, send `/pulse`. Confirm that the response matches `python -m offerpilot render pulse`. Use `openclaw doctor --fix` after an OpenClaw upgrade if the Gateway reports legacy cron state.

## Optional ClawHub publishing

Audit every skill for local paths and private information, authenticate the ClawHub CLI, then publish each directory with `clawhub skill publish skills/<name>`. Verify the published trust envelope with `openclaw skills verify @owner/<name> --card` before recommending it to others. Do not publish `data/user/` or `.env`.
