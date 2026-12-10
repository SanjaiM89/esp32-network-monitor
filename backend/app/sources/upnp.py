"""UPnP IGD router integration.

Reads the standard WANCommonInterfaceConfig counters
(GetTotalBytesSent / GetTotalBytesReceived) which are the router's own
cumulative WAN byte counters. No credentials are needed when the router
exposes UPnP IGD.

The IGD address is discovered with SSDP when it is not configured or when
the configured address stops responding (DHCP reassigns router addresses).
"""
from __future__ import annotations

import asyncio
import socket
import xml.etree.ElementTree as ET
from urllib.parse import urlparse

import httpx

from ..db import ensure_source
from ..state import AppContext

IFC_SERVICE = "urn:schemas-upnp-org:service:WANCommonInterfaceConfig:1"
IGD_SEARCH_TARGET = "urn:schemas-upnp-org:device:InternetGatewayDevice:1"

SOAP_TEMPLATE = """<?xml version="1.0"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
 s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
 <s:Body><u:{action} xmlns:u="{service}"></u:{action}></s:Body>
</s:Envelope>"""


def parse_ssdp_location(response: str) -> str | None:
    """Extract the normalized http://host:port base from an SSDP response."""
    location = None
    for line in response.splitlines():
        if line.lower().startswith("location:"):
            location = line.split(":", 1)[1].strip()
    if not location:
        return None
    u = urlparse(location)
    if not u.hostname:
        return None
    return f"{u.scheme or 'http'}://{u.hostname}:{u.port or 80}"


def ssdp_discover(timeout: float = 3.0) -> str | None:
    msg = (
        "M-SEARCH * HTTP/1.1\r\n"
        "HOST: 239.255.255.250:1900\r\n"
        'MAN: "ssdp:discover"\r\n'
        "MX: 2\r\n"
        f"ST: {IGD_SEARCH_TARGET}\r\n\r\n"
    ).encode()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    sock.settimeout(timeout)
    try:
        sock.sendto(msg, ("239.255.255.250", 1900))
        while True:
            data, _addr = sock.recvfrom(4096)
            base = parse_ssdp_location(data.decode(errors="replace"))
            if base:
                return base
    except (socket.timeout, OSError):
        return None
    finally:
        sock.close()


class UpnpRouterSource:
    def __init__(self, ctx: AppContext, igd_base: str) -> None:
        self.ctx = ctx
        self.base = igd_base.rstrip("/")
        self.client = httpx.AsyncClient(timeout=4.0)
        self.source_id: int | None = None
        self.name = ctx.settings.router_name
        self.info: dict = {}
        self.failures = 0
        self.last_discovery = 0.0

    async def close(self) -> None:
        await self.client.aclose()

    async def _igd_xml(self, base: str) -> str:
        r = await self.client.get(f"{base}/igd.xml")
        r.raise_for_status()
        return r.text

    async def discover_identity(self) -> None:
        text = None
        if self.base:
            try:
                text = await self._igd_xml(self.base)
            except Exception:  # noqa: BLE001 - address may have changed
                text = None
        if text is None:
            # Configured address missing or stale (DHCP): rediscover with SSDP.
            found = await asyncio.to_thread(ssdp_discover)
            if found:
                try:
                    text = await self._igd_xml(found)
                    self.base = found
                except Exception:  # noqa: BLE001
                    text = None
        try:
            if text is None:
                raise RuntimeError(f"IGD not reachable at {self.base or 'any address'}")
            root = ET.fromstring(text)
            ns = {"d": "urn:schemas-upnp-org:device-1-0"}
            self.info = {
                "friendly_name": _findtext(root, ".//d:friendlyName", ns),
                "manufacturer": _findtext(root, ".//d:manufacturer", ns),
                "model": _findtext(root, ".//d:modelName", ns),
                "model_number": _findtext(root, ".//d:modelNumber", ns),
                "url": self.base,
            }
            if self.info.get("model"):
                self.name = f"{self.info['manufacturer'] or 'Router'} {self.info['model']}".strip()
        except Exception as exc:  # noqa: BLE001 - best effort identity
            self.info = {"url": self.base, "error": str(exc)}
        self.ctx.latest_router_info = self.info
        if self.base and self.source_id is None:
            self.source_id = await ensure_source(
                self.ctx.db, "router", self.base, self.name or "Router")

    async def _call(self, action: str) -> dict[str, str]:
        body = SOAP_TEMPLATE.format(action=action, service=IFC_SERVICE)
        r = await self.client.post(
            f"{self.base}/ifc",
            content=body.encode(),
            headers={
                "Content-Type": 'text/xml; charset="utf-8"',
                "SOAPACTION": f'"{IFC_SERVICE}#{action}"',
            },
        )
        r.raise_for_status()
        root = ET.fromstring(r.text)
        out: dict[str, str] = {}
        for el in root.iter():
            tag = el.tag.split("}")[-1]
            if el.text and el.text.strip() and tag.endswith(("Sent", "Received", "Status", "Type", "BitRate")):
                out[tag] = el.text.strip()
        return out

    async def poll(self) -> None:
        if self.source_id is None:
            now = asyncio.get_running_loop().time()
            if now - self.last_discovery < 30:
                return
            self.last_discovery = now
            await self.discover_identity()
        if self.source_id is None:
            return
        try:
            link = await self._call("GetCommonLinkProperties")
            sent = await self._call("GetTotalBytesSent")
            recv = await self._call("GetTotalBytesReceived")
            self.failures = 0
            rx = int(recv.get("NewTotalBytesReceived", "0"))
            tx = int(sent.get("NewTotalBytesSent", "0"))
            status = link.get("NewPhysicalLinkStatus", "Unknown")
            if status.lower() == "up" or rx or tx:
                await self.ctx.record_counters(
                    self.source_id, "router", self.name, rx, tx,
                    available=True,
                    detail=f"UPnP IGD WAN counters (link {status})")
                self.ctx.router_available = True
                self.ctx.router_detail = ""
            else:
                self.ctx.mark_source_unavailable(
                    self.source_id, "router", self.name,
                    f"UPnP reachable but WAN link is {status} and counters read 0")
                self.ctx.router_available = False
                self.ctx.router_detail = f"WAN link {status}; no usable counters"
        except Exception as exc:  # noqa: BLE001 - network source
            self.failures += 1
            self.ctx.mark_source_unavailable(
                self.source_id, "router", self.name or "Router",
                f"UPnP query failed: {exc}")
            self.ctx.router_available = False
            self.ctx.router_detail = f"UPnP query failed: {exc}"
            self.ctx.last_error = f"router: {exc}"

    async def run(self) -> None:
        await self.discover_identity()
        while True:
            await self.poll()
            await asyncio.sleep(5)


def _findtext(root: ET.Element, path: str, ns: dict) -> str | None:
    el = root.find(path, ns)
    return el.text.strip() if el is not None and el.text else None
