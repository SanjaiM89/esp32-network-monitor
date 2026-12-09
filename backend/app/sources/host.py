"""Host network interface counters (exact, from /proc/net/dev).

This measures only the computer running the backend; it is labelled as such
and never presented as network-wide usage.
"""
from __future__ import annotations

import asyncio
import subprocess

from ..db import ensure_source
from ..state import AppContext


def _default_interface() -> str:
    try:
        out = subprocess.check_output(
            ["ip", "route", "show", "default"], text=True, timeout=3)
        parts = out.split()
        if "dev" in parts:
            return parts[parts.index("dev") + 1]
    except Exception:  # noqa: BLE001
        pass
    return ""


def _read_counters(iface: str) -> tuple[int, int] | None:
    try:
        with open("/proc/net/dev", encoding="utf-8") as fh:
            for line in fh:
                if ":" not in line:
                    continue
                name, data = line.split(":", 1)
                if name.strip() != iface:
                    continue
                fields = data.split()
                # rx: bytes packets ... ; tx starts at index 8
                return int(fields[0]), int(fields[8])
    except OSError:
        return None
    return None


class HostInterfaceSource:
    def __init__(self, ctx: AppContext, iface: str) -> None:
        self.ctx = ctx
        self.iface = iface
        self.source_id: int | None = None
        self.name = f"This computer ({iface})"

    async def run(self) -> None:
        if not self.iface:
            self.iface = _default_interface()
            self.name = f"This computer ({self.iface or 'unknown'})"
        if not self.iface:
            return
        self.source_id = await ensure_source(
            self.ctx.db, "host", f"host:{self.iface}", self.name)
        self.ctx.host_iface = self.iface
        while True:
            reading = await asyncio.to_thread(_read_counters, self.iface)
            if reading is None:
                self.ctx.mark_source_unavailable(
                    self.source_id, "host", self.name,
                    f"interface {self.iface} not readable")
            else:
                rx, tx = reading
                await self.ctx.record_counters(
                    self.source_id, "host", self.name, rx, tx,
                    available=True,
                    detail=f"/proc/net/dev counters for {self.iface}")
            await asyncio.sleep(2)
