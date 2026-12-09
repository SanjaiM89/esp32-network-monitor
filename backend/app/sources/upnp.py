"""UPnP IGD router integration.

Reads the standard WANCommonInterfaceConfig counters
(GetTotalBytesSent / GetTotalBytesReceived) which are the router's own
cumulative WAN byte counters. No credentials are needed when the router
exposes UPnP IGD.
"""
from __future__ import annotations

import asyncio
import xml.etree.ElementTree as ET

import httpx

from ..db import ensure_source
from ..state import AppContext

IFC_SERVICE = "urn:schemas-upnp-org:service:WANCommonInterfaceConfig:1"

SOAP_TEMPLATE = """<?xml version="1.0"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
 s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
 <s:Body><u:{action} xmlns:u="{service}"></u:{action}></s:Body>
</s:Envelope>"""


class UpnpRouterSource:
    def __init__(self, ctx: AppContext, igd_base: str) -> None:
        self.ctx = ctx
        self.base = igd_base.rstrip("/")
        self.client = httpx.AsyncClient(timeout=4.0)
        self.source_id: int | None = None
        self.name = ctx.settings.router_name
        self.info: dict = {}
        self.failures = 0

    async def close(self) -> None:
        await self.client.aclose()

    async def discover_identity(self) -> None:
        try:
            r = await self.client.get(f"{self.base}/igd.xml")
            r.raise_for_status()
            root = ET.fromstring(r.text)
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
            await self.discover_identity()
        assert self.source_id is not None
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
