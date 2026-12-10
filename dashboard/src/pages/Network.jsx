import React, { useEffect, useState } from "react";
import { Badge, Section, Skeleton, SourceGrid } from "../components.jsx";
import { api, fmtDbm } from "../api.js";

export default function Network({ tick }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/api/network")
      .then(setData)
      .catch((e) => setError(String(e.message || e)));
  }, [tick]);

  if (error) return <div className="page"><div className="error-box">{error}</div></div>;
  if (!data) {
    return (
      <div className="page">
        <div className="info-grid">
          {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="sk-card" />)}
        </div>
      </div>
    );
  }

  const wifi = data.wifi || {};
  const esp = data.esp32 || {};
  const health = esp.health || {};
  const router = data.router || {};

  return (
    <div className="page">
      <div className="info-grid">
        <Section title="Wi-Fi link">
          <dl className="kv">
            <dt>SSID</dt><dd>{wifi.ssid || "Unavailable"}</dd>
            <dt>BSSID</dt><dd className="mono">{wifi.bssid || "Unavailable"}</dd>
            <dt>ESP32 IP</dt><dd className="mono">{wifi.ip || "Unavailable"}</dd>
            <dt>Gateway</dt><dd className="mono">{wifi.gateway || "Unavailable"}</dd>
            <dt>DNS</dt>
            <dd className="mono">
              {wifi.dns1 || "Unavailable"}{wifi.dns2 ? `, ${wifi.dns2}` : ""}
            </dd>
            <dt>Signal</dt><dd>{fmtDbm(wifi.rssi)}</dd>
            <dt>Connected</dt>
            <dd><Badge tone={wifi.connected ? "green" : "red"}>{wifi.connected ? "yes" : "no"}</Badge></dd>
          </dl>
        </Section>

        <Section title="ESP32 monitor">
          <dl className="kv">
            <dt>Device ID</dt><dd className="mono">{esp.device_id || "Unavailable"}</dd>
            <dt>Model</dt><dd>{esp.model || "Unavailable"}</dd>
            <dt>Firmware</dt><dd>{esp.fw || "Unavailable"}</dd>
            <dt>Uptime</dt><dd>{esp.uptime_s ?? "Unavailable"} s</dd>
            <dt>Sample interval</dt><dd>{esp.sample_interval_ms ?? "Unavailable"} ms</dd>
            <dt>Reset reason</dt><dd>{esp.boot_reset_reason || "Unavailable"}</dd>
            <dt>Free heap</dt><dd>{health.free_heap ?? "Unavailable"} bytes</dd>
            <dt>Backend posts</dt>
            <dd>{health.backend_posts_ok ?? 0} ok · {health.backend_posts_fail ?? 0} failed</dd>
            <dt>Last error</dt><dd>{health.last_error || "none"}</dd>
            <dt>Last seen</dt><dd>{esp.last_seen || "Unavailable"}</dd>
          </dl>
        </Section>

        <Section title="Router / ONT">
          <dl className="kv">
            <dt>Model</dt><dd>{router.model || router.friendly_name || "Unavailable"}</dd>
            <dt>Manufacturer</dt><dd>{router.manufacturer || "Unavailable"}</dd>
            <dt>Firmware</dt><dd>{router.model_number || "Unavailable"}</dd>
            <dt>UPnP URL</dt><dd className="mono">{router.url || "Unavailable"}</dd>
            <dt>Counter source</dt>
            <dd>
              <Badge tone={data.router_available ? "green" : "amber"}>
                {data.router_available ? "WAN counters available" : "Unavailable"}
              </Badge>
              {data.router_detail ? <div className="muted small">{data.router_detail}</div> : null}
            </dd>
          </dl>
        </Section>

        <Section title="Backend host">
          <dl className="kv">
            <dt>Monitored interface</dt><dd className="mono">{data.host_interface || "Unavailable"}</dd>
            <dt>Coverage</dt><dd>This computer only – exact <code>/proc/net/dev</code> counters</dd>
          </dl>
          <p className="muted small">
            For whole-network metering the gateway must expose counters
            (SNMP, UPnP IGD, OpenWrt or an authenticated router API).
          </p>
        </Section>
      </div>

      <Section title="All counter sources" subtitle="Independent scopes, never summed together.">
        <SourceGrid sources={data.sources} />
      </Section>
    </div>
  );
}
