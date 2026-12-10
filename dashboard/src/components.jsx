import React from "react";
import { fmtBytes, fmtMbps } from "./api.js";
import { Icon } from "./icons.jsx";

/* ------------------------------------------------------------------ basics */

export function Badge({ children, tone = "muted" }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function Section({ title, subtitle, action, children, className = "" }) {
  return (
    <section className={`section ${className}`}>
      <div className="section-head">
        <div>
          <h2>{title}</h2>
          {subtitle && <p className="section-sub">{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

export function EmptyState({ title, children }) {
  return (
    <div className="empty-state">
      <div className="empty-icon"><Icon name="database" size={22} /></div>
      <strong>{title}</strong>
      {children && <p>{children}</p>}
    </div>
  );
}

export function Skeleton({ className = "" }) {
  return <div className={`skeleton ${className}`} />;
}

/* ------------------------------------------------------------------- cards */

export function StatCard({ label, value, sub, tone = "default", icon, spark, legend }) {
  return (
    <div className={`stat-card tone-${tone}`}>
      <div className="stat-top">
        <span className="stat-label">{label}</span>
        {icon && <span className={`stat-icon tone-${tone}`}><Icon name={icon} size={16} /></span>}
      </div>
      <div className="stat-value">{value}</div>
      {sub && <div className="stat-sub">{sub}</div>}
      {spark && spark.length > 1 && (
        <div className="stat-spark">
          <Sparkline data={spark} tone={tone} />
          {legend && <span className="stat-legend">{legend}</span>}
        </div>
      )}
    </div>
  );
}

export function Sparkline({ data, tone = "blue", height = 34 }) {
  const width = 120;
  const values = (data || []).map((v) => Number(v) || 0);
  if (values.length < 2) return null;
  const max = Math.max(1, ...values);
  const step = values.length > 1 ? width / (values.length - 1) : width;
  const pts = values.map((v, i) => ({
    x: i * step,
    y: height - 3 - (v / max) * (height - 8),
  }));
  const line = pts.map((p, i) => `${i ? "L" : "M"}${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const area = `${line} L${width},${height} L0,${height} Z`;
  const stroke = tone === "violet" ? "#a78bfa" : tone === "green" ? "#34d399" : "#4f8cff";
  return (
    <svg className="sparkline" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" aria-hidden="true">
      <path d={area} fill={stroke} opacity="0.12" />
      <path d={line} fill="none" stroke={stroke} strokeWidth="1.8" strokeLinejoin="round" />
    </svg>
  );
}

/* ------------------------------------------------------------------ charts */

function smoothPath(points) {
  if (points.length === 0) return "";
  if (points.length === 1) return `M${points[0].x},${points[0].y}`;
  let d = `M${points[0].x},${points[0].y}`;
  for (let i = 0; i < points.length - 1; i += 1) {
    const p0 = points[Math.max(0, i - 1)];
    const p1 = points[i];
    const p2 = points[i + 1];
    const p3 = points[Math.min(points.length - 1, i + 2)];
    const cp1x = p1.x + (p2.x - p0.x) / 6;
    const cp1y = p1.y + (p2.y - p0.y) / 6;
    const cp2x = p2.x - (p3.x - p1.x) / 6;
    const cp2y = p2.y - (p3.y - p1.y) / 6;
    d += ` C${cp1x.toFixed(1)},${cp1y.toFixed(1)} ${cp2x.toFixed(1)},${cp2y.toFixed(1)} ${p2.x.toFixed(1)},${p2.y.toFixed(1)}`;
  }
  return d;
}

export function TrafficChart({ points, height = 260, labelFormatter = (t) => t }) {
  const width = 900;
  const padBottom = 26;
  const padTop = 12;
  if (!points || points.length === 0) {
    return <EmptyState title="No traffic recorded yet">The chart appears once counters report data.</EmptyState>;
  }
  const max = Math.max(1, ...points.map((p) => Math.max(p.rx || 0, p.tx || 0)));
  const innerH = height - padBottom - padTop;
  const stepX = points.length > 1 ? width / (points.length - 1) : width;
  const y = (v) => padTop + innerH - (v / max) * innerH;
  const coords = (key) => points.map((p, i) => ({ x: i * stepX, y: y(p[key] || 0) }));
  const rxLine = smoothPath(coords("rx"));
  const txLine = smoothPath(coords("tx"));
  const base = height - padBottom;
  const rxArea = `${rxLine} L${width},${base} L0,${base} Z`;
  const txArea = `${txLine} L${width},${base} L0,${base} Z`;

  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none"
           role="img" aria-label="Download and upload traffic over time">
        <defs>
          <linearGradient id="rxGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#4f8cff" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#4f8cff" stopOpacity="0" />
          </linearGradient>
          <linearGradient id="txGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#a78bfa" stopOpacity="0.3" />
            <stop offset="100%" stopColor="#a78bfa" stopOpacity="0" />
          </linearGradient>
        </defs>
        {[0, 0.25, 0.5, 0.75, 1].map((f) => (
          <line key={f} x1="0" x2={width} y1={padTop + innerH * f} y2={padTop + innerH * f}
                className="chart-grid" />
        ))}
        <path d={txArea} fill="url(#txGrad)" />
        <path d={rxArea} fill="url(#rxGrad)" />
        <path d={txLine} fill="none" stroke="#a78bfa" strokeWidth="2" vectorEffect="non-scaling-stroke" />
        <path d={rxLine} fill="none" stroke="#4f8cff" strokeWidth="2.2" vectorEffect="non-scaling-stroke" />
        <text x="0" y={height - 6} className="chart-axis">{labelFormatter(points[0].t)}</text>
        <text x={width} y={height - 6} textAnchor="end" className="chart-axis">
          {labelFormatter(points[points.length - 1].t)}
        </text>
        <text x="0" y={padTop + 4} className="chart-axis">peak {fmtBytes(max)}</text>
      </svg>
      <div className="chart-legend">
        <span><i className="dot dot-rx" /> Download</span>
        <span><i className="dot dot-tx" /> Upload</span>
      </div>
    </div>
  );
}

export function ComparisonBars({ rx, tx }) {
  const total = Math.max(1, (rx || 0) + (tx || 0));
  const rows = [
    { label: "Download", value: rx || 0, pct: ((rx || 0) / total) * 100, cls: "rx" },
    { label: "Upload", value: tx || 0, pct: ((tx || 0) / total) * 100, cls: "tx" },
  ];
  return (
    <div className="comparison">
      {rows.map((r) => (
        <div className="comparison-row" key={r.cls}>
          <span className="comparison-label">{r.label}</span>
          <div className="comparison-track">
            <div className={`comparison-fill ${r.cls}`} style={{ width: `${r.pct}%` }} />
          </div>
          <span className="comparison-value">{fmtBytes(r.value)}</span>
        </div>
      ))}
    </div>
  );
}

/* ----------------------------------------------------------------- sources */

const KIND_META = {
  router: { icon: "router", label: "Router" },
  esp32: { icon: "chip", label: "ESP32" },
  host: { icon: "laptop", label: "Computer" },
};

export function SourceCard({ source }) {
  const meta = KIND_META[source.kind] || { icon: "network", label: source.kind };
  return (
    <article className={`source-card ${source.available ? "live" : "offline"}`}>
      <div className="source-head">
        <span className={`source-icon kind-${source.kind}`}><Icon name={meta.icon} size={17} /></span>
        <div className="source-title">
          <span className="source-name">{source.name}</span>
          <span className="source-kind">{meta.label}</span>
        </div>
        <span className={`status-dot ${source.available ? "on" : "off"}`}
              title={source.available ? "live" : source.detail || "unavailable"} />
      </div>
      <div className="source-figures">
        <div>
          <span className="muted">Down</span>
          <strong>{fmtBytes(source.rx_total)}</strong>
          <em>{fmtMbps(source.rx_bps)}</em>
        </div>
        <div>
          <span className="muted">Up</span>
          <strong>{fmtBytes(source.tx_total)}</strong>
          <em>{fmtMbps(source.tx_bps)}</em>
        </div>
      </div>
      {!source.available && source.detail && <div className="source-note">{source.detail}</div>}
    </article>
  );
}

export function SourceGrid({ sources }) {
  if (!sources || sources.length === 0) {
    return <EmptyState title="No counter sources">Waiting for the ESP32 or a router source.</EmptyState>;
  }
  const order = { router: 0, esp32: 1, host: 2 };
  const sorted = [...sources].sort((a, b) => (order[a.kind] ?? 9) - (order[b.kind] ?? 9));
  return (
    <div className="source-grid">
      {sorted.map((s) => <SourceCard key={s.source_id} source={s} />)}
    </div>
  );
}
