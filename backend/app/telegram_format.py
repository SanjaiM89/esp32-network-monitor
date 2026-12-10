"""Telegram message formatting (HTML parse mode).

Pure functions so they can be unit tested without a Telegram connection.
Every value is either a real measurement or the literal string
"Unavailable" - no placeholders or invented numbers.
"""
from __future__ import annotations

from html import escape
from typing import Any

from .accounting import human_bytes

UNAVAILABLE = "Unavailable"


def _b(value: Any) -> str:
    return f"<b>{escape(str(value))}</b>"


def _bytes_pair(rx: int | float | None, tx: int | float | None) -> str:
    if rx is None or tx is None:
        return UNAVAILABLE
    from .accounting import human_bytes
    return f"⬇️ {human_bytes(rx)} / ⬆️ {human_bytes(tx)}"


def _speed_line(label: str, bps: float | None) -> str:
    if bps is None:
        return f"{label}: {UNAVAILABLE}"
    return f"{label}: {bps / 1e6:.2f} Mbps"


def format_start() -> str:
    return (
        "👋 <b>ESP32 Network Monitor</b>\n\n"
        "I report live status of your monitoring system on demand.\n\n"
        "<b>Commands</b>\n"
        "/status – full status report\n"
        "/devices – connected devices\n"
        "/usage – data consumption\n"
        "/speed – current speeds\n"
        "/history – last 7 days from stored history\n"
        "/help – this command list\n\n"
        "I only reply to commands – no automatic updates."
    )


def format_help() -> str:
    return (
        "📖 <b>Available commands</b>\n\n"
        "/status – network, usage, speed, devices and health\n"
        "/devices – currently connected devices\n"
        "/usage – overall data consumption\n"
        "/speed – current download/upload speed\n"
        "/history – last 7 days of stored usage\n"
        "/help – this message"
    )


def format_status(s: dict[str, Any]) -> str:
    wifi = s.get("wifi") or {}
    system = s.get("system") or {}
    net = s.get("network") or {}
    esp = s.get("esp32") or {}
    host = s.get("host") or {}
    speed = s.get("speed") or {}
    health = s.get("health") or {}
    devices = s.get("devices") or []

    lines: list[str] = ["📡 <b>NETWORK MONITOR STATUS</b>", ""]
    online = system.get("online", True)
    lines.append(f"{'🟢' if online else '🔴'} System: {'Online' if online else 'Offline'}")
    lines.append(f"📶 Wi-Fi: {_b(wifi.get('ssid') or UNAVAILABLE)}")
    lines.append(f"🌐 ESP32 IP: {_b(wifi.get('esp_ip') or UNAVAILABLE)}")
    lines.append(f"🛰 Router IP: {_b(wifi.get('router_ip') or UNAVAILABLE)}")
    rssi = wifi.get("rssi_dbm")
    lines.append(f"📡 Signal: {_b(f'{rssi} dBm') if rssi is not None else UNAVAILABLE}")
    lines.append("")

    lines.append("📊 <b>NETWORK-WIDE DATA USAGE</b>")
    if net.get("available"):
        total = net.get("total") or {}
        today = net.get("today") or {}
        month = net.get("month") or {}
        lines.append(f"⬇️ Downloaded: {_bytes_total(total.get('rx'))}")
        lines.append(f"⬆️ Uploaded: {_bytes_total(total.get('tx'))}")
        lines.append(f"📦 Combined: {_bytes_total(_sum(total))}")
        lines.append(f"📅 Today: {_bytes_pair(today.get('rx'), today.get('tx'))}")
        lines.append(f"🗓 Month: {_bytes_pair(month.get('rx'), month.get('tx'))}")
    else:
        lines.append(f"⚠️ {UNAVAILABLE}")
        lines.append(f"<i>{escape(net.get('reason') or 'no router counter source')}</i>")
    lines.append("")

    lines.append("🔌 <b>ESP32 MONITOR (own interface)</b>")
    lines.append(f"Measured total: {_bytes_pair(esp.get('total_rx'), esp.get('total_tx'))}")
    lines.append("")

    if host.get("available"):
        lines.append("💻 <b>THIS COMPUTER</b>")
        lines.append(f"Measured total: {_bytes_pair(host.get('total_rx'), host.get('total_tx'))}")
        lines.append("")

    lines.append("⚡ <b>LIVE SPEED</b>")
    lines.append(_speed_line("⬇️ Download", speed.get("rx_bps")))
    lines.append(_speed_line("⬆️ Upload", speed.get("tx_bps")))
    lines.append(f"🕒 Measured: {escape(str(speed.get('ts_human') or UNAVAILABLE))}")
    lines.append("")

    online_devices = [d for d in devices if d.get("online")]
    lines.append(f"📱 <b>CONNECTED DEVICES: {len(online_devices)}</b>")
    for idx, d in enumerate(online_devices[:10], start=1):
        name = d.get("name") or d.get("mac") or "unknown"
        lines.append(f"{idx}. {escape(str(name))}")
        lines.append(f"   IP: {escape(str(d.get('ip') or UNAVAILABLE))}")
        lines.append(f"   MAC: {escape(str(d.get('mac') or UNAVAILABLE))}")
        if d.get("usage_available"):
            lines.append(f"   Download: {_bytes_total(d.get('rx_bytes'))}")
            lines.append(f"   Upload: {_bytes_total(d.get('tx_bytes'))}")
        else:
            lines.append("   Usage: Unavailable (router has no per-device counters)")
        lines.append(f"   Status: {'🟢 Connected' if d.get('online') else '⚪ Offline'}")
    if len(online_devices) > 10:
        lines.append(f"… and {len(online_devices) - 10} more")
    lines.append("")

    lines.append("🩺 <b>NETWORK HEALTH</b>")
    lines.append(f"ESP32 uptime: {_uptime(health.get('esp32_uptime_s'))}")
    lines.append(f"Router: {escape(str(health.get('router') or UNAVAILABLE))}")
    lines.append(f"Backend: {escape(str(health.get('backend') or UNAVAILABLE))}")
    lines.append(f"Last collection: {escape(str(health.get('last_collection') or UNAVAILABLE))}")
    errors = health.get("errors") or []
    lines.append(f"Errors: {escape('; '.join(errors)) if errors else 'none'}")
    lines.append("")
    lines.append(f"🕒 Last updated: {escape(str(s.get('now') or UNAVAILABLE))}")
    return "\n".join(lines)


def format_devices(devices: list[dict[str, Any]]) -> str:
    if not devices:
        return "📱 No devices discovered yet."
    lines = [f"📱 <b>CONNECTED DEVICES ({len(devices)})</b>", ""]
    for d in devices[:25]:
        status = "🟢 online" if d.get("online") else "⚪ offline"
        lines.append(f"• {_b(d.get('name') or d.get('mac') or 'unknown')} – {status}")
        lines.append(f"  IP {escape(str(d.get('ip') or UNAVAILABLE))} · "
                     f"MAC {escape(str(d.get('mac') or UNAVAILABLE))}")
        if d.get("usage_available"):
            lines.append(f"  ⬇️ {_bytes_total(d.get('rx_bytes'))} · "
                         f"⬆️ {_bytes_total(d.get('tx_bytes'))}")
        else:
            lines.append("  Usage: Unavailable (no per-device counters)")
    if len(devices) > 25:
        lines.append(f"… and {len(devices) - 25} more")
    return "\n".join(lines)


def format_usage(s: dict[str, Any]) -> str:
    net = s.get("network") or {}
    esp = s.get("esp32") or {}
    host = s.get("host") or {}
    lines = ["📊 <b>DATA CONSUMPTION</b>", ""]
    lines.append("<b>Network-wide</b>")
    if net.get("available"):
        total = net.get("total") or {}
        today = net.get("today") or {}
        month = net.get("month") or {}
        lines.append(f"Total: {_bytes_pair(total.get('rx'), total.get('tx'))}")
        lines.append(f"Today: {_bytes_pair(today.get('rx'), today.get('tx'))}")
        lines.append(f"This month: {_bytes_pair(month.get('rx'), month.get('tx'))}")
    else:
        lines.append(f"{UNAVAILABLE} – {escape(str(net.get('reason') or ''))}")
    lines.append("")
    lines.append("<b>ESP32 monitor</b>")
    lines.append(f"Total: {_bytes_pair(esp.get('total_rx'), esp.get('total_tx'))}")
    if host.get("available"):
        lines.append("")
        lines.append("<b>This computer</b>")
        lines.append(f"Total: {_bytes_pair(host.get('total_rx'), host.get('total_tx'))}")
    lines.append("")
    lines.append(f"🕒 {escape(str(s.get('now') or ''))}")
    return "\n".join(lines)


def format_speed(s: dict[str, Any]) -> str:
    speed = s.get("speed") or {}
    lines = ["⚡ <b>LIVE NETWORK SPEED</b>", ""]
    lines.append(_speed_line("⬇️ Download", speed.get("rx_bps")))
    lines.append(_speed_line("⬆️ Upload", speed.get("tx_bps")))
    lines.append(f"Source: {escape(str(speed.get('source') or UNAVAILABLE))}")
    lines.append(f"🕒 {escape(str(speed.get('ts_human') or UNAVAILABLE))}")
    return "\n".join(lines)


def format_history(days: list[dict[str, Any]], scope: str) -> str:
    lines = ["🗓 <b>HISTORY – last 7 days</b>", f"<i>{escape(scope)}</i>", ""]
    if not days:
        lines.append("No usage recorded yet.")
    for d in days:
        lines.append(
            f"<b>{escape(str(d['day']))}</b>  "
            f"⬇️ {human_bytes(d['rx'])}  ⬆️ {human_bytes(d['tx'])}"
        )
    lines.append("")
    lines.append("Stored in SQLite on the backend – survives restarts.")
    return "\n".join(lines)


def _bytes_total(value: Any) -> str:
    if value is None:
        return UNAVAILABLE
    from .accounting import human_bytes
    return human_bytes(float(value))


def _sum(pair: dict[str, Any]) -> int | None:
    if pair.get("rx") is None or pair.get("tx") is None:
        return None
    return int(pair["rx"]) + int(pair["tx"])


def _uptime(seconds: Any) -> str:
    if seconds is None:
        return UNAVAILABLE
    seconds = int(seconds)
    d, rem = divmod(seconds, 86400)
    h, rem = divmod(rem, 3600)
    m, s = divmod(rem, 60)
    if d:
        return f"{d}d {h}h {m}m"
    if h:
        return f"{h}h {m}m"
    return f"{m}m {s}s"
