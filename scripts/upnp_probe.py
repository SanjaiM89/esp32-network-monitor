#!/usr/bin/env python3
"""Probe a UPnP IGD for WAN byte counters.

Usage: python3 scripts/upnp_probe.py http://192.168.1.7:1900
"""
import sys
import urllib.request
import xml.etree.ElementTree as ET

IFC = "urn:schemas-upnp-org:service:WANCommonInterfaceConfig:1"
IPC = "urn:schemas-upnp-org:service:WANIPConnection:1"

SOAP = """<?xml version="1.0"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/"
 s:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/">
 <s:Body><u:{action} xmlns:u="{service}"></u:{action}></s:Body>
</s:Envelope>"""


def call(base: str, control: str, service: str, action: str) -> dict:
    body = SOAP.format(action=action, service=service)
    req = urllib.request.Request(
        f"{base}/{control}", data=body.encode(),
        headers={"Content-Type": 'text/xml; charset="utf-8"',
                 "SOAPACTION": f'"{service}#{action}"'},
        method="POST")
    with urllib.request.urlopen(req, timeout=5) as resp:
        root = ET.fromstring(resp.read().decode())
    out = {}
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if el.text and el.text.strip() and tag not in ("Envelope", "Body", f"{action}Response"):
            out[tag] = el.text.strip()
    return out


def main() -> int:
    base = (sys.argv[1] if len(sys.argv) > 1 else "http://192.168.1.7:1900").rstrip("/")
    print(f"IGD: {base}")
    checks = [
        ("ifc", IFC, "GetCommonLinkProperties"),
        ("ifc", IFC, "GetTotalBytesSent"),
        ("ifc", IFC, "GetTotalBytesReceived"),
        ("ipc", IPC, "GetExternalIPAddress"),
        ("ipc", IPC, "GetStatusInfo"),
    ]
    for control, service, action in checks:
        try:
            print(f"{action}: {call(base, control, service, action)}")
        except Exception as exc:  # noqa: BLE001
            print(f"{action}: ERROR {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
