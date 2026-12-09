export async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`${res.status} ${text}`);
  }
  return res.json();
}

export const fmtBytes = (n) => {
  if (n === null || n === undefined) return "Unavailable";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let v = Number(n);
  let i = 0;
  while (Math.abs(v) >= 1000 && i < units.length - 1) {
    v /= 1000;
    i += 1;
  }
  return `${i === 0 ? Math.round(v) : v.toFixed(2)} ${units[i]}`;
};

export const fmtMbps = (bps) => {
  if (bps === null || bps === undefined) return "Unavailable";
  return `${(Number(bps) / 1e6).toFixed(2)} Mbps`;
};

export const fmtAge = (seconds) => {
  if (seconds === null || seconds === undefined) return "never";
  if (seconds < 60) return `${Math.round(seconds)}s ago`;
  if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`;
  return `${Math.round(seconds / 3600)}h ago`;
};

export const fmtDbm = (v) => (v === null || v === undefined ? "Unavailable" : `${v} dBm`);

export const timeLabel = (epoch) =>
  new Date(epoch * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

export const dayLabel = (epoch) =>
  new Date(epoch * 1000).toLocaleDateString([], { month: "short", day: "numeric" });
