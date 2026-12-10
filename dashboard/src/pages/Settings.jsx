import React, { useEffect, useState } from "react";
import { Section } from "../components.jsx";
import { api } from "../api.js";

function Switch({ checked, onChange, label, hint }) {
  return (
    <div className="switch-row">
      <div>
        <div className="switch-label">{label}</div>
        {hint && <div className="switch-hint">{hint}</div>}
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        className={`switch ${checked ? "on" : ""}`}
        onClick={() => onChange(!checked)}
      >
        <span />
      </button>
    </div>
  );
}

export default function Settings({ tick }) {
  const [stored, setStored] = useState({});
  const [meta, setMeta] = useState({});
  const [saved, setSaved] = useState("");
  const [error, setError] = useState("");

  const load = () =>
    api("/api/settings")
      .then((d) => {
        setStored(d.stored || {});
        setMeta(d);
      })
      .catch((e) => setError(String(e.message || e)));

  useEffect(() => { load(); }, [tick]);

  const set = (key, value) => setStored((s) => ({ ...s, [key]: value }));

  const save = async () => {
    setSaved("");
    setError("");
    try {
      const fields = ["limit_daily_gb", "limit_monthly_gb", "telegram_alerts", "retention_days"];
      const body = {};
      fields.forEach((f) => { if (stored[f] !== undefined) body[f] = stored[f]; });
      await api("/api/settings", { method: "PUT", body: JSON.stringify(body) });
      setSaved("Settings saved.");
      load();
    } catch (e) {
      setError(String(e.message || e));
    }
  };

  return (
    <div className="page">
      <div className="toolbar">
        <div className="toolbar-meta muted small">
          Backend configuration · secrets stay in the server <code>.env</code>
        </div>
        <button className="btn" onClick={save}>Save settings</button>
      </div>

      {saved && <div className="success-box">{saved}</div>}
      {error && <div className="error-box">{error}</div>}

      <div className="two-col">
        <Section title="Data limits" subtitle="Applied to the network-wide source when one exists.">
          <label className="field">
            <span>Daily network limit (GB)</span>
            <input type="number" min="0" step="0.1"
                   value={stored.limit_daily_gb ?? ""}
                   placeholder="0 = disabled"
                   onChange={(e) => set("limit_daily_gb", e.target.value)} />
          </label>
          <label className="field">
            <span>Monthly network limit (GB)</span>
            <input type="number" min="0" step="0.1"
                   value={stored.limit_monthly_gb ?? ""}
                   placeholder="0 = disabled"
                   onChange={(e) => set("limit_monthly_gb", e.target.value)} />
          </label>
          <p className="muted small">
            Alerts fire at 50%, 75%, 90% and 100% – only for sources that actually expose
            the needed counters. Per-device limits need per-device router counters.
          </p>
        </Section>

        <Section title="Notifications & retention">
          <Switch
            label="Telegram limit alerts"
            hint="Send threshold alerts through the bot"
            checked={(stored.telegram_alerts ?? "1") !== "0"}
            onChange={(v) => set("telegram_alerts", v ? "1" : "0")}
          />
          <label className="field">
            <span>Raw sample retention (days)</span>
            <input type="number" min="1" max="365"
                   value={stored.retention_days ?? meta.retention_days ?? 7}
                   onChange={(e) => set("retention_days", e.target.value)} />
          </label>
          <p className="muted small">
            The monitoring interval is configured on the ESP32 itself (1–5 s, default 2 s)
            and reported on the Network page.
          </p>
        </Section>
      </div>

      <Section title="Integrations" subtitle="Configured on the server, never exposed to the browser.">
        <div className="integration-grid">
          <div className="integration">
            <span className={`status-dot ${meta.router_configured ? "on" : "off"}`} />
            <div>
              <strong>Router integration</strong>
              <p className="muted small">UPnP IGD WAN counters</p>
            </div>
            <span className="chip">{meta.router_configured ? "configured" : "not configured"}</span>
          </div>
          <div className="integration">
            <span className={`status-dot ${meta.telegram_configured ? "on" : "off"}`} />
            <div>
              <strong>Telegram bot</strong>
              <p className="muted small">Commands and limit alerts</p>
            </div>
            <span className="chip">{meta.telegram_configured ? "configured" : "not configured"}</span>
          </div>
        </div>
        <p className="muted small">
          Wi-Fi credentials, the ESP32 API token and the Telegram bot token live in the
          backend <code>.env</code> (mode 600, git-ignored) and in ESP32 NVS.
        </p>
      </Section>
    </div>
  );
}
