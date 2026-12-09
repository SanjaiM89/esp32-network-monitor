import React, { useEffect, useState } from "react";
import { Section } from "../components.jsx";
import { api } from "../api.js";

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
      const fields = [
        "limit_daily_gb",
        "limit_monthly_gb",
        "telegram_alerts",
        "retention_days",
      ];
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
      <div className="hero">
        <div>
          <h1>Settings</h1>
          <p className="muted">Backend configuration. Secrets stay in the server .env file.</p>
        </div>
        <button className="btn" onClick={save}>Save settings</button>
      </div>

      {saved && <div className="success-box">{saved}</div>}
      {error && <div className="error-box">{error}</div>}

      <div className="two-col">
        <Section title="Data limits" subtitle="Applied to the network-wide source when one is available.">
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
            Per-device limits require per-device byte counters from the router.
            This network does not expose them, so device usage is shown as
            <code>Unavailable</code> instead of being estimated.
          </p>
          <p className="muted small">
            Alerts fire at 50%, 75%, 90% and 100%. They are only evaluated for sources that
            actually expose the needed counters.
          </p>
        </Section>

        <Section title="Notifications & retention">
          <label className="field check">
            <input type="checkbox"
                   checked={(stored.telegram_alerts ?? "1") !== "0"}
                   onChange={(e) => set("telegram_alerts", e.target.checked ? "1" : "0")} />
            <span>Send limit alerts to Telegram</span>
          </label>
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
        <dl className="kv">
          <dt>Router integration</dt>
          <dd>{meta.router_configured ? "Configured (UPnP IGD)" : "Not configured"}</dd>
          <dt>Telegram bot</dt>
          <dd>{meta.telegram_configured ? "Configured" : "Not configured"}</dd>
        </dl>
        <p className="muted small">
          Wi-Fi credentials, the ESP32 API token and the Telegram bot token live in the
          backend <code>.env</code> file (mode 600, git-ignored) and in ESP32 NVS.
        </p>
      </Section>
    </div>
  );
}
