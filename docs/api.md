# API reference

Backend base URL: `http://<host>:8099`. ESP32 base URL: `http://<esp32-ip>`.

## Backend HTTP API

### `POST /api/esp32/sample`

Ingest a telemetry sample from the ESP32. Requires header
`X-Auth-Token: <ESP32_API_TOKEN>`.

```json
{
  "device_id": "esp32-441d64f2a451",
  "name": "esp32-netmon",
  "fw": "1.0.0",
  "model": "ESP32-D0WD-V3",
  "uptime_s": 1234,
  "boot_reset_reason": "poweron",
  "wifi": {"connected": true, "ssid": "MyNet", "bssid": "aa:bb:cc:dd:ee:ff",
           "ip": "192.168.1.50", "gateway": "192.168.1.1",
           "dns1": "192.168.1.1", "dns2": "0.0.0.0", "rssi": -55},
  "counters": {"available": true, "rx_bytes": 4567890, "tx_bytes": 123456,
               "rx_packets": 4321, "tx_packets": 987},
  "devices": [{"mac": "aa:bb:cc:dd:ee:01", "ip": "192.168.1.10", "last_seen_s": 3}],
  "health": {"free_heap": 123456, "min_free_heap": 100000, "reset_reason": "poweron",
             "wifi_reconnects": 0, "backend_posts_ok": 10, "backend_posts_fail": 0,
             "last_error": ""}
}
```

Response: `{"ok": true, "server_time": 179..., "force_reset": false}`

`counters` are cumulative since the ESP32 booted. The backend computes deltas
and handles counter resets.

### `GET /api/overview`

Current state: network-wide totals (or `available: false` + reason), all
counter sources with live speeds, device counts, Wi-Fi info, ESP32 status,
router identity, limit state and recent alerts.

### `GET /api/devices`

All known devices: `mac`, `ip`, `name`, `is_randomized`, `first_seen`,
`last_seen`, `online`, `usage_available`, `rx_bytes`, `tx_bytes`.

### `PUT /api/devices/{mac}`

Body `{"name": "Laptop"}` – set a friendly device name.

### `GET /api/analytics?range=day|week|month`

Single-source series (router, else ESP32, else host – never summed):
`points: [{t, rx, tx}]`, `total`, `source`, `scope_note`.

### `GET /api/network`

Wi-Fi link, ESP32 details and health, router identity, source availability.

### `GET /api/settings` / `PUT /api/settings`

Stored limit/notification settings. `PUT` accepts:
`limit_daily_gb`, `limit_monthly_gb`, `telegram_alerts`, `retention_days`.

### `GET /api/alerts`

Recorded threshold alerts (50/75/90/100 %), newest first.

### `GET /api/health`

Backend uptime and ESP32 last-seen age.

### `WS /ws`

Dashboard live feed. Server pushes JSON events:

```json
{"type": "sample", "ts": 179..., "esp32": {...}, "live": [ ...sources... ],
 "devices_online": 3}
```

Clients send a text ping periodically to keep the connection open.

## ESP32 local API

All endpoints are on port 80. State-changing endpoints require
`X-Auth-Token` (or `?token=`) matching the configured API token.

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/api/v1/status` | no | Wi-Fi, counters, health, devices, config summary |
| GET | `/api/v1/devices` | no | ARP-discovered devices |
| GET | `/api/v1/config` | yes | Current configuration (secrets not returned) |
| POST | `/api/v1/config` | yes | Update name, backend URL/token, intervals (reboot needed for Wi-Fi) |
| POST | `/api/v1/scan` | yes | Trigger an immediate ARP scan |
| POST | `/api/v1/reboot` | yes | Reboot |
| POST | `/api/v1/ota` | yes | Firmware upload (multipart field `firmware`) |

Example:

```bash
curl http://192.168.1.50/api/v1/status | python3 -m json.tool
curl -X POST -H "X-Auth-Token: $ESP32_API_TOKEN" http://192.168.1.50/api/v1/scan
```

## Telegram commands

`/start`, `/status`, `/devices`, `/usage`, `/speed`, `/help` – see
[telegram.md](telegram.md). The bot only answers commands; no periodic messages.
