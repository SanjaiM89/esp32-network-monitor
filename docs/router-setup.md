# Router configuration and network-wide metering

## What this network actually looks like

Probed during installation:

| Device | Address | Findings |
|---|---|---|
| ONT (fiber modem, the gateway) | `192.168.1.1` | Boa web server (login page), SSH (dropbear), TR-069 port 7547. No SNMP response with public/private/admin/snmp communities. |
| TP-Link Archer C20 | `192.168.1.7` | UPnP IGD reachable. Reports WAN link **Down** and all WAN byte counters **0** – it is operating as an access point/switch behind the ONT, not as the router. |
| This computer | `192.168.1.140` | Wi-Fi client of `MyNetwork` (2.4 GHz, channel 11). |
| ESP32 | DHCP | Client of the same SSID. |

Because the Archer is not routing, its UPnP WAN counters cannot represent
internet usage. The ONT forwards all traffic, so its WAN counters are the only
true network-wide source – and they are not exposed in a machine-readable way
without logging into its web UI.

## The three ways to get network-wide counters

### A. The ONT exposes counters (best if available)

1. Log in to `http://192.168.1.1` with the ONT administrator credentials
   (often printed on the ONT label; the ISP may have changed them).
2. Look for *Status / WAN / Statistics / Traffic* pages showing **received and
   sent bytes** for the WAN interface.
3. If such a page exists, the backend needs an authenticated scraper for it.
   Provide the credentials and the page URL/HTML and it can be added as a
   router source (`backend/app/sources/`). Nothing is guessed: values are only
   shown once the ONT really returns them.
4. If the ONT supports **SNMP**, enable it and set a community string. Then
   `ifHCInOctets`/`ifHCOutOctets` (IF-MIB) on the WAN interface give exact
   counters that a SNMP source can poll.

### B. The Archer routes (not the case today)

If the Archer C20 becomes the gateway (WAN port connected to the ONT, ONT in
bridge mode):

1. Enable **UPnP** in the Archer admin UI
   (*System Tools → Administration* or *NAT Forwarding → UPnP* depending on
   firmware).
2. Set `ROUTER_UPNP_URL=http://<archer-ip>:1900` in `.env`. If the router gets a
   new DHCP address, the backend rediscovers it with SSDP automatically.
3. The backend automatically reads `GetTotalBytesSent/Received` from
   `WANCommonInterfaceConfig`.

Verify quickly:

```bash
python3 scripts/upnp_probe.py http://192.168.1.7:1900
```

Even then, the Archer does not expose per-device counters.

### C. Add a metering-capable device

| Option | Per-device data | Cost | Notes |
|---|---|---|---|
| OpenWrt router as gateway | Yes (`nlbwmon`, firewall counters) | Router hardware | Best long-term. Needs an OpenWrt source adapter in the backend. |
| Managed switch with port mirroring + Linux collector | Yes (ntopng, nProbe) | Switch + PC | Full flow-level detail. |
| ESP32 as NAT gateway for a separate SSID | Yes (IP-layer counters per packet) | ESP32 only | All traffic of clients on that SSID passes through the ESP32; throughput is limited (~10–20 Mbps) and clients must join that SSID. |
| Router with SNMP | Interface totals | Router support | Exact network-wide totals, no per-device split. |

The ESP32 cannot decrypt other stations' Wi-Fi traffic; promiscuous mode does
not provide per-device internet usage. See [architecture.md](architecture.md).

## Per-device usage limits

Individual device limits need per-device byte counters. Neither the ONT nor
the Archer exposes them, so the *Devices* page shows device identity, IP, MAC,
presence and history, and marks usage `Unavailable`. The backend already stores
the fields and evaluates device limits when a source provides
`usage_available = 1`; no fake zeros are displayed.

## Optional: TP-Link DHCP client names

The TP-Link web API is an encrypted vendor protocol (RSA/AES "encryptor"
scheme), so this project does not reimplement it. `scripts/tplink_sync.mjs`
drives the official web UI with Playwright and pushes the DHCP client names
into the backend's device registry:

```bash
npm install playwright && npx playwright install chromium
node scripts/tplink_sync.mjs          # fills only unnamed devices
node scripts/tplink_sync.mjs --force  # overwrite existing names
```

It needs `TPLINK_URL` and `TPLINK_PASSWORD` in `.env`. This only enriches device
names – it does not add traffic counters.

## Recommended next step for this network

1. Ask the ISP / check the ONT label for the admin login.
2. Look for WAN byte counters in the ONT UI or an SNMP option.
3. If neither exists, put an OpenWrt-capable router in front (ONT in bridge
   mode) – that unlocks both network-wide totals and per-device accounting.

Until then the system honestly meters what it can: the ESP32 itself and the
backend host, plus real device discovery.
