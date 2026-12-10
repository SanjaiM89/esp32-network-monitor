#!/usr/bin/env node
/**
 * Optional: sync DHCP client names from a TP-Link router web UI into the
 * network monitor backend.
 *
 * The TP-Link web API is an encrypted vendor protocol; this tool drives the
 * official UI instead of reimplementing it. It is intentionally NOT part of
 * the Python backend and is not needed for metering.
 *
 * Requirements:
 *   npm install playwright && npx playwright install chromium
 *
 * Usage (from the project root):
 *   node scripts/tplink_sync.mjs            # only fills unnamed devices
 *   node scripts/tplink_sync.mjs --force    # overwrite existing names
 */
import fs from "node:fs";
import path from "node:path";
import { createRequire } from "node:module";

// CommonJS resolution so a local/global install (or NODE_PATH) works.
const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const env = Object.fromEntries(
  fs.readFileSync(path.join(ROOT, ".env"), "utf8")
    .split("\n")
    .filter((l) => l.includes("=") && !l.trim().startsWith("#"))
    .map((l) => [l.slice(0, l.indexOf("=")).trim(), l.slice(l.indexOf("=") + 1).trim()]),
);

const TP_URL = env.TPLINK_URL;
const TP_PASSWORD = env.TPLINK_PASSWORD;
const BACKEND = (env.BACKEND_URL || "http://localhost:8099").replace(/\/$/, "");
const FORCE = process.argv.includes("--force");

if (!TP_URL || !TP_PASSWORD) {
  console.error("Set TPLINK_URL and TPLINK_PASSWORD in .env");
  process.exit(1);
}

const macToColon = (mac) => mac.toLowerCase().replaceAll("-", ":");

async function backendDevices() {
  const res = await fetch(`${BACKEND}/api/devices`);
  if (!res.ok) throw new Error(`backend ${res.status}`);
  return (await res.json()).devices || [];
}

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1366, height: 900 } });

try {
  for (let i = 0; i < 3; i += 1) {
    try {
      await page.goto(TP_URL, { waitUntil: "commit", timeout: 30000 });
      break;
    } catch {
      /* retry */
    }
  }
  await page.waitForSelector('input[type="password"]', { timeout: 30000 });
  await page.locator('input[type="password"]:visible').first().fill(TP_PASSWORD);
  await page.locator('button:has-text("LOG IN"), a:has-text("LOG IN")').first().click();
  await page.waitForTimeout(4000);

  await page.locator("text=Internet").first().click({ timeout: 15000 });
  await page.waitForTimeout(1200);
  await page.locator("text=DHCP Server").first().click({ timeout: 15000 });
  await page.waitForTimeout(2000);

  const text = await page.innerText("body");
  const lines = text.split("\n").map((l) => l.trim()).filter(Boolean);
  const clients = [];
  const macRe = /^([0-9A-F]{2}-){5}[0-9A-F]{2}$/i;
  for (let i = 0; i < lines.length; i += 1) {
    if (macRe.test(lines[i])) {
      clients.push({ name: lines[i - 1] || "", mac: macToColon(lines[i]), ip: lines[i + 1] || "" });
    }
  }
  console.log(`TP-Link DHCP clients: ${clients.length}`);
  clients.forEach((c) => console.log(`  ${c.name || "?"}  ${c.mac}  ${c.ip}`));

  const known = await backendDevices();
  const byMac = new Map(known.map((d) => [d.mac.toLowerCase(), d]));
  let updated = 0;
  for (const c of clients) {
    const dev = byMac.get(c.mac);
    if (!dev) {
      console.log(`  skip ${c.mac}: not known to the backend yet`);
      continue;
    }
    if (!c.name) continue;
    if (dev.name && !FORCE) {
      console.log(`  keep ${c.mac}: already named "${dev.name}"`);
      continue;
    }
    const res = await fetch(`${BACKEND}/api/devices/${encodeURIComponent(c.mac)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name: c.name }),
    });
    if (res.ok) {
      updated += 1;
      console.log(`  renamed ${c.mac} -> ${c.name}`);
    } else {
      console.log(`  failed ${c.mac}: HTTP ${res.status}`);
    }
  }
  console.log(`done, ${updated} device(s) updated`);
} finally {
  await browser.close();
}
