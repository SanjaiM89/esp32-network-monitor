"""Ingestion of telemetry pushed by the ESP32."""
from __future__ import annotations

import json
import time
from typing import Any

from .db import ensure_source
from .state import AppContext


class IngestError(ValueError):
    pass


async def ingest_esp32(ctx: AppContext, payload: dict[str, Any]) -> dict[str, Any]:
    device_id = str(payload.get("device_id") or "").strip()
    if not device_id:
        raise IngestError("device_id is required")

    now = time.time()
    name = str(payload.get("name") or device_id)
    source_id = await ensure_source(ctx.db, "esp32", device_id, name)

    counters = payload.get("counters") or {}
    health = payload.get("health") or {}
    uptime = payload.get("uptime_s")
    if uptime is None:
        uptime = health.get("uptime_s")

    prev = ctx.latest_esp32
    force_reset = False
    if prev and uptime is not None and prev.get("uptime_s") is not None:
        try:
            force_reset = int(uptime) < int(prev["uptime_s"])
        except (TypeError, ValueError):
            force_reset = False

    detail = ""
    if bool(counters.get("available")):
        await ctx.record_counters(
            source_id, "esp32", name,
            int(counters.get("rx_bytes", 0)),
            int(counters.get("tx_bytes", 0)),
            ts=now,
            available=True,
            detail="IP-layer counters on the ESP32 interface",
            force_reset=force_reset,
            meta=json.dumps({
                "fw": payload.get("fw"),
                "uptime_s": uptime,
                "reset_reason": payload.get("boot_reset_reason"),
            }),
        )
    else:
        detail = "ESP32 interface counters unavailable"
        ctx.mark_source_unavailable(source_id, "esp32", name, detail)

    devices = payload.get("devices") or []
    if devices:
        await ctx.update_devices(devices, now=now)

    await ctx.db.execute(
        "INSERT INTO esp32_health(device_id, ts, payload) VALUES (?, ?, ?)",
        (device_id, now, json.dumps(payload)))
    await ctx.db.commit()

    ctx.latest_esp32 = payload
    ctx.latest_esp32_ts = now

    from .alerts import evaluate_limits
    await evaluate_limits(ctx)

    await ctx.hub.broadcast({
        "type": "sample",
        "ts": now,
        "esp32": {
            "device_id": device_id,
            "wifi": payload.get("wifi"),
            "counters": counters,
            "uptime_s": uptime,
        },
        "live": [s.as_dict() for s in ctx.live.values()],
        "devices_online": await online_device_count(ctx),
    })

    return {"ok": True, "server_time": now, "force_reset": force_reset}


async def online_device_count(ctx: AppContext) -> int:
    row = await (await ctx.db.execute(
        "SELECT COUNT(*) AS n FROM devices WHERE online = 1")).fetchone()
    return int(row["n"])
