#include "api_server.h"

#include <ArduinoJson.h>
#include <Update.h>
#include <esp_task_wdt.h>

#include "arp_scanner.h"
#include "config_store.h"
#include "netmon_state.h"
#include "telemetry.h"

ApiServer g_api;

void ApiServer::begin() {
  server_.enableCORS(true);
  // WebServer only captures Authorization by default; register our token header.
  static const char *headerKeys[] = {"X-Auth-Token"};
  server_.collectHeaders(headerKeys, 1);

  server_.on("/", HTTP_GET, [this]() {
    server_.send(200, "text/plain",
                 "ESP32 Network Monitor API. See /api/v1/status");
  });

  server_.on("/api/v1/status", HTTP_GET, [this]() { handleStatus(); });
  server_.on("/api/v1/devices", HTTP_GET, [this]() { handleDevices(); });
  server_.on("/api/v1/config", HTTP_GET, [this]() { handleGetConfig(); });
  server_.on("/api/v1/config", HTTP_POST, [this]() { handlePostConfig(); });
  server_.on("/api/v1/scan", HTTP_POST, [this]() { handleScan(); });
  server_.on("/api/v1/reboot", HTTP_POST, [this]() { handleReboot(); });
  server_.on("/api/v1/ota", HTTP_POST, [this]() { handleOtaFinish(); },
             [this]() { handleOtaUpload(); });

  server_.onNotFound([this]() {
    JsonDocument doc;
    doc["error"] = "not found";
    String out;
    serializeJson(doc, out);
    server_.send(404, "application/json", out);
  });

  server_.begin();
  Serial.println("[api] HTTP API on port 80");
}

void ApiServer::loop() { server_.handleClient(); }

bool ApiServer::authorized() {
  const String configured = g_config.apiToken();
  if (configured.length() == 0) return false;
  String supplied = server_.header("X-Auth-Token");
  if (supplied.length() == 0) supplied = server_.arg("token");
  return supplied == configured;
}

static void sendDoc(WebServer &server, int code, JsonDocument &doc) {
  String out;
  serializeJson(doc, out);
  server.sendHeader("Cache-Control", "no-store");
  server.send(code, "application/json", out);
}

void ApiServer::handleStatus() {
  JsonDocument doc;
  buildStatus(doc);
  sendDoc(server_, 200, doc);
}

void ApiServer::handleDevices() {
  JsonDocument doc;
  DeviceList list = g_state.getDevices();
  JsonArray arr = doc["devices"].to<JsonArray>();
  const uint32_t now = millis();
  for (size_t i = 0; i < list.count; ++i) {
    JsonObject d = arr.add<JsonObject>();
    char mac[18];
    const uint8_t *m = list.items[i].mac;
    snprintf(mac, sizeof(mac), "%02x:%02x:%02x:%02x:%02x:%02x",
             m[0], m[1], m[2], m[3], m[4], m[5]);
    d["mac"] = mac;
    d["ip"] = list.items[i].ip.toString();
    d["last_seen_s"] = (now - list.items[i].last_seen_ms) / 1000UL;
  }
  doc["count"] = list.count;
  sendDoc(server_, 200, doc);
}

void ApiServer::handleGetConfig() {
  if (!authorized()) {
    JsonDocument doc;
    doc["error"] = "unauthorized";
    sendDoc(server_, 401, doc);
    return;
  }
  JsonDocument doc;
  doc["ssid"] = g_config.ssid();
  doc["backend_url"] = g_config.backendUrl();
  doc["device_name"] = g_config.deviceName();
  doc["sample_interval_ms"] = g_config.sampleIntervalMs();
  doc["scan_interval_ms"] = g_config.scanIntervalMs();
  doc["api_token_set"] = g_config.apiToken().length() > 0;
  sendDoc(server_, 200, doc);
}

void ApiServer::handlePostConfig() {
  if (!authorized()) {
    JsonDocument doc;
    doc["error"] = "unauthorized";
    sendDoc(server_, 401, doc);
    return;
  }
  JsonDocument doc;
  deserializeJson(doc, server_.arg("plain"));
  bool reboot = false;

  if (doc["device_name"].is<const char *>())
    g_config.setDeviceName(doc["device_name"].as<String>());
  if (doc["backend_url"].is<const char *>())
    g_config.setBackend(doc["backend_url"].as<String>(), g_config.apiToken());
  if (doc["api_token"].is<const char *>())
    g_config.setBackend(g_config.backendUrl(), doc["api_token"].as<String>());
  if (doc["ssid"].is<const char *>()) {
    String pass = doc["wifi_password"] | "";
    g_config.setWifi(doc["ssid"].as<String>(), pass);
    reboot = true;
  }
  const uint32_t sample = doc["sample_interval_ms"] | g_config.sampleIntervalMs();
  const uint32_t scan = doc["scan_interval_ms"] | g_config.scanIntervalMs();
  g_config.setIntervals(sample, scan);
  g_config.save();

  JsonDocument out;
  out["ok"] = true;
  out["reboot_required"] = reboot;
  sendDoc(server_, 200, out);
  if (reboot) {
    delay(500);
    ESP.restart();
  }
}

void ApiServer::handleScan() {
  if (!authorized()) {
    JsonDocument doc;
    doc["error"] = "unauthorized";
    sendDoc(server_, 401, doc);
    return;
  }
  g_scanner.scanNow();
  JsonDocument doc;
  doc["ok"] = true;
  doc["message"] = "scan requested";
  sendDoc(server_, 200, doc);
}

void ApiServer::handleReboot() {
  if (!authorized()) {
    JsonDocument doc;
    doc["error"] = "unauthorized";
    sendDoc(server_, 401, doc);
    return;
  }
  JsonDocument doc;
  doc["ok"] = true;
  sendDoc(server_, 200, doc);
  delay(500);
  ESP.restart();
}

void ApiServer::handleOtaUpload() {
  HTTPUpload &upload = server_.upload();
  if (upload.status == UPLOAD_FILE_START) {
    ota_error_ = !authorized();
    if (ota_error_) {
      Serial.println("[ota] unauthorized upload rejected");
      return;
    }
    Serial.printf("[ota] receiving %s (%u bytes)\n", upload.filename.c_str(),
                  upload.totalSize);
    if (!Update.begin(UPDATE_SIZE_UNKNOWN)) {
      Update.printError(Serial);
      ota_error_ = true;
    }
  } else if (upload.status == UPLOAD_FILE_WRITE) {
    if (!ota_error_ && Update.write(upload.buf, upload.currentSize) != upload.currentSize) {
      Update.printError(Serial);
      ota_error_ = true;
    }
    esp_task_wdt_reset();
  } else if (upload.status == UPLOAD_FILE_END) {
    if (!ota_error_ && !Update.end(true)) {
      Update.printError(Serial);
      ota_error_ = true;
    }
  } else if (upload.status == UPLOAD_FILE_ABORTED) {
    Update.abort();
    ota_error_ = true;
  }
}

void ApiServer::handleOtaFinish() {
  JsonDocument doc;
  const bool ok = !ota_error_ && !Update.hasError();
  doc["ok"] = ok;
  if (!ok) doc["error"] = Update.hasError() ? Update.errorString() : "unauthorized";
  sendDoc(server_, ok ? 200 : 500, doc);
  if (ok) {
    delay(1000);
    ESP.restart();
  }
}
