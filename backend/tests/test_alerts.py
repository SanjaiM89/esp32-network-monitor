import time

import pytest

from app.alerts import evaluate_limits
from app.config import Settings
from app.db import connect, ensure_source, set_setting
from app.state import AppContext


@pytest.fixture
async def ctx(tmp_path):
    db = await connect(str(tmp_path / "alerts.db"))
    settings = Settings(_env_file=None, database_path=str(tmp_path / "alerts.db"))
    context = AppContext(db, settings)
    yield context
    await db.close()


async def add_router_usage(ctx, bytes_used: int) -> int:
    source_id = await ensure_source(ctx.db, "router", "http://router:1900", "Test Router")
    bucket = int(time.time()) // 300 * 300
    await ctx.db.execute(
        "INSERT INTO usage_buckets(source_id, bucket_start, rx_bytes, tx_bytes, samples) "
        "VALUES (?, ?, ?, 0, 1) ON CONFLICT(source_id, bucket_start) DO UPDATE SET "
        "rx_bytes = rx_bytes + excluded.rx_bytes",
        (source_id, bucket, bytes_used))
    await ctx.db.commit()
    ctx.router_available = True
    return source_id


@pytest.mark.asyncio
async def test_limits_record_once_per_threshold(ctx):
    await set_setting(ctx.db, "limit_daily_gb", "1")
    await add_router_usage(ctx, 600_000_000)  # 0.6 GB of 1 GB = 60%

    first = await evaluate_limits(ctx)
    assert [a["threshold"] for a in first] == [50]

    second = await evaluate_limits(ctx)
    assert second == []  # de-duplicated

    await add_router_usage(ctx, 200_000_000)  # 0.8 GB = 80%
    third = await evaluate_limits(ctx)
    assert [a["threshold"] for a in third] == [75]


@pytest.mark.asyncio
async def test_limits_not_evaluated_without_router_counters(ctx):
    await set_setting(ctx.db, "limit_daily_gb", "1")
    ctx.router_available = False
    assert await evaluate_limits(ctx) == []


@pytest.mark.asyncio
async def test_limits_disabled_by_default(ctx):
    assert await evaluate_limits(ctx) == []
