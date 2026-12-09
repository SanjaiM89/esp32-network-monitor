#pragma once

#include <Arduino.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>

// Persistent configuration stored in NVS. Accessors are mutex-protected
// because the HTTP API, the captive portal and the uploader task share it.
class ConfigStore {
 public:
  void begin();
  void load();
  bool save();

  String ssid();
  String wifiPassword();
  String backendUrl();
  String apiToken();
  String deviceName();
  uint32_t sampleIntervalMs();
  uint32_t scanIntervalMs();
  bool configured();

  void setWifi(const String &ssid, const String &password);
  void setBackend(const String &url, const String &token);
  void setDeviceName(const String &name);
  void setIntervals(uint32_t sample_ms, uint32_t scan_ms);
  void clear();

 private:
  SemaphoreHandle_t mutex_ = nullptr;
  String ssid_, wifi_pass_, backend_url_, api_token_, device_name_;
  uint32_t sample_ms_ = 2000;
  uint32_t scan_ms_ = 20000;
};

extern ConfigStore g_config;
