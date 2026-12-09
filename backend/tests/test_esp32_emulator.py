"""End-to-end test of the backend using the protocol-level ESP32 emulator."""
import pytest
from fastapi.testclient import TestClient

from esp32_sim import Esp32Emulator


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "emulator.db"))
    monkeypatch.setenv("HOST_MONITOR_ENABLED", "false")
    monkeypatch.setenv("ROUTER_UPNP_URL", "")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    monkeypatch.setenv("ESP32_API_TOKEN", "emulator-token")

    from app.config import get_settings

    get_settings.cache_clear()
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def test_emulated_esp32_end_to_end(client):
    sim = Esp32Emulator()

    # authentication is enforced
    assert sim.post(client, with_token=False).status_code == 401

    # first sample is a baseline
    assert sim.post(client).status_code == 200
    sim.sample(rx_delta=1500, tx_delta=700)
    assert sim.post(client).status_code == 200

    overview = client.get("/api/overview").json()
    assert overview["esp32"]["online"] is True
    source = next(s for s in overview["sources"] if s["kind"] == "esp32")
    assert source["rx_total"] == sim.rx
    assert source["tx_total"] == sim.tx
    assert source["available"] is True

    # devices reported by the emulated ESP32 are registered
    devices = client.get("/api/devices").json()["devices"]
    assert "aa:bb:cc:dd:ee:01" in {d["mac"] for d in devices}

    # analytics never sums across sources and reports the measured deltas
    analytics = client.get("/api/analytics?range=day").json()
    assert analytics["source"]["kind"] == "esp32"
    assert analytics["total"] == {"rx": 1500, "tx": 700}


def test_emulated_reboot_does_not_break_accounting(client):
    sim = Esp32Emulator()
    assert sim.post(client).status_code == 200
    sim.sample(rx_delta=1000, tx_delta=500)
    assert sim.post(client).status_code == 200

    sim.reboot()
    sim.sample(rx_delta=200, tx_delta=100)
    assert sim.post(client).status_code == 200

    analytics = client.get("/api/analytics?range=day").json()
    assert analytics["total"] == {"rx": 1200, "tx": 600}
