import React from "react";

const PATHS = {
  overview: (
    <>
      <rect x="3" y="3" width="7.5" height="7.5" rx="2" />
      <rect x="13.5" y="3" width="7.5" height="7.5" rx="2" />
      <rect x="3" y="13.5" width="7.5" height="7.5" rx="2" />
      <rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2" />
    </>
  ),
  devices: (
    <>
      <rect x="4" y="2.5" width="16" height="19" rx="3.5" />
      <path d="M10 18.5h4" />
    </>
  ),
  analytics: (
    <>
      <path d="M3.5 20.5V11.5" />
      <path d="M9.5 20.5V4.5" />
      <path d="M15.5 20.5v-6.5" />
      <path d="M21 20.5H2.5" />
    </>
  ),
  network: (
    <>
      <path d="M2.5 9.5a15 15 0 0 1 19 0" />
      <path d="M6 13a10 10 0 0 1 12 0" />
      <path d="M9.2 16.4a5 5 0 0 1 5.6 0" />
      <circle cx="12" cy="20" r="1" />
    </>
  ),
  settings: (
    <>
      <path d="M4 6.5h16M4 12h16M4 17.5h16" />
      <circle cx="9" cy="6.5" r="2.2" fill="var(--panel-strong)" />
      <circle cx="15" cy="12" r="2.2" fill="var(--panel-strong)" />
      <circle cx="8" cy="17.5" r="2.2" fill="var(--panel-strong)" />
    </>
  ),
  download: (
    <>
      <path d="M12 3v12" />
      <path d="m7.5 10.5 4.5 4.5 4.5-4.5" />
      <path d="M4 20.5h16" />
    </>
  ),
  upload: (
    <>
      <path d="M12 16.5V4.5" />
      <path d="m7.5 9 4.5-4.5L16.5 9" />
      <path d="M4 20.5h16" />
    </>
  ),
  bolt: <path d="M13 2.5 4 14h6.5L9.5 21.5 20 10h-6.5l-.5-7.5Z" />,
  router: (
    <>
      <rect x="2.5" y="14" width="19" height="7.5" rx="2.5" />
      <path d="M6.5 17.7h.01M10.5 17.7h.01" />
      <path d="M12 14V9.5" />
      <path d="M8.3 6.2a5.5 5.5 0 0 1 7.4 0" />
    </>
  ),
  chip: (
    <>
      <rect x="6" y="6" width="12" height="12" rx="2.5" />
      <path d="M9 2.5v3M15 2.5v3M9 18.5v3M15 18.5v3M2.5 9h3M2.5 15h3M18.5 9h3M18.5 15h3" />
    </>
  ),
  laptop: (
    <>
      <rect x="3" y="5" width="18" height="12" rx="2" />
      <path d="M2 20.5h20" />
    </>
  ),
  search: (
    <>
      <circle cx="11" cy="11" r="6.5" />
      <path d="m16 16 4.5 4.5" />
    </>
  ),
  check: <path d="m4.5 12.5 5 5 10-11" />,
  x: <path d="M6 6l12 12M18 6 6 18" />,
  external: (
    <>
      <path d="M14 4h6v6" />
      <path d="M20 4 10 14" />
      <path d="M18 13v5a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h5" />
    </>
  ),
  clock: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5.2l3.2 2" />
    </>
  ),
  signal: (
    <>
      <path d="M5 20v-3M10 20v-7M15 20v-11M20 20V5" />
    </>
  ),
  database: (
    <>
      <ellipse cx="12" cy="5.5" rx="7.5" ry="3" />
      <path d="M4.5 5.5v13c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3v-13" />
      <path d="M4.5 12c0 1.7 3.4 3 7.5 3s7.5-1.3 7.5-3" />
    </>
  ),
};

export function Icon({ name, size = 18, className = "" }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
      aria-hidden="true"
    >
      {PATHS[name] || PATHS.overview}
    </svg>
  );
}
