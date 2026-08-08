#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
CHAT_ID="${1:-${OFFERPILOT_CHAT_ID:-<CHAT_ID>}}"
TIME_ZONE="${OFFERPILOT_TZ:-America/Chicago}"
PYTHON_BIN="$REPO_ROOT/.venv/bin/python"

if [[ ! -x "$PYTHON_BIN" ]]; then
  PYTHON_BIN="$(command -v python3)"
fi

run_command() {
  printf '→ '
  printf '%q ' "$@"
  printf '\n'
  if [[ "$CHAT_ID" == "<CHAT_ID>" ]]; then
    return 0
  fi
  "$@"
}

run_command openclaw cron create "0 8 * * *" \
  "Run the pulse skill and deliver today's job-hunt actions." \
  --tz "$TIME_ZONE" --exact --name "OfferPilot daily pulse" --session isolated \
  --announce --channel telegram --to "$CHAT_ID"

run_command openclaw cron create "0 18 * * *" \
  "Run the drill skill. Start today's session, present the first question, and wait. If the user does not answer, the next cadence scan will log the open session as missed." \
  --tz "$TIME_ZONE" --exact --name "OfferPilot drill kickoff" --session isolated \
  --announce --channel telegram --to "$CHAT_ID"

run_command openclaw cron create "0 17 * * 0" \
  "Run the funnel skill and deliver the weekly accountability report after rendering the dashboard." \
  --tz "$TIME_ZONE" --exact --name "OfferPilot weekly funnel" --session isolated \
  --announce --channel telegram --to "$CHAT_ID"

run_command openclaw cron create "30 7 * * *" \
  --tz "$TIME_ZONE" --exact --name "OfferPilot cadence queue" \
  --command "cd '$REPO_ROOT' && OFFERPILOT_HOME='$REPO_ROOT/data/user' '$PYTHON_BIN' -m offerpilot cadence scan --json" \
  --no-deliver

if [[ "$CHAT_ID" == "<CHAT_ID>" ]]; then
  echo "Commands were printed only. Set OFFERPILOT_CHAT_ID or pass the chat id as the first argument to register them."
else
  echo "Registered OfferPilot jobs. Verify with: openclaw cron list"
fi

