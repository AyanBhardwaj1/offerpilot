# Privacy

OfferPilot is local-first by construction. Application history, contacts, interview events, tasks, drill reviews, and saved briefs live in `data/user/offerpilot.db`. The entire `data/user/` tree is ignored by Git. Real environment files are ignored, and the repository contains no API keys.

The committed `data/demo/` JSON fixtures are synthetic operational records or clearly marked research examples. The disposable demo database is regenerated locally and ignored. `make demo` performs no network requests and does not require OpenClaw.

OfferPilot has no telemetry, analytics SDK, cloud synchronization, tracking pixel, remote database, or background network client. Live company research and Telegram delivery happen only when the user configures OpenClaw tools and channels; OpenClaw's own provider and channel privacy properties then apply. The deterministic core never sends records anywhere.

Back up `data/user/` only to storage you control. Deleting the SQLite file removes local state, but external channel transcripts and user-created backups are outside OfferPilot's control.
