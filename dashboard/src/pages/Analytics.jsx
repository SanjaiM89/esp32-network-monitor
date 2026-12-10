import React, { useEffect, useState } from "react";
import {
  ComparisonBars,
  EmptyState,
  Section,
  Skeleton,
  StatCard,
  TrafficChart,
} from "../components.jsx";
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
      {error && <div className="error-box">{error}</div>}

      <div className="toolbar">
        <div className="segmented">
          {RANGES.map((r) => (
            <button key={r.id} className={range === r.id ? "active" : ""}
                    onClick={() => setRange(r.id)}>
              {r.label}
            </button>
          ))}
        </div>
        {data?.scope_note && <span className="chip">{data.scope_note}</span>}
      </div>

      {!data ? (
        <Skeleton className="sk-panel" />
      ) : (
        <>
          <div className="stat-grid">
            <StatCard label="Downloaded" icon="download" tone="blue"
                      value={fmtBytes(data.total?.rx)} sub="in selected range" />
            <StatCard label="Uploaded" icon="upload" tone="violet"
                      value={fmtBytes(data.total?.tx)} sub="in selected range" />
            <StatCard label="Combined" icon="analytics"
                      value={fmtBytes((data.total?.rx || 0) + (data.total?.tx || 0))}
                      sub="download + upload" />
            <StatCard label="Metered source" icon="chip"
                      value={data.source?.name || "None"}
                      sub={data.source ? `type: ${data.source.kind}` : "no source reported yet"} />
          </div>

          <Section title="Traffic over time" subtitle="Blue = download, violet = upload. Values are persisted 5-minute buckets.">
            <TrafficChart
              points={data.points}
              labelFormatter={range === "day" ? timeLabel : dayLabel}
            />
          </Section>

          <div className="two-col">
            <Section title="Upload vs download">
              {data.points?.length
                ? <ComparisonBars rx={data.total?.rx} tx={data.total?.tx} />
                : <EmptyState title="Nothing to compare yet">No traffic in this range.</EmptyState>}
            </Section>
            <Section title="Per-device usage charts">
              <EmptyState title="Unavailable">
                This network's routers do not expose per-device byte counters. Device presence,
                IP and MAC are still tracked on the Devices page – usage is never estimated.
              </EmptyState>
            </Section>
          </div>
        </>
      )}
    </div>
  );
}
