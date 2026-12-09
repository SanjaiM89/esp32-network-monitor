#include "wifi_manager.h"

#include <DNSServer.h>
#include <WebServer.h>
#include <WiFi.h>

#include "config_store.h"
#include "netmon_state.h"
#include "version.h"

WifiManager g_wifi;

static DNSServer dns_server;
static WebServer portal(80);
static bool dns_started = false;

bool WifiManager::connected() const {
  return WiFi.status() == WL_CONNECTED;
}

void WifiManager::begin() {
  WiFi.persistent(false);
  WiFi.setAutoReconnect(true);
  // Modem sleep stays enabled: this board browns out with the radio at full
  // power on weak USB supplies, and the monitor does not need low latency.
  WiFi.setSleep(true);

  if (!g_config.configured()) {
    startPortal();
    return;
  }
  connectStation();
}

void WifiManager::connectStation() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(g_config.ssid().c_str(), g_config.wifiPassword().c_str());
  // Limited TX power keeps peak current within what the USB port can supply.
  WiFi.setTxPower(WIFI_POWER_11dBm);

  const uint32_t start = millis();
  while (millis() - start < 20000UL && WiFi.status() != WL_CONNECTED) {
    delay(250);
  }
  if (WiFi.status() == WL_CONNECTED) {
    failures_ = 0;
    attempt_delay_ms_ = 5000;
    Serial.printf("[wifi] connected to %s, ip=%s rssi=%d\n",
                  WiFi.SSID().c_str(), WiFi.localIP().toString().c_str(), WiFi.RSSI());
    publishInfo();
  } else {
    ++failures_;
    last_attempt_ms_ = millis();
    g_state.setLastError("wifi connect failed");
    if (failures_ >= 3) startPortal();
  }
}

void WifiManager::publishInfo() {
  WifiInfo info;
  info.connected = connected();
  if (info.connected) {
    strncpy(info.ssid, WiFi.SSID().c_str(), sizeof(info.ssid) - 1);
    String bssid = WiFi.BSSIDstr();
    strncpy(info.bssid, bssid.c_str(), sizeof(info.bssid) - 1);
    info.ip = WiFi.localIP();
    info.gateway = WiFi.gatewayIP();
    info.dns1 = WiFi.dnsIP(0);
    info.dns2 = WiFi.dnsIP(1);
    info.rssi = WiFi.RSSI();
  }
  g_state.setWifiInfo(info);
}

void WifiManager::loop() {
  if (portal_active_) {
    portalLoop();
    return;
  }

  if (connected()) {
    if (millis() - last_publish_ms_ > 5000 || last_publish_ms_ == 0) {
      last_publish_ms_ = millis();
      publishInfo();
    }
    return;
  }

  // Reconnect with capped exponential backoff.
  if (millis() - last_attempt_ms_ > attempt_delay_ms_) {
    Serial.println("[wifi] reconnecting...");
    g_state.bumpWifiReconnects();
    WiFi.disconnect();
    WiFi.begin(g_config.ssid().c_str(), g_config.wifiPassword().c_str());
    last_attempt_ms_ = millis();
    attempt_delay_ms_ *= 2;
    if (attempt_delay_ms_ > 60000UL) attempt_delay_ms_ = 60000UL;
    publishInfo();
  }
}

void WifiManager::startPortal() {
  if (portal_active_) return;
  portal_active_ = true;
  portal_started_ms_ = millis();
  Serial.println("[wifi] starting captive portal: " AP_SETUP_SSID);

  WiFi.disconnect(true);
  WiFi.mode(WIFI_AP);
  WiFi.softAP(AP_SETUP_SSID);
  delay(200);
  dns_server.start(53, "*", WiFi.softAPIP());
  dns_started = true;

  if (!portal_server_started_) {
    portal.on("/", HTTP_GET, []() {
      String html = F(
          "<!doctype html><html><head><meta charset='utf-8'>"
          "<meta name='viewport' content='width=device-width,initial-scale=1'>"
          "<title>ESP32 NetMon Setup</title><style>"
          "body{font-family:system-ui,sans-serif;background:#0b1220;color:#e6edf7;"
          "display:flex;justify-content:center;padding:24px}"
          "form{background:#131c2e;padding:24px;border-radius:12px;max-width:420px;width:100%}"
          "h2{margin-top:0}label{display:block;margin:14px 0 6px;font-size:14px;color:#9fb0c8}"
          "input{width:100%;padding:10px;border-radius:8px;border:1px solid #2a3a55;"
          "background:#0b1220;color:#e6edf7;box-sizing:border-box}"
          "button{margin-top:20px;width:100%;padding:12px;border:0;border-radius:8px;"
          "background:#3b82f6;color:white;font-size:16px;font-weight:600}"
          "</style></head><body><form method='POST' action='/save'>"
          "<h2>ESP32 Network Monitor</h2>"
          "<p style='color:#9fb0c8;font-size:14px'>Connect the device to your Wi-Fi "
          "and point it at the monitoring backend.</p>"
          "<label>Wi-Fi SSID</label><input name='ssid' required>"
          "<label>Wi-Fi password</label><input name='pass' type='password'>"
          "<label>Backend URL</label><input name='backend' placeholder='http://192.168.1.10:8000'>"
          "<label>API token</label><input name='token'>"
          "<label>Device name</label><input name='name' value='esp32-netmon'>"
          "<button type='submit'>Save &amp; reboot</button></form></body></html>");
      portal.send(200, "text/html", html);
    });

    portal.on("/save", HTTP_POST, []() {
      String ssid = portal.arg("ssid");
      String pass = portal.arg("pass");
      if (ssid.length() == 0) {
        portal.send(400, "text/plain", "SSID required");
        return;
      }
      g_config.setWifi(ssid, pass);
      g_config.setBackend(portal.arg("backend"), portal.arg("token"));
      g_config.setDeviceName(portal.arg("name"));
      g_config.save();
      portal.send(200, "text/html",
                  "<h3>Saved. Rebooting...</h3>");
      delay(1500);
      ESP.restart();
    });

    // Captive-portal catch-all
    portal.onNotFound([]() {
      portal.sendHeader("Location", "http://" + WiFi.softAPIP().toString() + "/");
      portal.send(302, "text/plain", "");
    });

    portal.begin();
    portal_server_started_ = true;
  }
}

void WifiManager::stopPortal() {
  if (!portal_active_) return;
  if (portal_server_started_) {
    portal.stop();
    portal_server_started_ = false;
  }
  if (dns_started) {
    dns_server.stop();
    dns_started = false;
  }
  WiFi.softAPdisconnect(true);
  portal_active_ = false;
}

void WifiManager::portalLoop() {
  dns_server.processNextRequest();
  portal.handleClient();

  if (millis() - portal_started_ms_ > AP_SETUP_TIMEOUT) {
    Serial.println("[wifi] portal timeout, retrying station mode");
    stopPortal();
    failures_ = 0;
    connectStation();
  }
}
