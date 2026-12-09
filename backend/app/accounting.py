"""Pure accounting helpers: counter deltas, reset handling, rates, thresholds.

These functions carry the correctness-critical logic and are unit tested.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

THRESHOLDS: tuple[int, ...] = (50, 75, 90, 100)


@dataclass(frozen=True)
class CounterDelta:
    rx: int
    tx: int
    reset: bool


def compute_delta(
    prev_rx: int | None,
    prev_tx: int | None,
    cur_rx: int,
    cur_tx: int,
) -> CounterDelta:
    """Delta between two cumulative counter readings.

    Cumulative counters restart at zero when the device reboots, so a
    decrease is treated as a counter reset: the new reading is the delta
    accumulated since the reboot. The first reading is only a baseline.
    """
    if prev_rx is None or prev_tx is None:
        return CounterDelta(0, 0, False)
    rx_reset = cur_rx < prev_rx
    tx_reset = cur_tx < prev_tx
    rx = cur_rx if rx_reset else cur_rx - prev_rx
    tx = cur_tx if tx_reset else cur_tx - prev_tx
    return CounterDelta(rx, tx, rx_reset or tx_reset)


def rate_bps(prev_bytes: int, cur_bytes: int, prev_ts: float, cur_ts: float) -> float:
    """Bits per second between two cumulative readings."""
    dt = cur_ts - prev_ts
    if dt <= 0:
        return 0.0
    delta = cur_bytes - prev_bytes if cur_bytes >= prev_bytes else cur_bytes
    return max(delta, 0) * 8.0 / dt


def bucket_start(ts: float, bucket_seconds: int) -> int:
    return int(ts) // bucket_seconds * bucket_seconds


def percent(used: float, limit: float) -> float:
    if limit <= 0:
        return 0.0
    return used / limit * 100.0


def crossed_thresholds(
    previous_percent: float,
    current_percent: float,
    thresholds: Iterable[int] = THRESHOLDS,
) -> list[int]:
    """Thresholds newly crossed moving from previous to current percent."""
    return [
        t for t in thresholds
        if previous_percent < t <= current_percent
    ]


def is_randomized_mac(mac: str) -> bool:
    """True when the locally-administered bit is set (private/random MAC)."""
    try:
        first = int(mac.split(":")[0], 16)
    except (ValueError, IndexError):
        return False
    return bool(first & 0x02)


def human_bytes(value: float) -> str:
    units = ["B", "KB", "MB", "GB", "TB"]
    v = float(value)
    for unit in units:
        if abs(v) < 1000.0 or unit == units[-1]:
            if unit == "B":
                return f"{int(v)} {unit}"
            return f"{v:.2f} {unit}"
        v /= 1000.0
    return f"{v:.2f} TB"


def human_mbps(bps: float) -> str:
    return f"{bps / 1e6:.2f} Mbps"
