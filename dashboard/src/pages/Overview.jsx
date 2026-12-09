import React from "react";
import { Badge, Section, SourceTable, StatCard } from "../components.jsx";
import { fmtAge, fmtBytes, fmtDbm, fmtMbps } from "../api.js";

function bestSpeed(sources) {
  const order = ["router", "esp32", "host"];
  const available = (sources || []).filter((s) => s.available);
  const sorted = available.sort(
    (a, b) => order.indexOf(a.kind) - order.indexOf(b.kind) || b.ts - a.ts,
  );
  return sorted[0] || null;
}

export default function Overview({ data }) {
  if (!data) return <div className="loading">Loading…</div>;
  const net = data.network || {};
  const wifi = data.wifi || {};
  const esp = data.esp32 || {};
  const devices = data.devices || {};
  const speed = bestSpeed(data.sources);

  return (
    <div className="page">
      <div className="hero">
        <div>
          <h1>Network Overview</h1>
          <p className="muted">
            {wifi.ssid ? `Connected to ${wifi.ssid}` : "Waiting for the ESP32"} · {data.now_human}
          </p>
        </div>
        <div className="hero-badges">
          <Badge tone={esp.online ? "green" : "red"}>
            {esp.online ? "ESP32 online" : "ESP32 offline"}
          </Badge>
          <Badge tone={net.available ? "green" : "amber"}>
            {net.available ? "Network-wide metering" : "Network-wide unavailable"}
          </Badge>
        </div>
      </div>

      <div className="stat-grid">
        <StatCard
          label="Network-wide download"
          icon="⬇"
          tone="blue"
          value={net.available ? fmtBytes(net.total?.rx) : "Unavailable"}
          sub={net.available ? "Router WAN counter" : net.reason || "No router counter source"}
        />
        <StatCard
          label="Network-wide upload"
          icon="⬆"
          tone="violet"
          value={net.available ? fmtBytes(net.total?.tx) : "Unavailable"}
          sub={net.available ? "Router WAN counter" : net.reason || "No router counter source"}
        />
        <StatCard
          label="Live download"
          icon="⚡"
          tone="cyan"
          value={speed ? fmtMbps(speed.rx_bps) : "Unavailable"}
          sub={speed ? `via ${speed.name}` : "No live counter"}
        />
        <StatCard
          label="Live upload"
          icon="⚡"
          tone="violet"
          value={speed ? fmtMbps(speed.tx_bps) : "Unavailable"}
          sub={speed ? `via ${speed.name}` : "No live counter"}
        />
      </div>

      <div className="stat-grid four">
        <StatCard
          label="Today (network-wide)"
          value={net.available ? fmtBytes((net.today?.rx || 0) + (net.today?.tx || 0)) : "Unavailable"}
          sub={net.available ? `${fmtBytes(net.today?.rx)} down · ${fmtBytes(net.today?.tx)} up` : "Router counters required"}
        />
        <StatCard
          label="This month (network-wide)"
          value={net.available ? fmtBytes((net.month?.rx || 0) + (net.month?.tx || 0)) : "Unavailable"}
          sub={net.available ? `${fmtBytes(net.month?.rx)} down · ${fmtBytes(net.month?.tx)} up` : "Router counters required"}
        />
        <StatCard
          label="Connected devices"
          value={devices.online ?? 0}
          sub={`${devices.known ?? 0} known in history`}
        />
        <StatCard
          label="ESP32 monitor"
          value={esp.online ? "Online" : "Offline"}
          sub={esp.online ? `fw ${esp.fw} · heap ${fmtBytes(esp.free_heap)}` : "No heartbeat received"}
        />
      </div>

      <Section
        title="Counter sources"
        subtitle="Each source is measured independently. Values are never summed across sources, because that would double-count traffic."
      >
        <SourceTable sources={data.sources} />
      </Section>

      <div className="two-col">
        <Section title="Wi-Fi & device">
          <dl className="kv">
            <dt>SSID</dt><dd>{wifi.ssid || "Unavailable"}</dd>
            <dt>ESP32 IP</dt><dd>{wifi.ip || "Unavailable"}</dd>
            <dt>Gateway</dt><dd>{wifi.gateway || "Unavailable"}</dd>
            <dt>Signal</dt><dd>{fmtDbm(wifi.rssi)}</dd>
            <dt>DNS</dt><dd>{wifi.dns1 || "Unavailable"}</dd>
            <dt>Uptime</dt><dd>{esp.uptime_s ? `${Math.floor(esp.uptime_s / 3600)}h ${Math.floor((esp.uptime_s % 3600) / 60)}m` : "Unavailable"}</dd>
            <dt>Last seen</dt><dd>{fmtAge(esp.last_seen_s)}</dd>
          </dl>
        </Section>

        <Section title="Router & limits">
          <dl className="kv">
            <dt>Router</dt><dd>{data.router?.model || data.router?.friendly_name || "Unavailable"}</dd>
            <dt>Router address</dt><dd>{data.router?.url || "Unavailable"}</dd>
            <dt>Daily limit</dt>
            <dd>{data.limits?.daily_gb ? `${data.limits.daily_gb} GB` : "Not set"}
              {data.limits?.today_percent != null && ` · ${data.limits.today_percent}%`}</dd>
            <dt>Monthly limit</dt>
            <dd>{data.limits?.monthly_gb ? `${data.limits.monthly_gb} GB` : "Not set"}
              {data.limits?.month_percent != null && ` · ${data.limits.month_percent}%`}</dd>
            <dt>Limit evaluation</dt>
            <dd>{data.limits?.evaluable ? "Active" : `Not evaluated (${data.limits?.reason || "no network-wide source"})`}</dd>
          </dl>
        </Section>
      </div>

      <Section title="Recent alerts" subtitle="Limit thresholds recorded by the backend.">
        {(!data.alerts || data.alerts.length === 0) ? (
          <div className="empty-chart">No alerts recorded.</div>
        ) : (
          <ul className="alert-list">
            {data.alerts.map((a) => (
              <li key={a.id}>
                <Badge tone={a.threshold >= 100 ? "red" : "amber"}>{a.threshold}%</Badge>
                <span>{a.message}</span>
                <span className="muted small">{new Date(a.ts * 1000).toLocaleString()}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
