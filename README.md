# ESP32 Network Monitor

[![CI](https://github.com/SanjaiM89/esp32-network-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/SanjaiM89/esp32-network-monitor/actions/workflows/ci.yml)

Wi-Fi network data-usage monitoring with an ESP32 sensor node, a FastAPI backend,
a dark responsive React dashboard and a Telegram bot.

The project is built around one rule: **only real measurements are shown**.
Anything the hardware or router cannot measure is displayed as `Unavailable`
with the reason, never as an estimate dressed up as measured traffic.

```
┌─────────────┐   HTTP (cumulative counters, ARP devices)   ┌──────────────────┐
│   ESP32     │ ───────────────────────────────────────────▶ │ FastAPI backend  │
│  firmware   │                                              │  SQLite history  │
└─────────────┘                                              │  WebSocket fanout│
┌─────────────┐   UPnP IGD WAN counters                      │  Telegram bot    │
│   Router    │ ───────────────────────────────────────────▶ │                  │
└─────────────┘                                              └────────┬─────────┘
┌─────────────┐   /proc/net/dev (this computer only)                  │
│ Backend host│ ────────────────────────────────────────────────────┘ │
└─────────────┘                                                       ▼
                                                             ┌──────────────────┐
                                                             │ React dashboard  │
                                                             └──────────────────┘
```

## What is actually measured

| Source | Method | Coverage | Accuracy |
|---|---|---|---|
| Router | UPnP IGD `GetTotalBytesSent/Received` | Whole network **if the router exposes working WAN counters** | Exact router WAN counters |
| ESP32 | lwIP netif input/output hooks | Traffic of the ESP32 itself | Exact IP-layer bytes |
| Backend host | `/proc/net/dev` | Traffic of the computer running the backend | Exact kernel counters |
| Devices | ARP scan from the ESP32 | Who is on the LAN (IP + MAC) | Presence only |

An ESP32 connected as a normal Wi-Fi client **cannot** see other devices'
internet traffic. 802.11 promiscuous mode does not change that: other stations'
frames are encrypted and the ESP32 only sees its own channel. This project never
pretends otherwise. See [docs/architecture.md](docs/architecture.md) for the full
analysis and the options for true network-wide metering.

## Project layout

```
esp32-network-monitor/
├── firmware/           ESP32 firmware (Arduino framework, PlatformIO)
│   ├── src/            main, wifi, ARP scanner, counters, API, backend client
│   ├── include/        public headers (secrets.h is generated, git-ignored)
│   └── platformio.ini
├── backend/            FastAPI + SQLite + Telegram bot
│   ├── app/            API, accounting, ingest, sources, bot
│   └── tests/          pytest suite for accounting/ingest/formatting
├── dashboard/          React + Vite dark dashboard
├── docs/               architecture, installation, API, router setup, Telegram
├── scripts/            secret generation, helper scripts
└── .env.example        all configuration keys (copy to .env)
```

## Quick start

```bash
# 1. configuration
cp .env.example .env            # fill in Wi-Fi, tokens, router URL
chmod 600 .env

# 2. backend
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8099  # from backend/

# 3. dashboard (dev: http://localhost:5173, production: served by the backend)
cd dashboard && npm install && npm run build

# 4. firmware
bash scripts/gen_secrets.sh
.venv/bin/pio run -d firmware -t upload
```

Full instructions: [docs/installation.md](docs/installation.md).

## Documentation

- [Architecture & measurement limits](docs/architecture.md)
- [Installation, flashing and operation](docs/installation.md)
- [API reference](docs/api.md)
- [Router configuration](docs/router-setup.md)
- [Telegram bot](docs/telegram.md)

## Status

- [x] Firmware: Wi-Fi, ARP device discovery, exact IP-layer counters, HTTP API,
      backend upload, NVS config, captive-portal provisioning, watchdog, OTA endpoint
- [x] Firmware flashed on the physical board and verified over serial
- [x] OTA firmware update tested over Wi-Fi
- [x] Backend: counter accounting with reset handling, 5-minute buckets, device
      registry, limits/alerts, WebSocket, Telegram bot
- [x] Dashboard: Overview, Devices, Analytics, Network, Settings
- [x] UPnP router source verified against a TP-Link Archer C20
- [x] Reboot/restart persistence and counter-reset handling verified
- [ ] Network-wide traffic accounting: **blocked by the ONT** – it does not expose
      machine-readable WAN counters. See [docs/router-setup.md](docs/router-setup.md).
- [ ] Telegram live command test: needs your Telegram user ID in
      `TELEGRAM_ALLOWED_USER_IDS` (message the bot and it replies with your ID).

## Security

- Credentials live in `.env` (mode 600, git-ignored) and ESP32 NVS, never in source.
- The ESP32 API uses a shared token for state-changing requests.
- The Telegram bot answers only authorized user IDs and only to commands.
- Never commit a bot token or Wi-Fi password; rotate any token shared in plain text.

## Contributing

Contributions are welcome – see [CONTRIBUTING.md](CONTRIBUTING.md). Two rules matter:

1. **Honest measurements only.** No fabricated, estimated or mislabelled traffic data.
2. **AI assistance must be disclosed.** If you use an AI agent, name the agent and
   the LLM/model in the PR description. Undisclosed AI-assisted PRs may be closed.

The CI pipeline builds the firmware, builds the dashboard, runs the backend test
suite (including the protocol-level ESP32 emulator) and scans for secrets.

## License

[MIT](LICENSE) © 2026 SanjaiM89
