"""SQLite storage layer (aiosqlite)."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import aiosqlite

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,               -- router | esp32 | host
    identifier TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    created_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS counter_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id INTEGER NOT NULL REFERENCES sources(id),
    ts REAL NOT NULL,
    rx_bytes INTEGER NOT NULL,
    tx_bytes INTEGER NOT NULL,
    boot_marker TEXT,
    meta TEXT
);
CREATE INDEX IF NOT EXISTS idx_samples_source_ts ON counter_samples(source_id, ts);

CREATE TABLE IF NOT EXISTS usage_buckets (
    source_id INTEGER NOT NULL REFERENCES sources(id),
    bucket_start INTEGER NOT NULL,    -- unix seconds, aligned
    rx_bytes INTEGER NOT NULL DEFAULT 0,
    tx_bytes INTEGER NOT NULL DEFAULT 0,
    samples INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (source_id, bucket_start)
);

CREATE TABLE IF NOT EXISTS devices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mac TEXT NOT NULL UNIQUE,
    ip TEXT,
    name TEXT,
    vendor TEXT,
    is_randomized INTEGER NOT NULL DEFAULT 0,
    first_seen REAL NOT NULL,
    last_seen REAL NOT NULL,
    online INTEGER NOT NULL DEFAULT 0,
    usage_available INTEGER NOT NULL DEFAULT 0,
    rx_bytes INTEGER NOT NULL DEFAULT 0,
    tx_bytes INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS device_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id INTEGER NOT NULL REFERENCES devices(id),
    ip TEXT,
    started_at REAL NOT NULL,
    ended_at REAL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts REAL NOT NULL,
    scope TEXT NOT NULL,             -- network | device | esp32
    target TEXT,
    threshold INTEGER NOT NULL,
    period TEXT NOT NULL,            -- daily | monthly
    message TEXT NOT NULL,
    delivered INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS esp32_health (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL,
    ts REAL NOT NULL,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_health_device_ts ON esp32_health(device_id, ts);
"""


async def connect(db_path: str) -> aiosqlite.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    await db.executescript(SCHEMA)
    await db.commit()
    return db


async def ensure_source(db: aiosqlite.Connection, kind: str, identifier: str, name: str) -> int:
    row = await (await db.execute(
        "SELECT id FROM sources WHERE identifier = ?", (identifier,))).fetchone()
    if row:
        return int(row["id"])
    cur = await db.execute(
        "INSERT INTO sources(kind, identifier, name, created_at) VALUES (?, ?, ?, ?)",
        (kind, identifier, name, time.time()))
    await db.commit()
    return int(cur.lastrowid)


async def get_setting(db: aiosqlite.Connection, key: str, default: str | None = None) -> str | None:
    row = await (await db.execute(
        "SELECT value FROM settings WHERE key = ?", (key,))).fetchone()
    return row["value"] if row else default


async def set_setting(db: aiosqlite.Connection, key: str, value: Any) -> None:
    if not isinstance(value, str):
        value = json.dumps(value)
    await db.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value", (key, value))
    await db.commit()
