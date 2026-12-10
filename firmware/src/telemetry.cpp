#include "telemetry.h"

#include <WiFi.h>
#include <esp_system.h>
#include <esp_wifi.h>

#include "arp_scanner.h"
#include "config_store.h"
#include "led_indicator.h"
#include "netmon_state.h"
#include "version.h"

static String macToString(const uint8_t *mac) {
  char buf[18];
  snprintf(buf, sizeof(buf), "%02x:%02x:%02x:%02x:%02x:%02x",
           mac[0], mac[1], mac[2], mac[3], mac[4], mac[5]);
  return String(buf);
}

String netmonDeviceId() {
  uint8_t mac[6] = {0};
  esp_read_mac(mac, ESP_MAC_WIFI_STA);
  return "esp32-" + macToString(mac);
}

static const char *resetReasonStr() {
  switch (esp_reset_reason()) {
    case ESP_RST_POWERON: return "poweron";
    case ESP_RST_EXT: return "external";
    case ESP_RST_SW: return "software";
    case ESP_RST_PANIC: return "panic";
    case ESP_RST_INT_WDT: return "int_wdt";
    case ESP_RST_TASK_WDT: return "task_wdt";
    case ESP_RST_WDT: return "wdt";
    case ESP_RST_DEEPSLEEP: return "deepsleep";
    case ESP_RST_BROWNOUT: return "brownout";
    case ESP_RST_SDIO: return "sdio";
    default: return "unknown";
  }
}

static void addWifi(JsonObject w, const WifiInfo &info) {
  w["connected"] = info.connected;
  // Wrap char arrays in String: ArduinoJson copies Strings into its pool but
  // would otherwise keep a pointer to memory that can go out of scope.
  w["ssid"] = String(info.ssid);
  w["bssid"] = String(info.bssid);
  w["ip"] = info.ip.toString();
  w["gateway"] = info.gateway.toString();
  w["dns1"] = info.dns1.toString();
  w["dns2"] = info.dns2.toString();
  w["rssi"] = info.rssi;
}

static void addCounters(JsonObject c, const CounterInfo &info) {
  c["available"] = info.available;
  if (info.available) {
    c["rx_bytes"] = info.rx_bytes;
    c["tx_bytes"] = info.tx_bytes;
    c["rx_packets"] = info.rx_packets;
    c["tx_packets"] = info.tx_packets;
  }
}

static void addHealth(JsonObject h, const HealthInfo &info) {
  h["uptime_s"] = info.uptime_s;
  h["free_heap"] = info.free_heap;
  h["min_free_heap"] = info.min_free_heap;
  h["reset_reason"] = String(info.reset_reason);
  h["wifi_reconnects"] = info.wifi_reconnects;
  h["backend_posts_ok"] = info.backend_posts_ok;
  h["backend_posts_fail"] = info.backend_posts_fail;
  h["last_error"] = String(info.last_error);
}

void buildTelemetry(JsonDocument &doc, bool include_devices) {
  const WifiInfo wifi = g_state.getWifiInfo();
  const CounterInfo counters = g_state.getCounters();
  const HealthInfo health = g_state.getHealth();

  doc["device_id"] = netmonDeviceId();
  doc["name"] = g_config.deviceName();
  doc["fw"] = FW_VERSION;
  doc["model"] = ESP.getChipModel();
  doc["uptime_s"] = health.uptime_s;
  doc["boot_reset_reason"] = resetReasonStr();
  doc["sample_interval_ms"] = g_config.sampleIntervalMs();

  JsonObject w = doc["wifi"].to<JsonObject>();
  addWifi(w, wifi);

  JsonObject c = doc["counters"].to<JsonObject>();
  addCounters(c, counters);

  JsonObject h = doc["health"].to<JsonObject>();
  addHealth(h, health);

  if (include_devices) {
    JsonArray arr = doc["devices"].to<JsonArray>();
    DeviceList list = g_state.getDevices();
    const uint32_t now = millis();
    for (size_t i = 0; i < list.count; ++i) {
      const uint32_t age_s = (now - list.items[i].last_seen_ms) / 1000UL;
      if (age_s > 600) continue;  // only recent neighbours in the presence feed
      JsonObject d = arr.add<JsonObject>();
      d["mac"] = macToString(list.items[i].mac);
      d["ip"] = list.items[i].ip.toString();
      d["last_seen_s"] = age_s;
    }
  }
}

void buildStatus(JsonDocument &doc) {
  buildTelemetry(doc, true);
  doc["backend_url"] = g_config.backendUrl();
  doc["sample_interval_ms"] = g_config.sampleIntervalMs();
  doc["scan_interval_ms"] = g_config.scanIntervalMs();
  const uint32_t age = g_scanner.lastScanAgeMs();
  doc["last_arp_scan_age_s"] = (age == UINT32_MAX) ? -1 : (int32_t)(age / 1000UL);
  doc["api_port"] = 80;
  doc["build"] = FW_BUILD;
  JsonObject led = doc["led"].to<JsonObject>();
  led["state"] = g_led.stateName();
  led["blue_pin"] = LED_BLUE_PIN;
  led["red_pin"] = LED_RED_PIN;
}
