from app.telegram_format import (
    UNAVAILABLE,
    format_devices,
    format_speed,
    format_status,
    format_usage,
)


def _snapshot(network_available=False):
    return {
        "now": "2026-12-09 12:00:00",
        "system": {"online": True},
        "wifi": {"ssid": "TestNet", "esp_ip": "192.168.1.50",
                 "router_ip": "192.168.1.1", "rssi_dbm": -55},
        "network": {
            "available": network_available,
            "reason": "WAN link Down; no usable counters",
            "total": {"rx": 1_000_000, "tx": 500_000},
            "today": {"rx": 10_000, "tx": 5_000},
            "month": {"rx": 100_000, "tx": 50_000},
        },
        "esp32": {"available": True, "total_rx": 4000, "total_tx": 2000},
        "host": {"available": True, "total_rx": 8000, "total_tx": 3000},
        "speed": {"rx_bps": 12_500_000, "tx_bps": 2_000_000,
                  "ts_human": "2026-12-09 12:00:00", "source": "ESP32 (esp32)"},
        "devices": [
            {"name": "Laptop", "ip": "192.168.1.10", "mac": "aa:bb:cc:dd:ee:01",
             "online": True, "usage_available": False},
        ],
        "health": {"esp32_uptime_s": 3661, "router": "Unavailable",
                   "backend": "online", "last_collection": "2026-12-09 11:59:59",
                   "errors": []},
    }


def test_status_unavailable_network_is_explicit():
    msg = format_status(_snapshot(False))
    assert "NETWORK-WIDE" in msg
    assert UNAVAILABLE in msg
    assert "WAN link Down" in msg
    # measured ESP32 values are still shown
    assert "4.00 KB" in msg
    assert "12.50 Mbps" in msg
    assert "Laptop" in msg
    assert "1h 1m" in msg


def test_status_available_network_has_real_totals():
    msg = format_status(_snapshot(True))
    assert "1.00 MB" in msg
    assert "500.00 KB" in msg
    assert "⬇️ 10.00 KB / ⬆️ 5.00 KB" in msg


def test_devices_marks_usage_unavailable():
    msg = format_devices(_snapshot()["devices"])
    assert "Laptop" in msg
    assert "Unavailable" in msg


def test_devices_empty():
    assert "No devices" in format_devices([])


def test_usage_and_speed():
    snap = _snapshot(False)
    usage = format_usage(snap)
    assert UNAVAILABLE in usage
    speed = format_speed(snap)
    assert "12.50 Mbps" in speed and "2.00 Mbps" in speed
