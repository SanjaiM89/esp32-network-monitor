# Telegram bot

## What it does

The bot answers **only when you send a command**. It never sends periodic
status messages. The single exception is data-limit alerts, which you explicitly
configure (and can disable).

| Command | Reply |
|---|---|
| `/start` | Welcome message + command list |
| `/status` | Full live report: network info, usage totals, live speed, connected devices, health |
| `/devices` | All discovered devices with IP/MAC/status |
| `/usage` | Data consumption per source |
| `/speed` | Current download/upload speed |
| `/history` | Last 7 days of stored usage (from SQLite) |
| `/help` | Command list |

`/status` reads the latest counters from the backend at request time – it is not
a cached template.

## Setup

1. Create a bot: open [@BotFather](https://t.me/BotFather), `/newbot`, choose a
   name, copy the token.
2. Put the token in `.env` (server side only):

   ```env
   TELEGRAM_BOT_TOKEN=123456:ABC...
   TELEGRAM_ALLOWED_USER_IDS=
   ```

   Never put the token in frontend JavaScript, logs or a public repository.
3. Restart the backend. The bot uses **long polling** (`getUpdates`), so no
   public webhook or port-forwarding is needed.
4. Message the bot once. If your ID is not authorized it replies with
   `Your Telegram user id is <id>` and nothing else. Add that id:

   ```env
   TELEGRAM_ALLOWED_USER_IDS=123456789
   ```

   Restart the backend. Multiple ids are comma separated.
5. Send `/status`.

## Behavior and error handling

- Commands from unauthorized users are rejected without exposing any network
  information.
- Telegram API errors and network outages are retried forever with a 5 s delay;
  the ESP32 keeps its own automatic reconnection.
- Messages use Telegram HTML formatting; if formatting is rejected the bot
  retries as plain text.
- Missing data is printed as `Unavailable` – never as an invented value.
- Alert notifications (50/75/90/100 % of a limit) are delivered only if
  `telegram_alerts` is enabled and a limit is configured.

## Security notes

- The token is a password: anyone with it controls the bot. Rotate it with
  @BotFather if it has ever been shared in plain text (chat, logs, commit).
- The bot token lives in `.env` (mode 600, git-ignored).
- Restrict access with `TELEGRAM_ALLOWED_USER_IDS`.
