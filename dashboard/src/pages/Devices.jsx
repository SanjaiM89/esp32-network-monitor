import React, { useEffect, useState } from "react";
import { Badge, Section } from "../components.jsx";
import { api, fmtAge } from "../api.js";

export default function Devices({ tick }) {
  const [devices, setDevices] = useState([]);
  const [error, setError] = useState("");
  const [editing, setEditing] = useState(null);
  const [draft, setDraft] = useState("");

  const load = () =>
    api("/api/devices")
      .then((d) => setDevices(d.devices || []))
      .catch((e) => setError(String(e.message || e)));

  useEffect(() => { load(); }, [tick]);

  const startEdit = (d) => {
    setEditing(d.mac);
    setDraft(d.name || "");
  };

  const save = async (mac) => {
    await api(`/api/devices/${mac}`, {
      method: "PUT",
      body: JSON.stringify({ name: draft }),
    });
    setEditing(null);
    load();
  };

  return (
    <div className="page">
      <div className="hero">
        <div>
          <h1>Connected Devices</h1>
          <p className="muted">
            Discovered by the ESP32 with ARP scans of the local subnet. Presence is real;
            per-device usage requires router support.
          </p>
        </div>
      </div>

      {error && <div className="error-box">{error}</div>}

      <Section title={`Devices (${devices.length})`}>
        {devices.length === 0 ? (
          <div className="empty-chart">No devices discovered yet.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Status</th>
                  <th>Name</th>
                  <th>IP address</th>
                  <th>MAC address</th>
                  <th>Download</th>
                  <th>Upload</th>
                  <th>Last seen</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {devices.map((d) => (
                  <tr key={d.mac}>
                    <td>
                      <Badge tone={d.online ? "green" : "muted"}>
                        {d.online ? "connected" : "offline"}
                      </Badge>
                    </td>
                    <td className="strong">
                      {editing === d.mac ? (
                        <input
                          className="inline-input"
                          value={draft}
                          autoFocus
                          onChange={(e) => setDraft(e.target.value)}
                          onKeyDown={(e) => e.key === "Enter" && save(d.mac)}
                        />
                      ) : (
                        d.name || <span className="muted">unnamed</span>
                      )}
                      {d.is_randomized ? (
                        <span className="mac-flag" title="Locally administered (private) MAC">
                          randomized MAC
                        </span>
                      ) : null}
                    </td>
                    <td>{d.ip || "Unavailable"}</td>
                    <td className="mono">{d.mac}</td>
                    <td>{d.usage_available ? d.rx_bytes : <Badge tone="amber">Unavailable</Badge>}</td>
                    <td>{d.usage_available ? d.tx_bytes : <Badge tone="amber">Unavailable</Badge>}</td>
                    <td>{fmtAge(new Date().getTime() / 1000 - d.last_seen)}</td>
                    <td>
                      {editing === d.mac ? (
                        <div className="row-actions">
                          <button className="btn small" onClick={() => save(d.mac)}>Save</button>
                          <button className="btn ghost small" onClick={() => setEditing(null)}>Cancel</button>
                        </div>
                      ) : (
                        <button className="btn ghost small" onClick={() => startEdit(d)}>Rename</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="muted small">
          Devices are tracked by MAC address. Phones using private/randomized Wi-Fi MACs appear as
          new devices when their MAC rotates; the “randomized MAC” flag marks those entries.
        </p>
      </Section>
    </div>
  );
}
