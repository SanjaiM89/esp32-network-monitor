import React from "react";
import { fmtBytes } from "./api.js";

export function StatCard({ label, value, sub, tone = "default", icon }) {
  return (
    <div className={`stat-card tone-${tone}`}>
      <div className="stat-label">
        {icon && <span className="stat-icon">{icon}</span>}
        {label}
      </div>
      <div className="stat-value">{value}</div>
      {sub && <div className="stat-sub">{sub}</div>}
    </div>
  );
}

export function Badge({ children, tone = "muted" }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

export function Section({ title, subtitle, action, children }) {
  return (
    <section className="section">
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

export function TrafficChart({ points, height = 220, labelFormatter = (t) => t }) {
  const width = 800;
  const padBottom = 26;
  if (!points || points.length === 0) {
    return <div className="empty-chart">No traffic recorded yet.</div>;
  }
  const max = Math.max(1, ...points.map((p) => Math.max(p.rx || 0, p.tx || 0)));
  const innerH = height - padBottom - 10;
  const stepX = points.length > 1 ? width / (points.length - 1) : width;
  const y = (v) => 10 + innerH - (v / max) * innerH;
  const line = (key) =>
    points.map((p, i) => `${i ? "L" : "M"}${(i * stepX).toFixed(1)},${y(p[key] || 0).toFixed(1)}`).join(" ");
  const area = (key) =>
    `${line(key)} L${((points.length - 1) * stepX).toFixed(1)},${height - padBottom} L0,${height - padBottom} Z`;

  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" role="img"
           aria-label="Download and upload traffic chart">
        <defs>
          <linearGradient id="rxGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#38bdf8" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#38bdf8" stopOpacity="0.02" />
          </linearGradient>
          <linearGradient id="txGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#a78bfa" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#a78bfa" stopOpacity="0.02" />
          </linearGradient>
        </defs>
        {[0.25, 0.5, 0.75, 1].map((f) => (
          <line key={f} x1="0" x2={width} y1={10 + innerH * (1 - f)} y2={10 + innerH * (1 - f)}
                className="chart-grid" />
        ))}
        <path d={area("rx")} fill="url(#rxGrad)" />
        <path d={line("rx")} fill="none" stroke="#38bdf8" strokeWidth="2" />
        <path d={area("tx")} fill="url(#txGrad)" />
        <path d={line("tx")} fill="none" stroke="#a78bfa" strokeWidth="2" />
        <text x="0" y={height - 6} className="chart-axis">{labelFormatter(points[0].t)}</text>
        <text x={width} y={height - 6} textAnchor="end" className="chart-axis">
          {labelFormatter(points[points.length - 1].t)}
        </text>
      </svg>
      <div className="chart-legend">
        <span><i className="dot dot-rx" /> Download</span>
        <span><i className="dot dot-tx" /> Upload</span>
        <span className="chart-max">peak {fmtBytes(max)}</span>
      </div>
    </div>
  );
}

export function ComparisonBars({ rx, tx }) {
  const total = Math.max(1, (rx || 0) + (tx || 0));
  const rxPct = ((rx || 0) / total) * 100;
  const txPct = ((tx || 0) / total) * 100;
  return (
    <div className="comparison">
      <div className="comparison-row">
        <span className="comparison-label">Download</span>
        <div className="comparison-track">
          <div className="comparison-fill rx" style={{ width: `${rxPct}%` }} />
        </div>
        <span className="comparison-value">{fmtBytes(rx || 0)}</span>
      </div>
      <div className="comparison-row">
        <span className="comparison-label">Upload</span>
        <div className="comparison-track">
          <div className="comparison-fill tx" style={{ width: `${txPct}%` }} />
        </div>
        <span className="comparison-value">{fmtBytes(tx || 0)}</span>
      </div>
    </div>
  );
}

export function Progress({ percent, tone }) {
  const p = Math.max(0, Math.min(100, percent || 0));
  const cls = tone || (p >= 100 ? "danger" : p >= 90 ? "warn" : p >= 75 ? "amber" : "ok");
  return (
    <div className="progress">
      <div className={`progress-fill ${cls}`} style={{ width: `${p}%` }} />
    </div>
  );
}

export function SourceTable({ sources }) {
  if (!sources || sources.length === 0) {
    return <div className="empty-chart">No counter sources are reporting yet.</div>;
  }
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Source</th>
            <th>Type</th>
            <th>Downloaded</th>
            <th>Uploaded</th>
            <th>Down</th>
            <th>Up</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          {sources.map((s) => (
            <tr key={s.source_id}>
              <td className="strong">{s.name}</td>
              <td><Badge tone={s.kind === "router" ? "blue" : s.kind === "esp32" ? "violet" : "muted"}>{s.kind}</Badge></td>
              <td>{fmtBytes(s.rx_total)}</td>
              <td>{fmtBytes(s.tx_total)}</td>
              <td>{(s.rx_bps / 1e6).toFixed(2)} Mbps</td>
              <td>{(s.tx_bps / 1e6).toFixed(2)} Mbps</td>
              <td>
                {s.available
                  ? <Badge tone="green">live</Badge>
                  : <span title={s.detail}><Badge tone="red">unavailable</Badge></span>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
