#include "netmon_state.h"

#include <cstring>

NetMonState g_state;

void NetMonState::begin() {
  mutex_ = xSemaphoreCreateMutex();
  health_.free_heap = ESP.getFreeHeap();
  health_.min_free_heap = ESP.getMinFreeHeap();
  strncpy(health_.reset_reason, "unknown", sizeof(health_.reset_reason) - 1);
}

void NetMonState::setWifiInfo(const WifiInfo &info) {
  if (!mutex_) return;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  wifi_ = info;
  xSemaphoreGive(mutex_);
}

WifiInfo NetMonState::getWifiInfo() {
  WifiInfo out;
  if (!mutex_) return out;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  out = wifi_;
  xSemaphoreGive(mutex_);
  return out;
}

void NetMonState::setCounters(const CounterInfo &c) {
  if (!mutex_) return;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  counters_ = c;
  xSemaphoreGive(mutex_);
}

CounterInfo NetMonState::getCounters() {
  CounterInfo out;
  if (!mutex_) return out;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  out = counters_;
  xSemaphoreGive(mutex_);
  return out;
}

void NetMonState::mergeDevices(const DeviceRecord *records, size_t count) {
  if (!mutex_) return;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  const uint32_t now = millis();
  for (size_t i = 0; i < count; ++i) {
    const DeviceRecord &r = records[i];
    int found = -1;
    for (size_t j = 0; j < devices_.count; ++j) {
      if (memcmp(devices_.items[j].mac, r.mac, 6) == 0) {
        found = (int)j;
        break;
      }
    }
    if (found >= 0) {
      devices_.items[found].ip = r.ip;
      devices_.items[found].last_seen_ms = now;
    } else if (devices_.count < NETMON_MAX_DEVICES) {
      DeviceRecord &slot = devices_.items[devices_.count++];
      slot = r;
      slot.first_seen_ms = now;
      slot.last_seen_ms = now;
    }
  }
  // Drop entries unseen for 24h to bound the table.
  size_t out = 0;
  for (size_t j = 0; j < devices_.count; ++j) {
    if (now - devices_.items[j].last_seen_ms < 24UL * 3600UL * 1000UL) {
      devices_.items[out++] = devices_.items[j];
    }
  }
  devices_.count = out;
  xSemaphoreGive(mutex_);
}

DeviceList NetMonState::getDevices() {
  DeviceList out;
  if (!mutex_) return out;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  out = devices_;
  xSemaphoreGive(mutex_);
  return out;
}

void NetMonState::bumpWifiReconnects() {
  if (!mutex_) return;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  ++wifi_reconnects_;
  xSemaphoreGive(mutex_);
}

void NetMonState::bumpBackendResult(bool ok) {
  if (!mutex_) return;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  if (ok) ++backend_ok_; else ++backend_fail_;
  xSemaphoreGive(mutex_);
}

void NetMonState::setLastError(const char *error) {
  if (!mutex_) return;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  strncpy(health_.last_error, error, sizeof(health_.last_error) - 1);
  health_.last_error[sizeof(health_.last_error) - 1] = 0;
  xSemaphoreGive(mutex_);
}

HealthInfo NetMonState::getHealth() {
  HealthInfo out;
  if (!mutex_) return out;
  xSemaphoreTake(mutex_, portMAX_DELAY);
  out = health_;
  out.uptime_s = millis() / 1000UL;
  out.free_heap = ESP.getFreeHeap();
  out.min_free_heap = ESP.getMinFreeHeap();
  out.wifi_reconnects = wifi_reconnects_;
  out.backend_posts_ok = backend_ok_;
  out.backend_posts_fail = backend_fail_;
  xSemaphoreGive(mutex_);
  return out;
}
