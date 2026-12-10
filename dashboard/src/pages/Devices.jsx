import React, { useEffect, useMemo, useState } from "react";
import { Badge, EmptyState, Skeleton } from "../components.jsx";
import { api, fmtAge, fmtBytes } from "../api.js";
import { Icon } from "../icons.jsx";

const FILTERS = [
  { id: "all", label: "All" },
  { id: "online", label: "Online" },
  { id: "offline", label: "Offline" },
];

function initials(device) {
  if (device.name) {
    return device.name.split(/\s+/).map((p) => p[0]).join("").slice(0, 2).toUpperCase();
  }
  return device.mac.slice(-2).toUpperCase();
}

export default function Devices({ tick }) {
  const [devices, setDevices] = useState(null);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("all");
  const [editing, setEditing] = useState(null);
  const [draft, setDraft] = useState("");

  const load = () =>
    api("/api/devices")
      .then((d) => setDevices(d.devices || []))
      .catch((e) => setError(String(e.message || e)));

  useEffect(() => { load(); }, [tick]);

  const filtered = useMemo(() => {
    const list = devices || [];
    const q = query.trim().toLowerCase();
    return list.filter((d) => {
      if (filter === "online" && !d.online) return false;
      if (filter === "offline" && d.online) return false;
      if (!q) return true;
      return `${d.name || ""} ${d.mac} ${d.ip || ""}`.toLowerCase().includes(q);
    });
  }, [devices, query, filter]);

  const onlineCount = (devices || []).filter((d) => d.online).length;

  const startEdit = (d) => { setEditing(d.mac); setDraft(d.name || ""); };

  const save = async (mac) => {
    await api(`/api/devices/${mac}`, { method: "PUT", body: JSON.stringify({ name: draft }) });
    setEditing(null);
    load();
  };

  return (
    <div className="page">
      {error && <div className="error-box">{error}</div>}

      <div className="toolbar">
        <div className="search">
          <Icon name="search" size={16} />
          <input placeholder="Search name, IP or MAC…" value={query}
                 onChange={(e) => setQuery(e.target.value)} />
        </div>
        <div className="segmented">
          {FILTERS.map((f) => (
            <button key={f.id} className={filter === f.id ? "active" : ""}
                    onClick={() => setFilter(f.id)}>
              {f.label}
            </button>
          ))}
        </div>
        <div className="toolbar-meta">
          <span className="status-dot on" /> {onlineCount} online
          <span className="muted">· {(devices || []).length} known</span>
        </div>
      </div>

      {devices === null ? (
        <div className="device-grid">
          {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="sk-card" />)}
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState title="No matching devices">
          {devices.length === 0
            ? "The ESP32 discovers devices with ARP scans – they appear here once seen."
            : "Try a different search or filter."}
        </EmptyState>
      ) : (
        <div className="device-grid">
          {filtered.map((d) => (
            <article className={`device-card ${d.online ? "is-online" : ""}`} key={d.mac}>
              <div className="device-head">
                <div className="avatar">{initials(d)}</div>
                <div className="device-title">
                  <div className="device-name">
                    {editing === d.mac ? (
                      <input
                        className="inline-input"
                        value={draft}
                        autoFocus
                        placeholder="Device name"
                        onChange={(e) => setDraft(e.target.value)}
                        onKeyDown={(e) => e.key === "Enter" && save(d.mac)}
                      />
                    ) : (
                      d.name || <span className="muted">Unnamed device</span>
                    )}
                  </div>
                  <div className="device-mac mono">{d.mac}</div>
                </div>
                <span className={`status-dot ${d.online ? "on" : "off"}`} />
              </div>

              <div className="device-chips">
                <span className="chip mono"><Icon name="network" size={12} /> {d.ip || "no IP"}</span>
                {d.is_randomized ? <span className="chip amber">randomized MAC</span> : null}
                {d.vendor ? <span className="chip">{d.vendor}</span> : null}
              </div>

              <div className="device-usage">
                <div>
                  <span className="muted"><Icon name="download" size={13} /> Download</span>
                  <strong>{d.usage_available ? fmtBytes(d.rx_bytes) : "Unavailable"}</strong>
                </div>
                <div>
                  <span className="muted"><Icon name="upload" size={13} /> Upload</span>
                  <strong>{d.usage_available ? fmtBytes(d.tx_bytes) : "Unavailable"}</strong>
                </div>
              </div>

              <div className="device-foot">
                <span className="muted small">
                  {d.online ? "Online now" : `Seen ${fmtAge(new Date().getTime() / 1000 - d.last_seen)}`}
                </span>
                {editing === d.mac ? (
                  <div className="row-actions">
                    <button className="btn small" onClick={() => save(d.mac)}>Save</button>
                    <button className="btn ghost small" onClick={() => setEditing(null)}>Cancel</button>
                  </div>
                ) : (
                  <button className="btn ghost small" onClick={() => startEdit(d)}>Rename</button>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      <p className="muted small footnote">
        Devices are tracked by MAC address. Phones with private/randomized Wi-Fi MACs appear as new
        entries when their MAC rotates – the <Badge tone="amber">randomized MAC</Badge> flag marks those.
        Per-device usage requires router-side counters and is shown as Unavailable otherwise.
      </p>
    </div>
  );
}
