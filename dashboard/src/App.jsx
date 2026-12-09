import React, { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import Overview from "./pages/Overview.jsx";
import Devices from "./pages/Devices.jsx";
import Analytics from "./pages/Analytics.jsx";
import Network from "./pages/Network.jsx";
import Settings from "./pages/Settings.jsx";

const TABS = [
  { id: "overview", label: "Overview", icon: "◉" },
  { id: "devices", label: "Devices", icon: "📱" },
  { id: "analytics", label: "Analytics", icon: "📊" },
  { id: "network", label: "Network", icon: "🛰" },
  { id: "settings", label: "Settings", icon: "⚙" },
];

export default function App() {
  const [tab, setTab] = useState("overview");
  const [overview, setOverview] = useState(null);
  const [connected, setConnected] = useState(false);
  const [tick, setTick] = useState(0);
  const lastTick = useRef(0);

  const refresh = useCallback(() => {
    api("/api/overview").then(setOverview).catch(() => {});
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    let stopped = false;
    let ws = null;
    let retryTimer = null;

    const connect = () => {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      ws = new WebSocket(`${proto}://${window.location.host}/ws`);
      ws.onopen = () => setConnected(true);
      ws.onmessage = () => {
        refresh();
        const now = Date.now();
        if (now - lastTick.current > 5000) {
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

  const page = {
    overview: <Overview data={overview} />,
    devices: <Devices tick={tick} />,
    analytics: <Analytics tick={tick} />,
    network: <Network tick={tick} />,
    settings: <Settings tick={tick} />,
  }[tab];

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">◈</div>
          <div>
            <div className="brand-name">Network Monitor</div>
            <div className="brand-sub">ESP32 · live</div>
          </div>
        </div>
        <nav>
          {TABS.map((t) => (
            <button
              key={t.id}
              className={`nav-item ${tab === t.id ? "active" : ""}`}
              onClick={() => setTab(t.id)}
            >
              <span className="nav-icon">{t.icon}</span>
              {t.label}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot">
          <span className={`conn-dot ${connected ? "on" : "off"}`} />
          {connected ? "Live updates" : "Reconnecting…"}
        </div>
      </aside>
      <main className="main">{page}</main>
    </div>
  );
}
