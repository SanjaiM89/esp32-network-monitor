"""Limit evaluation and alert persistence."""
from __future__ import annotations

from .accounting import THRESHOLDS, human_bytes, percent
from .db import get_setting
from .state import AppContext


async def _alert_exists(ctx: AppContext, scope: str, target: str, period: str,
                        threshold: int, period_start: float) -> bool:
    row = await (await ctx.db.execute(
        "SELECT 1 FROM alerts WHERE scope = ? AND target = ? AND period = ? "
        "AND threshold = ? AND ts >= ? LIMIT 1",
        (scope, target, period, threshold, period_start))).fetchone()
    return row is not None


async def evaluate_limits(ctx: AppContext) -> list[dict]:
    """Evaluate configured limits and persist newly crossed thresholds.

    Limits apply to the network-wide router source. If the router does not
    expose counters, limits are reported as not evaluable instead of being
    silently applied to a different (smaller) measurement scope.
    """
    daily_gb = float(await get_setting(ctx.db, "limit_daily_gb", "0") or 0)
    monthly_gb = float(await get_setting(ctx.db, "limit_monthly_gb", "0") or 0)
    if daily_gb <= 0 and monthly_gb <= 0:
        return []

    row = await (await ctx.db.execute(
        "SELECT id, name FROM sources WHERE kind = 'router' ORDER BY id LIMIT 1")).fetchone()
    if not row or not ctx.router_available:
        return []

    source_id, name = int(row["id"]), row["name"]
    created: list[dict] = []
    checks = [
        ("daily", ctx.day_start(), daily_gb),
        ("monthly", ctx.month_start(), monthly_gb),
    ]
    for period, period_start, limit_gb in checks:
        if limit_gb <= 0:
            continue
        rx, tx = await ctx.source_period_sum(source_id, period_start)
        used = rx + tx
        limit_bytes = limit_gb * 1e9
        pct = percent(used, limit_bytes)
        for threshold in THRESHOLDS:
            if pct >= threshold and not await _alert_exists(
                    ctx, "network", name, period, threshold, period_start):
                message = (f"{period.capitalize()} network usage reached {threshold}%: "
                           f"{human_bytes(used)} of {human_bytes(limit_bytes)}")
                cur = await ctx.db.execute(
                    "INSERT INTO alerts(ts, scope, target, threshold, period, message) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (__import__("time").time(), "network", name, threshold, period, message))
                created.append({"id": cur.lastrowid, "threshold": threshold,
                                "period": period, "message": message})
    if created:
        await ctx.db.commit()
    return created
