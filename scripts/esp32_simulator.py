#!/usr/bin/env python3
"""Send emulated ESP32 telemetry to a running backend.

Useful to exercise the dashboard/backend without hardware. This is a
protocol-level emulator, not a hardware emulator.

Usage:
    python3 scripts/esp32_simulator.py --url http://localhost:8099 \
        --token <ESP32_API_TOKEN> --interval 2
"""
from __future__ import annotations

import argparse
import itertools
import json
import time
import urllib.request

DEVICES = [
    ("aa:bb:cc:dd:ee:01", "192.168.1.10"),
    ("aa:bb:cc:dd:ee:02", "192.168.1.11"),
    ("02:11:22:33:44:55", "192.168.1.12"),
]


def payload(rx: int, tx: int, uptime: int, device_id: str) -> dict:
    return {
        "device_id": device_id,
        "name": "simulated esp32",
        "fw": "sim",
        "model": "emulated",
        "uptime_s": uptime,
        "boot_reset_reason": "poweron",
        "wifi": {"connected": True, "ssid": "SimNet", "bssid": "aa:bb:cc:dd:ee:ff",
                 "ip": "192.168.1.50", "gateway": "192.168.1.1",
                 "dns1": "192.168.1.1", "dns2": "0.0.0.0", "rssi": -55},
        "counters": {"available": True, "rx_bytes": rx, "tx_bytes": tx,
                     "rx_packets": 1, "tx_packets": 1},
        "devices": [{"mac": m, "ip": ip, "last_seen_s": 1} for m, ip in DEVICES],
        "health": {"free_heap": 200000, "last_error": ""},
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://localhost:8099")
    parser.add_argument("--token", required=True)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--device-id", default="esp32-sim-01")
    args = parser.parse_args()

    endpoint = args.url.rstrip("/") + "/api/esp32/sample"
    rx, tx, uptime = 1_000_000, 500_000, 100
    print(f"sending emulated telemetry to {endpoint} every {args.interval}s (Ctrl+C to stop)")
    try:
        while True:
            rx += 40_000 + (int(time.time()) % 7) * 3_000
            tx += 8_000
            uptime += int(args.interval)
            body = json.dumps(payload(rx, tx, uptime, args.device_id)).encode()
            req = urllib.request.Request(
                endpoint, data=body,
                headers={"Content-Type": "application/json",
                         "X-Auth-Token": args.token})
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    print(f"  rx={rx} tx={tx} -> {resp.status}")
            except Exception as exc:  # noqa: BLE001
                print(f"  post failed: {exc}")
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
