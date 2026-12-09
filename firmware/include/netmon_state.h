#pragma once

#include <Arduino.h>
#include <IPAddress.h>
#include <freertos/FreeRTOS.h>
#include <freertos/semphr.h>

#define NETMON_MAX_DEVICES 64

struct DeviceRecord {
  uint8_t mac[6];
  IPAddress ip;
  uint32_t first_seen_ms;
  uint32_t last_seen_ms;
};

struct WifiInfo {
  bool connected = false;
  char ssid[33] = {0};
  char bssid[18] = {0};
  IPAddress ip;
  IPAddress gateway;
  IPAddress dns1;
  IPAddress dns2;
  int32_t rssi = 0;
};

struct CounterInfo {
  bool available = false;
  uint64_t rx_bytes = 0;
  uint64_t tx_bytes = 0;
  uint32_t rx_packets = 0;
  uint32_t tx_packets = 0;
};

struct HealthInfo {
  uint32_t uptime_s = 0;
  uint32_t free_heap = 0;
  uint32_t min_free_heap = 0;
  char reset_reason[24] = {0};
  uint32_t wifi_reconnects = 0;
  uint32_t backend_posts_ok = 0;
  uint32_t backend_posts_fail = 0;
  char last_error[80] = {0};
};

struct DeviceList {
  size_t count = 0;
  DeviceRecord items[NETMON_MAX_DEVICES];
};

// Thread-safe holder of the data shared between the Wi-Fi stack, the ARP
// scanner, the HTTP API and the backend uploader.
class NetMonState {
 public:
  void begin();

  void setWifiInfo(const WifiInfo &info);
  WifiInfo getWifiInfo();

  void setCounters(const CounterInfo &c);
  CounterInfo getCounters();

  // Merge a batch of ARP results (by MAC), refreshing last-seen.
  void mergeDevices(const DeviceRecord *records, size_t count);
  DeviceList getDevices();

  void bumpWifiReconnects();
  void bumpBackendResult(bool ok);
  void setLastError(const char *error);
  HealthInfo getHealth();

 private:
  SemaphoreHandle_t mutex_ = nullptr;
  WifiInfo wifi_;
  CounterInfo counters_;
  DeviceList devices_;
  HealthInfo health_;
  uint32_t wifi_reconnects_ = 0;
  uint32_t backend_ok_ = 0;
  uint32_t backend_fail_ = 0;
};

extern NetMonState g_state;
