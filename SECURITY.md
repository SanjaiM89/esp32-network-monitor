# Security policy

## Reporting a vulnerability

Please **do not** open a public issue for security problems. Use GitHub's
private vulnerability reporting (Security → Advisories → "Report a
vulnerability") in this repository. Include:

- affected component (firmware / backend / dashboard),
- reproduction steps or a proof of concept,
- impact assessment.

You should get an acknowledgement within a few days. Please give us reasonable
time to fix and release before public disclosure.

## Security model

- The backend is intended for a trusted LAN. It has no user authentication of
  its own; do not expose it directly to the internet.
- The ESP32 API protects state-changing endpoints with a shared token
  (`X-Auth-Token`). Read-only endpoints are open on the LAN.
- The Telegram bot only answers user IDs listed in
  `TELEGRAM_ALLOWED_USER_IDS`.
- Credentials belong in `.env` (mode 600, git-ignored) and ESP32 NVS – never in
  source, the dashboard bundle, or logs.
- Firmware OTA uploads are token protected but not encrypted (HTTP).

Reports about missing TLS for LAN-only services are welcome but will be triaged
as hardening, not as a critical vulnerability.
