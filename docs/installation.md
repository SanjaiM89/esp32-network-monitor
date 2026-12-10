# Installation, flashing and operation

## Hardware requirements

- ESP32 development board with USB-UART bridge (this deployment: CP2102,
  `/dev/ttyUSB0`). Classic ESP32, 4 MB flash is sufficient (firmware ≈ 1 MB).
- A host computer for the backend/dashboard (Linux, macOS or Windows with Python).
- 2.4 GHz Wi-Fi network (ESP32 does not support 5 GHz).

No extra hardware is required for the ESP32/host measurements. Network-wide
metering needs a gateway that exposes counters – see [router-setup.md](router-setup.md).

### Hardware detected in this deployment

| Property | Value |
|---|---|
| Chip | ESP32-D0WD-V3 (revision 3.1), dual core, 240 MHz |
| Flash | 4 MB (`Detected flash size: 4MB`) |
| USB-UART | Silicon Labs CP2102 (`/dev/ttyUSB0`) |
| Wi-Fi MAC | see `esptool chip-id` |
| Original firmware | backed up with `esptool read-flash` before flashing (see below) |

Restore the original firmware any time with:

```bash
esptool --port /dev/ttyUSB0 write-flash 0x0 backups/esp32-original-4MB.bin
```

### Power note (brownout workaround)

This board browns out during Wi-Fi calibration on a marginal USB supply. The
firmware therefore sets a lower TX power and keeps modem sleep enabled, and the
build flag `NETMON_RELAX_BROWNOUT=1` disables the brownout detector (see
`platformio.ini`). Prefer a powered USB port or a good cable; once the board has
a stable supply, remove that flag to keep the protection enabled.

### Monitor self-traffic

The ESP32's own counters include the telemetry it uploads (default one sample
every 2 s, device list every 10th sample). That traffic is real and is shown in
the ESP32 scope; raising the sample interval to 5 s cuts it by about 60 %.


## 1. Backend host setup

```bash
cd esp32-network-monitor
cp .env.example .env
chmod 600 .env
# edit .env: ESP32_API_TOKEN, TELEGRAM_BOT_TOKEN, ROUTER_UPNP_URL, Wi-Fi credentials
```

`.env` keys:

| Key | Meaning |
|---|---|
| `BACKEND_HOST` / `BACKEND_PORT` | Listen address (use `0.0.0.0` so the ESP32 can reach it) |
| `ESP32_API_TOKEN` | Shared secret for `/api/esp32/sample` |
| `TELEGRAM_BOT_TOKEN` | BotFather token (server-side only) |
| `TELEGRAM_ALLOWED_USER_IDS` | Comma-separated Telegram user IDs allowed to use the bot |
| `ROUTER_UPNP_URL` | e.g. `http://192.168.1.7:1900` (empty disables) |
| `HOST_INTERFACE` | Interface to meter from `/proc/net/dev` (empty = default route) |
| `WIFI_SSID` / `WIFI_PASSWORD` | Used to generate the firmware provisioning header |
| `BACKEND_URL` | Address the ESP32 uses to reach this backend |

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
cd backend
../.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8099
```

Open `http://<host>:8099/` for the dashboard and `http://<host>:8099/docs` for
the OpenAPI page.

Run the tests:

```bash
cd backend
../.venv/bin/python -m pytest -q
```

## 2. Dashboard

```bash
cd dashboard
npm install
npm run build        # output in dashboard/dist, served by the backend
```

Development with hot reload:

```bash
npm run dev          # http://localhost:5173, proxies /api and /ws
```

## 3. Firmware

Install PlatformIO (already inside `.venv` in this project) and generate the
provisioning header from `.env`:

```bash
bash scripts/gen_secrets.sh   # writes firmware/include/secrets.h (git-ignored)
.venv/bin/pio run -d firmware          # compile
.venv/bin/pio run -d firmware -t upload --upload-port /dev/ttyUSB0
.venv/bin/pio device monitor -d firmware -p /dev/ttyUSB0 -b 115200
```

### Serial permissions (Linux)

```bash
sudo usermod -aG dialout "$USER"   # log out / in afterwards
# or a temporary chmod for the current session:
sudo chmod 666 /dev/ttyUSB0
```

### Board detection

```bash
esptool --port /dev/ttyUSB0 chip-id
esptool --port /dev/ttyUSB0 flash-id
```

`platformio.ini` uses `board = esp32dev` (ESP32 DevKit). For a different chip:

| Chip | Board id |
|---|---|
| ESP32-S3 | `esp32-s3-devkitc-1` |
| ESP32-S2 | `esp32-s2-saola-1` |
| ESP32-C3 | `esp32-c3-devkitm-1` |

### Backup before overwriting

This repository was installed on a board that previously ran other firmware.
Always back up the existing flash first:

```bash
esptool --port /dev/ttyUSB0 --baud 460800 read-flash 0 0x400000 backups/original-4MB.bin
```

Then flash. To restore the backup:

```bash
esptool --port /dev/ttyUSB0 write-flash 0x0 backups/original-4MB.bin
```

### First boot / provisioning

On first boot the firmware uses `secrets.h` defaults. If Wi-Fi is missing
(or NVS was erased), it starts the captive portal `ESP32-NetMon-Setup` (open AP,
10-minute timeout): connect to it, fill in SSID, password, backend URL and API
token, save – the device reboots and joins the network. Settings are stored in
NVS.

Once configured, the device **never leaves station mode on its own**: it keeps
retrying the saved network forever with capped backoff (max 30 s), so a router
reboot or power cut always ends with the ESP32 rejoining. To re-provision
(e.g. after changing the Wi-Fi password), erase the NVS partition and reboot:

```bash
.venv/bin/pio run -d firmware -t erase --upload-port /dev/ttyUSB0
# or: esptool --port /dev/ttyUSB0 erase-region 0x9000 0x6000
```

### Status LED

The firmware drives the onboard LED (blue, GPIO2 on typical DevKit boards):

| State | Pattern |
|---|---|
| Not connected to Wi-Fi | 1 Hz slow blink |
| Just connected | solid blue for 10 seconds |
| Connected and reading data | double blue pulse every 10 seconds (heartbeat) |
| Wi-Fi up but backend uploads failing | alternating red/blue, or fast blink if there is no red LED |

The ESP32 DevKit has a single blue LED; a red pattern needs a board with a
second LED (set `LED_RED_PIN` in `firmware/include/led_indicator.h`). The current
LED state is exposed in `/api/v1/status` as `led.state`.

### OTA update

Local HTTP OTA, token protected:

```bash
curl -F "firmware=@firmware/.pio/build/esp32dev/firmware.bin" \
     "http://<esp32-ip>/api/v1/ota?token=<ESP32_API_TOKEN>"
```

## 4. Verification checklist

```bash
# ESP32 API
curl http://<esp32-ip>/api/v1/status | python3 -m json.tool
curl http://<esp32-ip>/api/v1/devices | python3 -m json.tool

# backend
curl http://<host>:8099/api/overview | python3 -m json.tool
curl http://<host>:8099/api/network | python3 -m json.tool

# Telegram: send /status to your bot
```

Expected firmware serial output:

```
[app] starting services
[wifi] connected to <SSID>, ip=<ip> rssi=<rssi>
[counters] IP-layer byte counters installed
[api] HTTP API on port 80
```

## 5. Keep it running (systemd, optional)

`scripts/netmon-backend.service` is a template. Copy it to
`/etc/systemd/system/`, adjust `User`/`WorkingDirectory`/`ExecStart`, then:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now netmon-backend
```

## 6. Restart / operate

- Backend: restart the uvicorn service; SQLite history is preserved.
- Dashboard: rebuild and restart the backend.
- ESP32: press EN or power-cycle; counters reset and the backend continues its
  totals via reset detection.
- Data retention: raw samples are pruned after `sample_retention_days`; 5-minute
  buckets are kept indefinitely.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `Permission denied: /dev/ttyUSB0` | add user to `dialout` or chmod the port |
| `Could not open port ... Input/output error` | USB bridge dropped; re-plug the board |
| ESP32 cannot reach backend | backend must bind `0.0.0.0`; same subnet; firewall port 8099 |
| Dashboard shows `Unavailable` for network-wide data | router exposes no WAN counters – see router-setup.md |
| Telegram bot silent | token wrong, or your user ID not in `TELEGRAM_ALLOWED_USER_IDS` (the bot replies with your ID) |
