import React, { useEffect, useState } from "react";
import { ComparisonBars, Section, StatCard, TrafficChart } from "../components.jsx";
import { api, dayLabel, fmtBytes, timeLabel } from "../api.js";

const RANGES = [
  { id: "day", label: "24 hours" },
  { id: "week", label: "7 days" },
  { id: "month", label: "31 days" },
];

export default function Analytics({ tick }) {
  const [range, setRange] = useState("day");
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api(`/api/analytics?range=${range}`)
      .then(setData)
      .catch((e) => setError(String(e.message || e)));
  }, [range, tick]);

  return (
    <div className="page">
      <div className="hero">
        <div>
          <h1>Analytics</h1>
          <p className="muted">
            Aggregated from persisted 5-minute usage buckets. History survives restarts.
          </p>
        </div>
        <div className="tabs">
          {RANGES.map((r) => (
            <button
              key={r.id}
              className={`tab ${range === r.id ? "active" : ""}`}
              onClick={() => setRange(r.id)}
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

      {data && (
        <>
          <div className="stat-grid">
            <StatCard label="Downloaded" tone="blue" icon="⬇" value={fmtBytes(data.total?.rx)} />
            <StatCard label="Uploaded" tone="violet" icon="⬆" value={fmtBytes(data.total?.tx)} />
            <StatCard
              label="Combined"
              icon="📦"
              value={fmtBytes((data.total?.rx || 0) + (data.total?.tx || 0))}
            />
            <StatCard label="Metered source" value={data.source?.name || "All sources"} sub={data.scope_note} />
          </div>

          <Section title="Traffic over time" subtitle="Blue = download, violet = upload.">
            <TrafficChart
              points={data.points}
              labelFormatter={range === "day" ? timeLabel : dayLabel}
            />
          </Section>

          <div className="two-col">
            <Section title="Upload vs download">
              <ComparisonBars rx={data.total?.rx} tx={data.total?.tx} />
            </Section>
            <Section title="Per-device usage charts">
              <div className="empty-chart">
                Unavailable. This router does not expose per-device byte counters.
                Device presence and identity are still tracked on the Devices page.
              </div>
            </Section>
          </div>
        </>
      )}
    </div>
  );
}
