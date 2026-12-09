#include "config_store.h"

#include <Preferences.h>

#include "version.h"

#if __has_include("secrets.h")
#include "secrets.h"
#define NETMON_HAS_SECRETS 1
#endif

#ifndef SECRET_WIFI_SSID
#define SECRET_WIFI_SSID ""
#define SECRET_WIFI_PASS ""
#define SECRET_BACKEND_URL ""
#define SECRET_API_TOKEN ""
#define SECRET_DEVICE_NAME "esp32-netmon"
#endif

ConfigStore g_config;

static Preferences prefs;
static bool prefs_open = false;

static uint32_t clampInterval(uint32_t v, uint32_t lo, uint32_t hi, uint32_t dflt) {
  if (v < lo || v > hi) return dflt;
  return v;
}

void ConfigStore::begin() {
  if (!mutex_) mutex_ = xSemaphoreCreateMutex();
  prefs_open = prefs.begin("netmon", false);
  load();
}

void ConfigStore::load() {
  if (!prefs_open) return;
  auto getStr = [](const char *key, const char *dflt) {
    return prefs.isKey(key) ? prefs.getString(key) : String(dflt);
  };
  xSemaphoreTake(mutex_, portMAX_DELAY);
  ssid_ = getStr("ssid", SECRET_WIFI_SSID);
  wifi_pass_ = getStr("wifi_pass", SECRET_WIFI_PASS);
  backend_url_ = getStr("backend", SECRET_BACKEND_URL);
  api_token_ = getStr("token", SECRET_API_TOKEN);
  device_name_ = getStr("name", SECRET_DEVICE_NAME);
  sample_ms_ = clampInterval(prefs.getUInt("sample_ms", DEFAULT_SAMPLE_INTERVAL_MS),
                             MIN_SAMPLE_INTERVAL_MS, MAX_SAMPLE_INTERVAL_MS,
                             DEFAULT_SAMPLE_INTERVAL_MS);
  scan_ms_ = prefs.getUInt("scan_ms", DEFAULT_SCAN_INTERVAL_MS);
  if (scan_ms_ < 5000) scan_ms_ = DEFAULT_SCAN_INTERVAL_MS;
  xSemaphoreGive(mutex_);
}

bool ConfigStore::save() {
  if (!prefs_open) return false;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  prefs.putString("ssid", ssid_);
  prefs.putString("wifi_pass", wifi_pass_);
  prefs.putString("backend", backend_url_);
  prefs.putString("token", api_token_);
  prefs.putString("name", device_name_);
  prefs.putUInt("sample_ms", sample_ms_);
  prefs.putUInt("scan_ms", scan_ms_);
  xSemaphoreGive(mutex_);
  return true;
}

String ConfigStore::ssid() {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  String v = ssid_;
  xSemaphoreGive(mutex_);
  return v;
}

String ConfigStore::wifiPassword() {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  String v = wifi_pass_;
  xSemaphoreGive(mutex_);
  return v;
}

String ConfigStore::backendUrl() {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  String v = backend_url_;
  xSemaphoreGive(mutex_);
  return v;
}

String ConfigStore::apiToken() {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  String v = api_token_;
  xSemaphoreGive(mutex_);
  return v;
}

String ConfigStore::deviceName() {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  String v = device_name_;
  xSemaphoreGive(mutex_);
  return v;
}

uint32_t ConfigStore::sampleIntervalMs() {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  uint32_t v = sample_ms_;
  xSemaphoreGive(mutex_);
  return v;
}

uint32_t ConfigStore::scanIntervalMs() {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  uint32_t v = scan_ms_;
  xSemaphoreGive(mutex_);
  return v;
}

bool ConfigStore::configured() {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  bool v = ssid_.length() > 0;
  xSemaphoreGive(mutex_);
  return v;
}

void ConfigStore::setWifi(const String &ssid, const String &password) {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  ssid_ = ssid;
  wifi_pass_ = password;
  xSemaphoreGive(mutex_);
}

void ConfigStore::setBackend(const String &url, const String &token) {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  backend_url_ = url;
  api_token_ = token;
  xSemaphoreGive(mutex_);
}

void ConfigStore::setDeviceName(const String &name) {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  device_name_ = name.length() ? name : "esp32-netmon";
  xSemaphoreGive(mutex_);
}

void ConfigStore::setIntervals(uint32_t sample_ms, uint32_t scan_ms) {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  sample_ms_ = clampInterval(sample_ms, MIN_SAMPLE_INTERVAL_MS, MAX_SAMPLE_INTERVAL_MS,
                             DEFAULT_SAMPLE_INTERVAL_MS);
  if (scan_ms >= 5000) scan_ms_ = scan_ms;
  xSemaphoreGive(mutex_);
}

void ConfigStore::clear() {
  xSemaphoreTake(mutex_, portMAX_DELAY);
  ssid_ = "";
  wifi_pass_ = "";
  backend_url_ = "";
  api_token_ = "";
  device_name_ = "esp32-netmon";
  sample_ms_ = DEFAULT_SAMPLE_INTERVAL_MS;
  scan_ms_ = DEFAULT_SCAN_INTERVAL_MS;
  if (prefs_open) prefs.clear();
  xSemaphoreGive(mutex_);
}
