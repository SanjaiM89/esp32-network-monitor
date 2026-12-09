"""FastAPI backend for the ESP32 Network Monitor."""
from __future__ import annotations

import asyncio
import json
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .accounting import human_bytes, percent
from .config import PROJECT_ROOT, get_settings
from .db import connect, get_setting, set_setting
from .ingest import IngestError, ingest_esp32
from .sources.host import HostInterfaceSource
from .sources.upnp import UpnpRouterSource
from .state import AppContext
from .telegram_bot import TelegramBot

DASHBOARD_DIST = PROJECT_ROOT / "dashboard" / "dist"
ALLOWED_SETTINGS = {
    "limit_daily_gb", "limit_monthly_gb",
    "telegram_alerts", "retention_days",
}


async def _pruner(ctx: AppContext) -> None:
    while True:
        await asyncio.sleep(3600)
        await ctx.prune()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    db = await connect(settings.database_path)
    ctx = AppContext(db, settings)
    app.state.ctx = ctx

    row = await (await db.execute(
        "SELECT payload, ts FROM esp32_health ORDER BY ts DESC LIMIT 1")).fetchone()
    if row:
        try:
            ctx.latest_esp32 = json.loads(row["payload"])
            ctx.latest_esp32_ts = float(row["ts"])
        except json.JSONDecodeError:
            pass

    tasks: list[asyncio.Task] = []
    closers = []
    if settings.router_upnp_url:
        router = UpnpRouterSource(ctx, settings.router_upnp_url)
        closers.append(router)
        tasks.append(asyncio.create_task(router.run()))
    if settings.host_monitor_enabled:
        tasks.append(asyncio.create_task(HostInterfaceSource(ctx, settings.host_interface).run()))
    if settings.telegram_bot_token:
        bot = TelegramBot(ctx, settings.telegram_bot_token, settings.allowed_user_ids)
        closers.append(bot)
        tasks.append(asyncio.create_task(bot.run()))
        tasks.append(asyncio.create_task(bot.alert_loop()))
    tasks.append(asyncio.create_task(_pruner(ctx)))

    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for closer in closers:
            await closer.close()
        await db.close()


app = FastAPI(title="ESP32 Network Monitor", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def ctx_of(request: Request) -> AppContext:
    return request.app.state.ctx


def _human_ts(ts: float | None) -> str:
    if not ts:
        return ""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))


# ---------------------------------------------------------------- ESP32 ingest
@app.post("/api/esp32/sample")
async def esp32_sample(request: Request):
    settings = get_settings()
    ctx = ctx_of(request)
    token = request.headers.get("X-Auth-Token", "")
    if not settings.esp32_api_token:
        raise HTTPException(503, "ESP32 API token is not configured on the backend")
    if token != settings.esp32_api_token:
        raise HTTPException(401, "invalid X-Auth-Token")
    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(400, "invalid JSON body")
    try:
        return await ingest_esp32(ctx, payload)
    except IngestError as exc:
        raise HTTPException(400, str(exc))


# ------------------------------------------------------------------- read APIs
@app.get("/api/overview")
async def overview(request: Request):
    ctx = ctx_of(request)
    now = time.time()
    devices_online = await (await ctx.db.execute(
        "SELECT COUNT(*) AS n FROM devices WHERE online = 1")).fetchone()
    devices_known = await (await ctx.db.execute(
        "SELECT COUNT(*) AS n FROM devices")).fetchone()

    net_total = await ctx.all_time_totals("router")
    net_today = await ctx.period_totals(ctx.day_start(), "router")
    net_month = await ctx.period_totals(ctx.month_start(), "router")

    esp = ctx.latest_esp32 or {}
    health = esp.get("health") or {}

    daily_gb = float(await get_setting(ctx.db, "limit_daily_gb", "0") or 0)
    monthly_gb = float(await get_setting(ctx.db, "limit_monthly_gb", "0") or 0)
    used_today = net_today["rx"] + net_today["tx"]
    used_month = net_month["rx"] + net_month["tx"]

    return {
        "now": now,
        "now_human": _human_ts(now),
        "network": {
            "available": ctx.router_available,
            "reason": ctx.router_detail,
            "total": net_total,
            "today": net_today,
            "month": net_month,
        },
        "sources": [s.as_dict() for s in ctx.live.values()],
        "devices": {"online": int(devices_online["n"]), "known": int(devices_known["n"])},
        "wifi": esp.get("wifi") or {},
        "esp32": {
            "online": ctx.latest_esp32_ts > 0 and (now - ctx.latest_esp32_ts) < 30,
            "last_seen_s": round(now - ctx.latest_esp32_ts, 1) if ctx.latest_esp32_ts else None,
            "device_id": esp.get("device_id"),
            "fw": esp.get("fw"),
            "model": esp.get("model"),
            "uptime_s": esp.get("uptime_s"),
            "free_heap": health.get("free_heap"),
            "last_error": health.get("last_error"),
        },
        "router": ctx.latest_router_info or {},
        "limits": {
            "daily_gb": daily_gb,
            "monthly_gb": monthly_gb,
            "evaluable": ctx.router_available,
            "today_percent": round(percent(used_today, daily_gb * 1e9), 1) if daily_gb else None,
            "month_percent": round(percent(used_month, monthly_gb * 1e9), 1) if monthly_gb else None,
            "reason": None if ctx.router_available else "no network-wide counter source",
        },
        "alerts": await _recent_alerts(ctx),
        "backend_uptime_s": int(now - ctx.started_at),
    }


async def _recent_alerts(ctx: AppContext, limit: int = 20) -> list[dict]:
    rows = await (await ctx.db.execute(
        "SELECT id, ts, scope, target, threshold, period, message, delivered "
        "FROM alerts ORDER BY id DESC LIMIT ?", (limit,))).fetchall()
    return [dict(r) for r in rows]


@app.get("/api/devices")
async def devices(request: Request):
    ctx = ctx_of(request)
    rows = await (await ctx.db.execute(
        "SELECT id, mac, ip, name, vendor, is_randomized, first_seen, last_seen, online, "
        "usage_available, rx_bytes, tx_bytes FROM devices "
        "ORDER BY online DESC, last_seen DESC")).fetchall()
    return {"devices": [dict(r) for r in rows]}


@app.put("/api/devices/{mac}")
async def rename_device(mac: str, request: Request):
    ctx = ctx_of(request)
    body = await request.json()
    name = str(body.get("name") or "").strip()[:64]
    cur = await ctx.db.execute("UPDATE devices SET name = ? WHERE mac = ?", (name, mac.lower()))
    await ctx.db.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, "device not found")
    return {"ok": True}


@app.get("/api/analytics")
async def analytics(request: Request, range_: str = "day"):
    ctx = ctx_of(request)
    now = time.time()
    spans = {"day": 86400, "week": 7 * 86400, "month": 31 * 86400}
    span = spans.get(range_, 86400)
    since = now - span

    # Never sum across sources (that would double-count). Pick one metered
    # source, preferring sources that are actually reporting live data:
    # router first, then ESP32, then host.
    order = {"router": 0, "esp32": 1, "host": 2}
    candidates = [s for s in ctx.live.values() if s.available and s.ts]
    if candidates:
        best = sorted(candidates, key=lambda s: (order.get(s.kind, 9), -s.ts))[0]
        source = {"id": best.source_id, "kind": best.kind, "name": best.name}
    else:
        row = await (await ctx.db.execute(
            "SELECT id, kind, name FROM sources ORDER BY CASE kind "
            "WHEN 'router' THEN 0 WHEN 'esp32' THEN 1 WHEN 'host' THEN 2 ELSE 9 END, id LIMIT 1"
        )).fetchone()
        source = dict(row) if row else None
    rows = await ctx.series(source["id"] if source else None, since)

    group = 3600 if range_ == "day" else 86400
    grouped: dict[int, dict] = {}
    for r in rows:
        key = (r["t"] // group) * group
        g = grouped.setdefault(key, {"t": key, "rx": 0, "tx": 0})
        g["rx"] += r["rx"]
        g["tx"] += r["tx"]
    points = [grouped[k] for k in sorted(grouped)]
    total_rx = sum(p["rx"] for p in points)
    total_tx = sum(p["tx"] for p in points)

    if source is None:
        note = "No counter source has reported yet"
    elif source["kind"] == "router":
        note = "Network-wide router counters"
    elif source["kind"] == "esp32":
        note = "ESP32 interface only – not network-wide"
    else:
        note = "This computer only – not network-wide"
    return {
        "range": range_,
        "source": source,
        "scope_note": note,
        "points": points,
        "total": {"rx": total_rx, "tx": total_tx},
        "human": {"rx": human_bytes(total_rx), "tx": human_bytes(total_tx)},
    }


@app.get("/api/network")
async def network(request: Request):
    ctx = ctx_of(request)
    esp = ctx.latest_esp32 or {}
    return {
        "wifi": esp.get("wifi") or {},
        "esp32": {
            "device_id": esp.get("device_id"),
            "fw": esp.get("fw"),
            "model": esp.get("model"),
            "uptime_s": esp.get("uptime_s"),
            "sample_interval_ms": esp.get("sample_interval_ms"),
            "boot_reset_reason": esp.get("boot_reset_reason"),
            "health": esp.get("health") or {},
            "last_seen": _human_ts(ctx.latest_esp32_ts),
        },
        "router": ctx.latest_router_info or {},
        "router_available": ctx.router_available,
        "router_detail": ctx.router_detail,
        "host_interface": ctx.host_iface,
        "sources": [s.as_dict() for s in ctx.live.values()],
    }


@app.get("/api/settings")
async def get_settings_api(request: Request):
    ctx = ctx_of(request)
    rows = await (await ctx.db.execute("SELECT key, value FROM settings")).fetchall()
    stored = {r["key"]: r["value"] for r in rows}
    return {
        "stored": stored,
        "retention_days": get_settings().sample_retention_days,
        "router_configured": bool(get_settings().router_upnp_url),
        "telegram_configured": bool(get_settings().telegram_bot_token),
    }


@app.put("/api/settings")
async def put_settings(request: Request):
    ctx = ctx_of(request)
    body = await request.json()
    updated = {}
    for key, value in body.items():
        if key not in ALLOWED_SETTINGS:
            continue
        await set_setting(ctx.db, key, str(value))
        updated[key] = value
    return {"ok": True, "updated": updated}


@app.get("/api/alerts")
async def alerts(request: Request):
    return {"alerts": await _recent_alerts(ctx_of(request), limit=100)}


@app.get("/api/health")
async def health(request: Request):
    ctx = ctx_of(request)
    return {
        "status": "ok",
        "uptime_s": int(time.time() - ctx.started_at),
        "esp32_last_seen_s": round(time.time() - ctx.latest_esp32_ts, 1)
        if ctx.latest_esp32_ts else None,
    }


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    ctx: AppContext = ws.app.state.ctx
    await ws.accept()
    await ctx.hub.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await ctx.hub.disconnect(ws)


# ------------------------------------------------------------- dashboard static
if DASHBOARD_DIST.exists():
    app.mount("/", StaticFiles(directory=str(DASHBOARD_DIST), html=True), name="dashboard")
else:
    @app.get("/", response_class=HTMLResponse)
    async def index():
        return (
            "<html><body style='font-family:sans-serif;background:#0b1220;color:#e6edf7;"
            "padding:40px'><h2>ESP32 Network Monitor backend</h2>"
            "<p>The dashboard has not been built yet. Run "
            "<code>npm install &amp;&amp; npm run build</code> in <code>dashboard/</code>.</p>"
            "<p>API docs: <a style='color:#7aa2ff' href='/docs'>/docs</a></p>"
            "</body></html>")


if __name__ == "__main__":
    import uvicorn

    settings = get_settings()
    uvicorn.run("app.main:app", host=settings.backend_host,
                port=settings.backend_port, reload=False)
