import React from "react";
import {
  Badge,
  EmptyState,
  Section,
  Skeleton,
  SourceGrid,
  Sparkline,
  StatCard,
} from "../components.jsx";
import { fmtAge, fmtBytes, fmtDbm, fmtMbps } from "../api.js";
import { Icon } from "../icons.jsx";

function bestSpeed(sources) {
  const order = ["router", "esp32", "host"];
  const available = (sources || []).filter((s) => s.available);
  return available.sort(
    (a, b) => order.indexOf(a.kind) - order.indexOf(b.kind) || b.ts - a.ts,
  )[0] || null;
}

function OverviewSkeleton() {
  return (
    <div className="page">
      <Skeleton className="sk-hero" />
      <div className="stat-grid">
        {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="sk-card" />)}
      </div>
      <Skeleton className="sk-panel" />
    </div>
  );
}

export default function Overview({ data, speedHistory = [] }) {
  if (!data) return <OverviewSkeleton />;
  const net = data.network || {};
  const wifi = data.wifi || {};
  const esp = data.esp32 || {};
  const devices = data.devices || {};
  const limits = data.limits || {};
  const speed = bestSpeed(data.sources);
  const combined = net.available ? (net.total?.rx || 0) + (net.total?.tx || 0) : null;
  const today = net.available ? (net.today?.rx || 0) + (net.today?.tx || 0) : null;
  const month = net.available ? (net.month?.rx || 0) + (net.month?.tx || 0) : null;

  return (
    <div className="page">
      <section className={`hero-panel ${net.available ? "is-ok" : "is-warn"}`}>
        <div className="hero-copy">
          <div className="eyebrow">
            <Icon name="router" size={15} />
            Network-wide accounting
            <Badge tone={net.available ? "green" : "amber"}>
              {net.available ? "metering" : "unavailable"}
            </Badge>
          </div>
          <div className="hero-value">{net.available ? fmtBytes(combined) : "Unavailable"}</div>
          <p className="hero-sub">
            {net.available
              ? `${fmtBytes(net.total?.rx)} downloaded · ${fmtBytes(net.total?.tx)} uploaded through the gateway`
              : net.reason || "The gateway does not expose usable traffic counters."}
          </p>
          {!net.available && (
            <p className="hero-hint">
              The sources below still show exact usage for the ESP32 and this computer –
              never an estimate presented as network-wide.
            </p>
          )}
        </div>

        <div className="hero-speeds">
          <div className="hero-speed">
            <span className="hero-speed-label"><Icon name="download" size={15} /> Download</span>
            <strong>{speed ? fmtMbps(speed.rx_bps) : "Unavailable"}</strong>
            <Sparkline data={speedHistory.map((h) => h.rx)} tone="blue" />
            <span className="hero-speed-src">{speed ? `via ${speed.name}` : "no live counter"}</span>
          </div>
          <div className="hero-speed">
            <span className="hero-speed-label"><Icon name="upload" size={15} /> Upload</span>
            <strong>{speed ? fmtMbps(speed.tx_bps) : "Unavailable"}</strong>
            <Sparkline data={speedHistory.map((h) => h.tx)} tone="violet" />
            <span className="hero-speed-src">{speed ? `via ${speed.name}` : "no live counter"}</span>
          </div>
        </div>
      </section>

      <div className="stat-grid">
        <StatCard
          label="Today · network-wide"
          icon="clock"
          tone="blue"
          value={net.available ? fmtBytes(today) : "Unavailable"}
          sub={net.available
            ? `${fmtBytes(net.today?.rx)} down · ${fmtBytes(net.today?.tx)} up`
            : "Needs router counters"}
        />
        <StatCard
          label="This month · network-wide"
          icon="analytics"
          tone="violet"
          value={net.available ? fmtBytes(month) : "Unavailable"}
          sub={net.available
            ? `${fmtBytes(net.month?.rx)} down · ${fmtBytes(net.month?.tx)} up`
            : "Needs router counters"}
        />
        <StatCard
          label="Connected devices"
          icon="devices"
          tone="green"
          value={devices.online ?? 0}
          sub={`${devices.known ?? 0} known in history`}
        />
        <StatCard
          label="ESP32 monitor"
          icon="chip"
          tone={esp.online ? "green" : "red"}
          value={esp.online ? "Online" : "Offline"}
          sub={esp.online
            ? `fw ${esp.fw} · heap ${fmtBytes(esp.free_heap)}`
            : "No heartbeat received"}
        />
      </div>

      <Section
        title="Counter sources"
        subtitle="Each source is measured independently and never summed with another – that would double-count traffic."
      >
        <SourceGrid sources={data.sources} />
      </Section>

      <div className="two-col">
        <Section title="Wi-Fi & device" action={<Icon name="signal" size={16} className="muted" />}>
          <dl className="kv">
            <dt>SSID</dt><dd>{wifi.ssid || "Unavailable"}</dd>
            <dt>ESP32 IP</dt><dd className="mono">{wifi.ip || "Unavailable"}</dd>
            <dt>Gateway</dt><dd className="mono">{wifi.gateway || "Unavailable"}</dd>
            <dt>Signal</dt><dd>{fmtDbm(wifi.rssi)}</dd>
            <dt>DNS</dt><dd className="mono">{wifi.dns1 || "Unavailable"}</dd>
            <dt>Uptime</dt>
            <dd>{esp.uptime_s ? `${Math.floor(esp.uptime_s / 3600)}h ${Math.floor((esp.uptime_s % 3600) / 60)}m` : "Unavailable"}</dd>
            <dt>Last seen</dt><dd>{fmtAge(esp.last_seen_s)}</dd>
          </dl>
        </Section>

        <Section title="Router & limits" action={<Icon name="database" size={16} className="muted" />}>
          <dl className="kv">
            <dt>Router</dt><dd>{data.router?.model || data.router?.friendly_name || "Unavailable"}</dd>
            <dt>Address</dt><dd className="mono">{data.router?.url || "Unavailable"}</dd>
            <dt>Daily limit</dt>
            <dd>{limits.daily_gb ? `${limits.daily_gb} GB${limits.today_percent != null ? ` · ${limits.today_percent}%` : ""}` : "Not set"}</dd>
            <dt>Monthly limit</dt>
            <dd>{limits.monthly_gb ? `${limits.monthly_gb} GB${limits.month_percent != null ? ` · ${limits.month_percent}%` : ""}` : "Not set"}</dd>
            <dt>Limit evaluation</dt>
            <dd>{limits.evaluable ? <Badge tone="green">active</Badge> : <Badge tone="amber">not evaluated</Badge>}</dd>
          </dl>
          {!limits.evaluable && (
            <p className="muted small">Limits need a network-wide counter source ({limits.reason || "none available"}).</p>
          )}
        </Section>
      </div>

      <Section title="Recent alerts" subtitle="Thresholds recorded by the backend (50 / 75 / 90 / 100 %).">
        {(!data.alerts || data.alerts.length === 0) ? (
          <EmptyState title="No alerts recorded">You'll see limit alerts here once a limit is configured and a network-wide source exists.</EmptyState>
        ) : (
          <ul className="alert-list">
            {data.alerts.map((a) => (
              <li key={a.id}>
                <Badge tone={a.threshold >= 100 ? "red" : "amber"}>{a.threshold}%</Badge>
                <span className="alert-message">{a.message}</span>
                <span className="muted small">{new Date(a.ts * 1000).toLocaleString()}</span>
              </li>
            ))}
          </ul>
        )}
      </Section>
    </div>
  );
}
