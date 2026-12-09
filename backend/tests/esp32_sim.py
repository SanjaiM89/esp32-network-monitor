"""Protocol-level ESP32 emulator for the backend test suite.

It speaks the same HTTP/JSON contract as the real firmware
(firmware/src/backend_client.cpp) so the ingest -> accounting -> analytics path
can be exercised without hardware.

It does NOT emulate the ESP32 chip, Wi-Fi PHY, lwIP or the ARP scanner; those
still need a physical board for hardware-level verification.
"""
from __future__ import annotations


class Esp32Emulator:
    def __init__(self, device_id: str = "esp32-emu-01", name: str = "emulated esp32",
                 token: str = "emulator-token") -> None:
        self.device_id = device_id
        self.name = name
        self.token = token
        self.rx = 100_000
        self.tx = 50_000
        self.uptime = 100
        self.devices = [
            {"mac": "aa:bb:cc:dd:ee:01", "ip": "192.168.1.10", "last_seen_s": 1},
        ]

    # ------------------------------------------------------------- simulation
    def add_device(self, mac: str, ip: str) -> None:
        self.devices.append({"mac": mac, "ip": ip, "last_seen_s": 2})

    def sample(self, rx_delta: int = 0, tx_delta: int = 0) -> dict:
        self.rx += rx_delta
        self.tx += tx_delta
        self.uptime += 2
        return self.payload()

    def reboot(self) -> None:
        """Counters restart at zero; uptime goes backwards."""
        self.rx = 0
        self.tx = 0
        self.uptime = 0

    # ----------------------------------------------------------------- output
    def payload(self) -> dict:
        return {
            "device_id": self.device_id,
            "name": self.name,
            "fw": "test",
            "model": "emulated",
            "uptime_s": self.uptime,
            "boot_reset_reason": "poweron",
            "wifi": {
                "connected": True, "ssid": "EmuNet", "bssid": "aa:bb:cc:dd:ee:ff",
                "ip": "192.168.1.50", "gateway": "192.168.1.1",
                "dns1": "192.168.1.1", "dns2": "0.0.0.0", "rssi": -50,
            },
            "counters": {
                "available": True, "rx_bytes": self.rx, "tx_bytes": self.tx,
                "rx_packets": 1, "tx_packets": 1,
            },
            "devices": list(self.devices),
            "health": {"free_heap": 200000, "last_error": "", "reset_reason": "poweron"},
        }

    def post(self, client, url: str = "/api/esp32/sample", with_token: bool = True):
        headers = {"X-Auth-Token": self.token} if with_token else {}
        return client.post(url, json=self.payload(), headers=headers)
