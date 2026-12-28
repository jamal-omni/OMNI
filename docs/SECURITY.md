# OMNI Security Model

## Risk classes
- **Safe** — read-only or easily reversible (open app, time, notes). Auto-run.
- **Approval required** — delete, send/send_email, spend, trade, purchase, transfer, shutdown/restart. OMNI asks first; no answer = deny.
- **Blocked** — anti-cheat evasion, credential theft, security bypass. Refused outright, approval cannot override.

## Secrets
API keys are read only from environment variables (`GEMINI_API_KEY`, `XAI_API_KEY`, `OPENAI_API_KEY`). Never hardcode keys, never commit `.env`/`config.toml` (both gitignored).

## Finance & games
- Market features are analysis/alerts only — no guaranteed predictions, no auto-trading.
- Game assistance respects game terms: planning/routines/reward optimization with user approval; no anti-cheat evasion; no in-game spending without approval of the exact step.

## Audit
All inputs/outputs are appended to `~/.omni/activity.log`.
