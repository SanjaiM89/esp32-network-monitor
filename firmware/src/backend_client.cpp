#include "backend_client.h"

#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>

#include "config_store.h"
#include "netmon_state.h"
#include "telemetry.h"

BackendClient g_backend;

void BackendClient::start() {
  if (task_) return;
  xTaskCreatePinnedToCore(taskEntry, "backend_post", 8192, this, 1, &task_, 0);
}

void BackendClient::taskEntry(void *arg) {
  static_cast<BackendClient *>(arg)->taskLoop();
}

void BackendClient::taskLoop() {
  uint32_t posts = 0;
  for (;;) {
    const uint32_t interval = g_config.sampleIntervalMs();
    if (WiFi.status() == WL_CONNECTED && g_config.backendUrl().length() > 0) {
      // The device list changes slowly; send it every 10th sample to keep
      // the monitor's own traffic small.
      include_devices_next_ = (posts % 10) == 0;
      last_ok_ = postSample();
      g_state.bumpBackendResult(last_ok_);
      ++posts;
    }
    vTaskDelay(pdMS_TO_TICKS(interval));
  }
}

bool BackendClient::postSample() {
  JsonDocument doc;
  buildTelemetry(doc, include_devices_next_);

  String payload;
  payload.reserve(4096);
  serializeJson(doc, payload);

  String url = g_config.backendUrl();
  if (!url.endsWith("/")) url += "/";
  url += "api/esp32/sample";

  HTTPClient http;
  http.setTimeout(4000);
  http.setConnectTimeout(3000);
  if (!http.begin(url)) {
    g_state.setLastError("backend url invalid");
    return false;
  }
  http.addHeader("Content-Type", "application/json");
  if (g_config.apiToken().length()) {
    http.addHeader("X-Auth-Token", g_config.apiToken());
  }
  const int code = http.POST(payload);
  http.end();

  if (code >= 200 && code < 300) return true;
  char msg[64];
  snprintf(msg, sizeof(msg), "backend http %d", code);
  g_state.setLastError(msg);
  return false;
}
