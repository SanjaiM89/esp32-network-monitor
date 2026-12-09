#pragma once

#include <Arduino.h>

// Manages station connection, automatic reconnection and the fallback
// captive-portal used to provision Wi-Fi + backend settings.
class WifiManager {
 public:
  void begin();
  void loop();
  bool connected() const;

 private:
  void connectStation();
  void publishInfo();
  void startPortal();
  void stopPortal();
  void portalLoop();

  bool portal_active_ = false;
  bool portal_server_started_ = false;
  uint32_t last_attempt_ms_ = 0;
  uint32_t last_publish_ms_ = 0;
  uint32_t attempt_delay_ms_ = 5000;
  uint32_t portal_started_ms_ = 0;
  uint8_t failures_ = 0;
};

extern WifiManager g_wifi;
