"""Shared runtime state: live counters, device registry, websocket hub."""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import aiosqlite

from .accounting import CounterDelta, bucket_start, compute_delta, rate_bps
from .config import Settings


@dataclass
class LiveSource:
    source_id: int
    kind: str
    name: str
    rx_total: int = 0
    tx_total: int = 0
    rx_bps: float = 0.0
    tx_bps: float = 0.0
    ts: float = 0.0
    available: bool = False
    detail: str = ""
    last_rx: int | None = None
    last_tx: int | None = None
    last_ts: float | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "source_id": self.source_id,
            "kind": self.kind,
            "name": self.name,
            "rx_total": self.rx_total,
            "tx_total": self.tx_total,
            "rx_bps": self.rx_bps,
            "tx_bps": self.tx_bps,
            "ts": self.ts,
            "available": self.available,
            "detail": self.detail,
        }


class Hub:
    """Broadcasts JSON events to connected dashboard websockets."""

    def __init__(self) -> None:
        self._clients: set[Any] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: Any) -> None:
        async with self._lock:
            self._clients.add(ws)

    async def disconnect(self, ws: Any) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast(self, event: dict[str, Any]) -> None:
        payload = json.dumps(event, default=str)
        async with self._lock:
            clients = list(self._clients)
        for ws in clients:
            try:
                await ws.send_text(payload)
            except Exception:
                await self.disconnect(ws)


def _local_day_start(now: float | None = None) -> float:
    dt = datetime.fromtimestamp(now or time.time())
    start = dt.replace(hour=0, minute=0, second=0, microsecond=0)
    return start.timestamp()


def _local_month_start(now: float | None = None) -> float:
    dt = datetime.fromtimestamp(now or time.time())
    start = dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return start.timestamp()


class AppContext:
    def __init__(self, db: aiosqlite.Connection, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.hub = Hub()
        self.started_at = time.time()
        self.live: dict[int, LiveSource] = {}
        self.latest_esp32: dict[str, Any] | None = None
        self.latest_esp32_ts: float = 0.0
        self.latest_router_info: dict[str, Any] | None = None
        self.router_available: bool = False
        self.router_detail: str = "not configured"
        self.host_iface: str = ""
        self.last_error: str = ""
        self.lock = asyncio.Lock()

    # ------------------------------------------------------------------ live
    async def record_counters(
        self,
        source_id: int,
        kind: str,
        name: str,
        rx: int,
        tx: int,
        ts: float | None = None,
        available: bool = True,
        detail: str = "",
        force_reset: bool = False,
        meta: str | None = None,
    ) -> CounterDelta:
        """Persist a cumulative reading, compute deltas and live speeds."""
        ts = ts or time.time()
        row = await (await self.db.execute(
            "SELECT rx_bytes, tx_bytes, ts FROM counter_samples "
            "WHERE source_id = ? ORDER BY ts DESC LIMIT 1", (source_id,))).fetchone()

        prev_rx = int(row["rx_bytes"]) if row else None
        prev_tx = int(row["tx_bytes"]) if row else None
        prev_ts = float(row["ts"]) if row else None

        if force_reset and prev_rx is not None:
            delta = CounterDelta(rx, tx, True)
        else:
            delta = compute_delta(prev_rx, prev_tx, rx, tx)

        await self.db.execute(
            "INSERT INTO counter_samples(source_id, ts, rx_bytes, tx_bytes, meta) "
            "VALUES (?, ?, ?, ?, ?)", (source_id, ts, rx, tx, meta))
        if delta.rx or delta.tx:
            bs = bucket_start(ts, self.settings.bucket_seconds)
            await self.db.execute(
                "INSERT INTO usage_buckets(source_id, bucket_start, rx_bytes, tx_bytes, samples) "
                "VALUES (?, ?, ?, ?, 1) ON CONFLICT(source_id, bucket_start) DO UPDATE SET "
                "rx_bytes = rx_bytes + excluded.rx_bytes, "
                "tx_bytes = tx_bytes + excluded.tx_bytes, "
                "samples = samples + 1",
                (source_id, bs, delta.rx, delta.tx))
        await self.db.commit()

        src = self.live.get(source_id)
        if src is None:
            src = LiveSource(source_id=source_id, kind=kind, name=name)
            self.live[source_id] = src
        src.name = name
        src.available = available
        src.detail = detail
        src.rx_total = rx
        src.tx_total = tx
        src.ts = ts
        if prev_rx is not None and prev_ts is not None and not delta.reset:
            src.rx_bps = rate_bps(prev_rx, rx, prev_ts, ts)
            src.tx_bps = rate_bps(prev_tx or 0, tx, prev_ts, ts)
        else:
            src.rx_bps = 0.0
            src.tx_bps = 0.0
        src.last_rx, src.last_tx, src.last_ts = rx, tx, ts
        return delta

    def mark_source_unavailable(self, source_id: int, kind: str, name: str,
                                detail: str) -> None:
        src = self.live.get(source_id)
        if src is None:
            src = LiveSource(source_id=source_id, kind=kind, name=name)
            self.live[source_id] = src
        src.available = False
        src.detail = detail
        src.rx_bps = 0.0
        src.tx_bps = 0.0

    # --------------------------------------------------------------- devices
    async def update_devices(self, records: list[dict[str, Any]], now: float | None = None) -> None:
        from .accounting import is_randomized_mac

        now = now or time.time()
        for rec in records:
            mac = str(rec.get("mac", "")).lower().strip()
            if not mac:
                continue
            ip = rec.get("ip")
            try:
                age = max(0.0, float(rec.get("last_seen_s") or 0))
            except (TypeError, ValueError):
                age = 0.0
            seen_at = now - age
            is_recent = (now - seen_at) < 180
            row = await (await self.db.execute(
                "SELECT id, online, ip FROM devices WHERE mac = ?", (mac,))).fetchone()
            if row:
                was_online = bool(row["online"])
                await self.db.execute(
                    "UPDATE devices SET ip = COALESCE(?, ip), last_seen = ?, online = ? WHERE id = ?",
                    (ip, seen_at, 1 if is_recent else 0, row["id"]))
                if is_recent and not was_online:
                    await self.db.execute(
                        "INSERT INTO device_sessions(device_id, ip, started_at) VALUES (?, ?, ?)",
                        (row["id"], ip, seen_at))
                elif not is_recent and was_online:
                    await self.db.execute(
                        "UPDATE device_sessions SET ended_at = ? "
                        "WHERE device_id = ? AND ended_at IS NULL", (now, row["id"]))
            else:
                cur = await self.db.execute(
                    "INSERT INTO devices(mac, ip, is_randomized, first_seen, last_seen, online) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (mac, ip, 1 if is_randomized_mac(mac) else 0, seen_at, seen_at,
                     1 if is_recent else 0))
                if is_recent:
                    await self.db.execute(
                        "INSERT INTO device_sessions(device_id, ip, started_at) VALUES (?, ?, ?)",
                        (cur.lastrowid, ip, seen_at))
        # Devices not seen recently go offline and their session is closed.
        stale = await (await self.db.execute(
            "SELECT id FROM devices WHERE online = 1 AND last_seen < ?",
            (now - 180,))).fetchall()
        for row in stale:
            await self.db.execute("UPDATE devices SET online = 0 WHERE id = ?", (row["id"],))
            await self.db.execute(
                "UPDATE device_sessions SET ended_at = ? "
                "WHERE device_id = ? AND ended_at IS NULL", (now, row["id"]))
        await self.db.commit()

    # --------------------------------------------------------------- summary
    async def source_period_sum(self, source_id: int, since: float) -> tuple[int, int]:
        row = await (await self.db.execute(
            "SELECT COALESCE(SUM(rx_bytes),0) AS rx, COALESCE(SUM(tx_bytes),0) AS tx "
            "FROM usage_buckets WHERE source_id = ? AND bucket_start >= ?",
            (source_id, since))).fetchone()
        return int(row["rx"]), int(row["tx"])

    async def period_totals(self, since: float, kind: str | None = None) -> dict[str, int]:
        sql = ("SELECT COALESCE(SUM(b.rx_bytes),0) AS rx, COALESCE(SUM(b.tx_bytes),0) AS tx "
               "FROM usage_buckets b JOIN sources s ON s.id = b.source_id "
               "WHERE b.bucket_start >= ?")
        args: list[Any] = [since]
        if kind:
            sql += " AND s.kind = ?"
            args.append(kind)
        row = await (await self.db.execute(sql, args)).fetchone()
        return {"rx": int(row["rx"]), "tx": int(row["tx"])}

    async def all_time_totals(self, kind: str | None = None) -> dict[str, int]:
        sql = ("SELECT COALESCE(SUM(b.rx_bytes),0) AS rx, COALESCE(SUM(b.tx_bytes),0) AS tx "
               "FROM usage_buckets b JOIN sources s ON s.id = b.source_id WHERE 1=1")
        args: list[Any] = []
        if kind:
            sql += " AND s.kind = ?"
            args.append(kind)
        row = await (await self.db.execute(sql, args)).fetchone()
        return {"rx": int(row["rx"]), "tx": int(row["tx"])}

    async def series(self, source_id: int | None, since: float) -> list[dict[str, Any]]:
        sql = ("SELECT b.bucket_start, SUM(b.rx_bytes) AS rx, SUM(b.tx_bytes) AS tx "
               "FROM usage_buckets b")
        args: list[Any] = []
        if source_id is not None:
            sql += " WHERE b.source_id = ? AND b.bucket_start >= ?"
            args = [source_id, since]
        else:
            sql += " WHERE b.bucket_start >= ?"
            args = [since]
        sql += " GROUP BY b.bucket_start ORDER BY b.bucket_start"
        rows = await (await self.db.execute(sql, args)).fetchall()
        return [{"t": int(r["bucket_start"]), "rx": int(r["rx"]), "tx": int(r["tx"])}
                for r in rows]

    async def prune(self) -> None:
        from .db import get_setting

        value = await get_setting(self.db, "retention_days")
        try:
            days = int(value) if value else self.settings.sample_retention_days
        except (TypeError, ValueError):
            days = self.settings.sample_retention_days
        cutoff = time.time() - max(1, days) * 86400
        await self.db.execute("DELETE FROM counter_samples WHERE ts < ?", (cutoff,))
        await self.db.execute("DELETE FROM esp32_health WHERE ts < ?", (cutoff,))
        await self.db.commit()

    def day_start(self) -> float:
        return _local_day_start()

    def month_start(self) -> float:
        return _local_month_start()
