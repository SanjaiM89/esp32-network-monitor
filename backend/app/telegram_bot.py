"""Telegram bot: long polling, command dispatch, on-demand reports."""
from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from .db import get_setting
from .state import AppContext
from . import telegram_format as fmt


def _human_ts(ts: float | None) -> str:
    if not ts:
        return ""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts))


class TelegramBot:
    def __init__(self, ctx: AppContext, token: str, allowed_ids: set[int]) -> None:
        self.ctx = ctx
        self.token = token
        self.allowed = allowed_ids
        self.client = httpx.AsyncClient(timeout=35.0)
        self.offset: int | None = None

    async def close(self) -> None:
        await self.client.aclose()

    async def _api(self, method: str, params: dict | None = None) -> Any:
        r = await self.client.post(
            f"https://api.telegram.org/bot{self.token}/{method}", json=params or {})
        data = r.json()
        if not data.get("ok"):
            raise RuntimeError(f"telegram {method}: {data.get('description')}")
        return data.get("result")

    async def send(self, chat_id: int, text: str) -> None:
        if len(text) > 4000:
            text = text[:3990] + "\n…"
        try:
            await self._api("sendMessage", {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
            })
        except Exception:  # noqa: BLE001 - malformed HTML fallback
            await self._api("sendMessage", {
                "chat_id": chat_id,
                "text": text.replace("<b>", "").replace("</b>", "")
                             .replace("<i>", "").replace("</i>", ""),
                "disable_web_page_preview": True,
            })

    async def run(self) -> None:
        while True:
            try:
                updates = await self._api("getUpdates", {
                    "timeout": 25,
                    "offset": self.offset,
                    "allowed_updates": ["message"],
                })
            except Exception:  # noqa: BLE001 - network / token errors
                await asyncio.sleep(5)
                continue
            for update in updates or []:
                self.offset = int(update["update_id"]) + 1
                try:
                    await self.handle_update(update)
                except Exception as exc:  # noqa: BLE001
                    self.ctx.last_error = f"telegram: {exc}"

    async def handle_update(self, update: dict) -> None:
        msg = update.get("message") or {}
        text = (msg.get("text") or "").strip()
        chat_id = (msg.get("chat") or {}).get("id")
        user_id = (msg.get("from") or {}).get("id")
        if not text.startswith("/") or chat_id is None:
            return

        if user_id not in self.allowed:
            await self.send(
                chat_id,
                "⛔ <b>Unauthorized.</b>\n"
                f"Your Telegram user id is <code>{user_id}</code>.\n"
                "Ask the owner to authorize it in the bot configuration.")
            return

        command = text.split()[0].split("@")[0].lower()
        snapshot = await build_snapshot(self.ctx)
        if command == "/start":
            await self.send(chat_id, fmt.format_start())
        elif command == "/help":
            await self.send(chat_id, fmt.format_help())
        elif command == "/status":
            await self.send(chat_id, fmt.format_status(snapshot))
        elif command == "/devices":
            await self.send(chat_id, fmt.format_devices(snapshot["devices"]))
        elif command == "/usage":
            await self.send(chat_id, fmt.format_usage(snapshot))
        elif command == "/speed":
            await self.send(chat_id, fmt.format_speed(snapshot))
        elif command == "/history":
            await self.send(chat_id, await self.history_message())
        else:
            await self.send(chat_id, "Unknown command. Send /help for the command list.")

    async def history_message(self) -> str:
        """Last 7 days of stored usage for one metered source (never summed)."""
        ctx = self.ctx
        order = {"router": 0, "esp32": 1, "host": 2}
        candidates = [s for s in ctx.live.values() if s.available and s.ts]
        if candidates:
            best = sorted(candidates, key=lambda s: (order.get(s.kind, 9), -s.ts))[0]
            source = {"id": best.source_id, "kind": best.kind, "name": best.name}
        else:
            row = await (await ctx.db.execute(
                "SELECT id, kind, name FROM sources ORDER BY CASE kind "
                "WHEN 'router' THEN 0 WHEN 'esp32' THEN 1 WHEN 'host' THEN 2 ELSE 9 END, id "
                "LIMIT 1")).fetchone()
            source = dict(row) if row else None
        if not source:
            return fmt.format_history([], "no counter source yet")

        since = time.time() - 7 * 86400
        rows = await (await ctx.db.execute(
            "SELECT date(bucket_start, 'unixepoch', 'localtime') AS day, "
            "SUM(rx_bytes) AS rx, SUM(tx_bytes) AS tx FROM usage_buckets "
            "WHERE source_id = ? AND bucket_start >= ? "
            "GROUP BY day ORDER BY day DESC", (source["id"], since))).fetchall()
        scope = f"{source['name']} ({source['kind']})"
        if source["kind"] == "esp32":
            scope += " – ESP32 interface only, not network-wide"
        elif source["kind"] == "host":
            scope += " – this computer only"
        return fmt.format_history([dict(r) for r in rows], scope)

    async def deliver_alerts(self) -> None:
        """Send limit alerts that have not been delivered yet."""
        enabled = await get_setting(self.ctx.db, "telegram_alerts", "1")
        if enabled == "0" or not self.allowed:
            return
        rows = await (await self.ctx.db.execute(
            "SELECT id, message FROM alerts WHERE delivered = 0 ORDER BY id LIMIT 10")).fetchall()
        for row in rows:
            text = f"🚨 <b>Data limit alert</b>\n{row['message']}"
            for chat_id in self.allowed:
                try:
                    await self.send(chat_id, text)
                except Exception:  # noqa: BLE001
                    return
            await self.ctx.db.execute(
                "UPDATE alerts SET delivered = 1 WHERE id = ?", (row["id"],))
            await self.ctx.db.commit()

    async def alert_loop(self) -> None:
        while True:
            try:
                await self.deliver_alerts()
            except Exception:  # noqa: BLE001
                pass
            await asyncio.sleep(10)


# --------------------------------------------------------------------------
# Snapshot assembly
# --------------------------------------------------------------------------
async def _device_rows(ctx: AppContext, limit: int = 50) -> list[dict]:
    rows = await (await ctx.db.execute(
        "SELECT mac, ip, name, online, usage_available, rx_bytes, tx_bytes, last_seen "
        "FROM devices ORDER BY online DESC, last_seen DESC LIMIT ?", (limit,))).fetchall()
    return [dict(r) for r in rows]


def _pick_speed(ctx: AppContext) -> tuple[dict, str]:
    order = {"router": 0, "esp32": 1, "host": 2}
    candidates = [s for s in ctx.live.values() if s.available and s.ts]
    if not candidates:
        return {}, ""
    src = sorted(candidates, key=lambda s: (order.get(s.kind, 9), -s.ts))[0]
    return {
        "rx_bps": src.rx_bps,
        "tx_bps": src.tx_bps,
        "ts_human": _human_ts(src.ts),
        "source": f"{src.name} ({src.kind})",
    }, src.kind


async def build_snapshot(ctx: AppContext) -> dict:
    now = time.time()
    esp = ctx.latest_esp32 or {}
    wifi = esp.get("wifi") or {}
    health_esp = esp.get("health") or {}

    net_available = ctx.router_available
    net_total = await ctx.all_time_totals("router")
    net_today = await ctx.period_totals(ctx.day_start(), "router")
    net_month = await ctx.period_totals(ctx.month_start(), "router")

    esp_live = next((s for s in ctx.live.values() if s.kind == "esp32"), None)
    host_live = next((s for s in ctx.live.values() if s.kind == "host"), None)

    speed, _ = _pick_speed(ctx)
    devices = await _device_rows(ctx)

    last_sample_age = now - ctx.latest_esp32_ts if ctx.latest_esp32_ts else None
    errors: list[str] = []
    if ctx.last_error:
        errors.append(ctx.last_error)
    if health_esp.get("last_error"):
        errors.append(str(health_esp["last_error"]))

    return {
        "now": _human_ts(now),
        "system": {
            "online": last_sample_age is not None and last_sample_age < 30,
            "backend_uptime_s": int(now - ctx.started_at),
        },
        "wifi": {
            "ssid": wifi.get("ssid"),
            "esp_ip": wifi.get("ip"),
            "router_ip": wifi.get("gateway"),
            "rssi_dbm": wifi.get("rssi"),
            "monitoring": "active" if esp else "waiting for ESP32",
        },
        "network": {
            "available": net_available,
            "reason": ctx.router_detail or "router does not expose usable counters",
            "total": net_total, "today": net_today, "month": net_month,
        },
        "esp32": {
            "available": bool(esp_live and esp_live.available),
            "total_rx": esp_live.rx_total if esp_live else None,
            "total_tx": esp_live.tx_total if esp_live else None,
        },
        "host": {
            "available": bool(host_live and host_live.available),
            "total_rx": host_live.rx_total if host_live else None,
            "total_tx": host_live.tx_total if host_live else None,
        },
        "speed": speed,
        "devices": devices,
        "health": {
            "esp32_uptime_s": esp.get("uptime_s"),
            "router": "reachable" if ctx.router_available else (ctx.router_detail or "Unavailable"),
            "backend": "online",
            "last_collection": _human_ts(ctx.latest_esp32_ts) or None,
            "errors": errors,
        },
    }
