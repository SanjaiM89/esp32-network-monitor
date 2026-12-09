import pytest
import pytest_asyncio

from app.config import Settings
from app.db import connect
from app.ingest import ingest_esp32
from app.state import AppContext


@pytest_asyncio.fixture
async def ctx(tmp_path):
    db = await connect(str(tmp_path / "test.db"))
    settings = Settings(_env_file=None, database_path=str(tmp_path / "test.db"),
                        esp32_api_token="test-token")
    context = AppContext(db, settings)
    yield context
    await db.close()


def sample(rx, tx, uptime, macs=("aa:bb:cc:dd:ee:01",)):
    return {
        "device_id": "esp32-test",
        "name": "test esp32",
        "fw": "1.0.0",
        "uptime_s": uptime,
        "boot_reset_reason": "poweron",
        "wifi": {"connected": True, "ssid": "TestNet", "ip": "192.168.1.50",
                 "gateway": "192.168.1.1", "rssi": -50},
        "counters": {"available": True, "rx_bytes": rx, "tx_bytes": tx,
                     "rx_packets": 1, "tx_packets": 1},
        "devices": [{"mac": m, "ip": "192.168.1.10", "last_seen_s": 1} for m in macs],
        "health": {"free_heap": 100000, "last_error": ""},
    }


async def bucket_totals(ctx):
    row = await (await ctx.db.execute(
        "SELECT COALESCE(SUM(rx_bytes),0) AS rx, COALESCE(SUM(tx_bytes),0) AS tx "
        "FROM usage_buckets")).fetchone()
    return int(row["rx"]), int(row["tx"])


@pytest.mark.asyncio
async def test_ingest_accumulates_deltas(ctx):
    await ingest_esp32(ctx, sample(1000, 500, 10))
    assert await bucket_totals(ctx) == (0, 0)  # first sample is a baseline
    await ingest_esp32(ctx, sample(1600, 700, 12))
    assert await bucket_totals(ctx) == (600, 200)
    await ingest_esp32(ctx, sample(2000, 900, 14))
    assert await bucket_totals(ctx) == (1000, 400)


@pytest.mark.asyncio
async def test_ingest_handles_reboot_reset(ctx):
    await ingest_esp32(ctx, sample(5000, 4000, 100))
    await ingest_esp32(ctx, sample(5500, 4500, 102))
    assert await bucket_totals(ctx) == (500, 500)
    # reboot: uptime and counters restart
    await ingest_esp32(ctx, sample(100, 50, 3))
    assert await bucket_totals(ctx) == (600, 550)


@pytest.mark.asyncio
async def test_ingest_requires_device_id(ctx):
    from app.ingest import IngestError
    with pytest.raises(IngestError):
        await ingest_esp32(ctx, {"counters": {}})


@pytest.mark.asyncio
async def test_devices_are_merged_by_mac(ctx):
    await ingest_esp32(ctx, sample(10, 10, 1))
    await ingest_esp32(ctx, sample(20, 20, 2))
    row = await (await ctx.db.execute("SELECT COUNT(*) AS n FROM devices")).fetchone()
    assert int(row["n"]) == 1
    # second MAC appears
    await ingest_esp32(ctx, sample(30, 30, 3, macs=("aa:bb:cc:dd:ee:01", "aa:bb:cc:dd:ee:02")))
    row = await (await ctx.db.execute("SELECT COUNT(*) AS n FROM devices")).fetchone()
    assert int(row["n"]) == 2


@pytest.mark.asyncio
async def test_unavailable_counters_do_not_create_fake_usage(ctx):
    payload = sample(100, 100, 1)
    payload["counters"] = {"available": False}
    await ingest_esp32(ctx, payload)
    assert await bucket_totals(ctx) == (0, 0)


@pytest.mark.asyncio
async def test_period_totals_by_kind(ctx):
    await ingest_esp32(ctx, sample(1000, 1000, 1))
    await ingest_esp32(ctx, sample(2000, 1500, 2))
    today = await ctx.period_totals(ctx.day_start(), "esp32")
    assert today == {"rx": 1000, "tx": 500}
