#pragma once

#include <Arduino.h>

// Manages station connection, automatic reconnection and the fallback
// captive portal used to provision an unconfigured device.
//
// Once configured, the device keeps retrying the saved network forever
// (capped backoff). It never leaves station mode on its own, so a router
// reboot or power outage always ends with the ESP32 rejoining the router.
class WifiManager {
 public:
  void begin();
  void loop();
  bool connected() const;
  bool portalActive() const { return portal_active_; }

 private:
  void beginSta();
  void publishInfo();
  void startPortal();
  void portalLoop();

  bool portal_active_ = false;
  bool portal_server_started_ = false;
  uint32_t last_attempt_ms_ = 0;
  uint32_t attempt_delay_ms_ = 10000;
  uint32_t portal_started_ms_ = 0;
  uint32_t last_publish_ms_ = 0;
  uint32_t failures_ = 0;
};

extern WifiManager g_wifi;
