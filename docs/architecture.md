# Architecture and measurement limits

## 1. The physical reality

An ESP32 joined to a Wi-Fi network as a client can receive and transmit its own
traffic. It cannot see the internet traffic of other clients:

- Wi-Fi is a shared medium, but every unicast frame between the AP and another
  station is encrypted with a key the ESP32 does not have.
- Even in promiscuous mode the ESP32 only captures frames on its own channel,
  and captures of other stations are undecryptable ciphertext.
- The 802.11 headers it can see are frame counts, not internet data consumption;
  retransmissions, aggregation and management frames make them a poor proxy.
- The router/ONT is the only device in this network that forwards every packet,
  so it is the only place where true network-wide accounting is possible.

Therefore this project separates three measurement scopes and never mixes them:

| Scope | Source | What it means |
|---|---|---|
| Network-wide | Router WAN counters (UPnP IGD / SNMP / OpenWrt / vendor API) | All internet traffic through the gateway |
| ESP32 | lwIP IP-layer byte counters inside the firmware | Internet traffic of the monitor node |
| This computer | `/proc/net/dev` on the backend host | Internet traffic of that computer |

Values from different scopes are **never summed**. Summing the router WAN
counter with a host counter would double-count the host's traffic (it already
passes through the router).

## 2. Data flow

1. **ESP32 → backend**: every 1–5 s (configurable, default 2 s) the firmware
   POSTs JSON to `/api/esp32/sample` with:
   - cumulative `rx_bytes` / `tx_bytes` for its Wi-Fi interface,
   - Wi-Fi link data (SSID, IP, gateway, RSSI, DNS),
   - the ARP-discovered device list,
   - health data (uptime, heap, reset reason, backend errors).
2. **Router → backend**: the backend polls UPnP IGD WAN counters every 5 s.
3. **Host → backend**: the backend reads `/proc/net/dev` every 2 s.
4. The backend converts cumulative counters to deltas, stores them, and pushes
   the live state to dashboards over WebSocket.
5. The Telegram bot reads the same state on demand when a command arrives.

## 3. Counter accounting

All byte counters are **cumulative since the source booted**. The backend keeps
the last reading per source and computes:

```
delta = current - previous            when current >= previous
delta = current                       when current < previous  (counter reset)
```

A reset happens when the ESP32 reboots or the host interface re-initialises. The
firmware additionally reports its `uptime_s`; a decrease forces a reset even if
the counter value happened to be larger. Deltas are accumulated into 5-minute
buckets (`usage_buckets`), so history survives restarts and long-term storage
stays small.

First sample after a restart is a baseline (delta 0) unless a reset is detected,
in which case the post-reboot bytes are counted. No packet is counted twice:
each source is independent and each reading is only used once.

## 4. Per-device usage

Per-device byte counters require the router to expose per-client statistics
(firewall/NAT accounting, `nftables`/`iptables` counters, OpenWrt `wrtbwmon`,
SNMP per-port counters, or a flow export such as NetFlow/sFlow/IPFIX). Consumer
ONT/Archer-class routers generally do not.

This deployment therefore:

- discovers devices for real (ARP scan of the subnet from the ESP32),
- stores MAC, IP, first/last seen and online state,
- keeps a session history per device,
- marks per-device usage `Unavailable` rather than showing zero.

MAC addresses may be randomized by phones; the dashboard flags locally
administered MACs. A device that rotates its MAC appears as a new entry – that
is a property of the client, not a bug in the monitor.

## 5. Storage model

SQLite (WAL):

- `sources` – router / ESP32 / host counter sources
- `counter_samples` – raw cumulative readings (pruned after 7 days)
- `usage_buckets` – 5-minute accumulated deltas (long-term history)
- `devices`, `device_sessions` – device registry and presence history
- `settings` – limits and notification options
- `alerts` – crossed thresholds, delivery state
- `esp32_health` – last telemetry payloads

## 6. Alerts

Thresholds 50/75/90/100 % are evaluated for daily and monthly limits. Limits
apply to the network-wide source only; if no router counters are available the
API reports `evaluable: false` instead of applying the limit to a smaller scope.
Alerts are de-duplicated per period and threshold and can be delivered through
Telegram.

## 7. Why not promiscuous mode?

The spec explicitly warns about this. For completeness: promiscuous capture on
an ESP32 would produce encrypted 802.11 frames of other stations, at best giving
frame sizes including retries and management traffic. That is neither upload/
download internet usage nor attributable to devices. It is not implemented and
not presented as monitoring.

## 8. Paths to true network-wide metering

See [router-setup.md](router-setup.md). In short, the gateway must expose
counters:

1. SNMP (IF-MIB `ifHCInOctets`/`ifHCOutOctets`) – best if enabled.
2. UPnP IGD WAN counters – implemented and auto-detected.
3. OpenWrt with `luci-app-statistics` / `nlbwmon` – best for per-device data.
4. Authenticated vendor API scraping (this ONT requires login).
5. A gateway the ESP32 itself runs: all clients connect to the ESP32 NAT AP and
   its IP-layer hooks see everything – but throughput is limited to roughly
   10–20 Mbps and it only covers devices on that SSID.
6. Managed switch with port mirroring + a Linux collector (full per-device data,
   needs hardware).
