# Privacy contract

OfferPilot treats job-search records as sensitive personal data.

- All real applications, contacts, interviews, tasks, review history, and saved research live under `data/user/`.
- `data/user/` is ignored as a directory, so new database sidecars, exports, and backups beneath it remain untracked.
- Committed fixtures live separately in `data/demo/` and are explicitly synthetic or marked `demo_fixture: true`. The generated demo SQLite file is ignored.
- `.env`, `.env.*`, credentials, and API keys are ignored; `.env.example` contains names only.
- The Python core has no telemetry, tracking, cloud synchronization, analytics call, or background network client.
- `make demo` is entirely offline. Live web research and Telegram delivery occur only through OpenClaw tools and channels the user separately configures.

Users control retention. Back up `data/user/` only to trusted storage. Removing the local SQLite file removes OfferPilot's state but cannot remove copies in user-created backups or external chat transcripts.

