import React, { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { Icon } from "./icons.jsx";
import Overview from "./pages/Overview.jsx";
import Devices from "./pages/Devices.jsx";
import Analytics from "./pages/Analytics.jsx";
import Network from "./pages/Network.jsx";
import Settings from "./pages/Settings.jsx";

const TABS = [
  { id: "overview", label: "Overview", icon: "overview", title: "Network Overview", sub: "Live traffic, devices and system health" },
  { id: "devices", label: "Devices", icon: "devices", title: "Connected Devices", sub: "Everything discovered on the local network" },
  { id: "analytics", label: "Analytics", icon: "analytics", title: "Analytics", sub: "Historical usage from persisted buckets" },
  { id: "network", label: "Network", icon: "network", title: "Network Information", sub: "Link, device and router details" },
  { id: "settings", label: "Settings", icon: "settings", title: "Settings", sub: "Limits, notifications and retention" },
];

const SPEED_ORDER = { router: 0, esp32: 1, host: 2 };

export default function App() {
  const [tab, setTab] = useState("overview");
  const [overview, setOverview] = useState(null);
  const [connected, setConnected] = useState(false);
  const [tick, setTick] = useState(0);
  const [speedHistory, setSpeedHistory] = useState([]);
  const [clock, setClock] = useState(new Date());
  const lastTick = useRef(0);

  const active = TABS.find((t) => t.id === tab) || TABS[0];

  const refresh = useCallback(() => {
    api("/api/overview").then(setOverview).catch(() => {});
  }, []);

  useEffect(() => {
    refresh();
    const timer = setInterval(() => setClock(new Date()), 1000);
    return () => clearInterval(timer);
  }, [refresh]);

  useEffect(() => {
    let stopped = false;
    let ws = null;
    let retryTimer = null;

    const connect = () => {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${window.location.host}/ws`);
      ws.onopen = () => setConnected(true);
      ws.onmessage = (event) => {
        try {
          const evt = JSON.parse(event.data);
          if (evt.type === "sample" && Array.isArray(evt.live)) {
            const best = evt.live
              .filter((s) => s.available)
              .sort((a, b) => (SPEED_ORDER[a.kind] ?? 9) - (SPEED_ORDER[b.kind] ?? 9))[0];
            if (best) {
              setSpeedHistory((h) => [
                ...h.slice(-59),
                { t: evt.ts, rx: best.rx_bps || 0, tx: best.tx_bps || 0 },
              ]);
            }
          }
        } catch {
          /* ignore non-JSON keepalives */
        }
        refresh();
        const now = Date.now();
        if (now - lastTick.current > 3000) {
          lastTick.current = now;
          setTick((t) => t + 1);
        }
      };
      ws.onclose = () => {
        setConnected(false);
        if (!stopped) retryTimer = setTimeout(connect, 3000);
      };
      ws.onerror = () => ws.close();
    };
    connect();

    const ping = setInterval(() => {
      if (ws && ws.readyState === WebSocket.OPEN) ws.send("ping");
    }, 20000);

    return () => {
      stopped = true;
      clearInterval(ping);
      clearTimeout(retryTimer);
      if (ws) ws.close();
    };
  }, [refresh]);

  const pageProps = { overview, tick, speedHistory };
  const page = {
    overview: <Overview {...pageProps} data={overview} />,
    devices: <Devices tick={tick} />,
    analytics: <Analytics tick={tick} />,
    network: <Network tick={tick} />,
    settings: <Settings tick={tick} />,
  }[tab];

  const espIp = overview?.wifi?.ip;

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><Icon name="network" size={20} /></div>
          <div>
            <div className="brand-name">NetMon</div>
            <div className="brand-sub">ESP32 Network Monitor</div>
          </div>
        </div>

        <nav className="nav">
          {TABS.map((t) => (
            <button
              key={t.id}
              className={`nav-item ${tab === t.id ? "active" : ""}`}
              onClick={() => setTab(t.id)}
            >
              <Icon name={t.icon} size={18} />
              <span>{t.label}</span>
            </button>
          ))}
        </nav>

        <div className="sidebar-foot">
          <div className={`live-pill ${connected ? "on" : "off"}`}>
            <span className="pulse" />
            {connected ? "Live updates" : "Reconnecting…"}
          </div>
          <a className="repo-link" href="https://github.com/SanjaiM89/esp32-network-monitor"
             target="_blank" rel="noreferrer">
            Open source · MIT <Icon name="external" size={13} />
          </a>
        </div>
      </aside>

      <div className="content">
        <header className="topbar">
          <div className="topbar-title">
            <h1>{active.title}</h1>
            <p>{active.sub}</p>
          </div>
          <div className="topbar-right">
            {espIp && <span className="chip mono"><Icon name="chip" size={13} /> {espIp}</span>}
            <span className="clock">
              {clock.toLocaleDateString([], { month: "short", day: "numeric" })} ·{" "}
              {clock.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
            </span>
          </div>
        </header>

        <main className="main">{page}</main>
      </div>

      <nav className="bottom-nav">
        {TABS.map((t) => (
          <button
            key={t.id}
            className={`bottom-item ${tab === t.id ? "active" : ""}`}
            onClick={() => setTab(t.id)}
          >
            <Icon name={t.icon} size={20} />
            <span>{t.label}</span>
          </button>
        ))}
      </nav>
    </div>
  );
}
