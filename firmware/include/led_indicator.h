#pragma once

#include <Arduino.h>

// Onboard status LED patterns.
//
// ESP32 DevKit boards usually have one blue LED on GPIO2. If your board has a
// second (red) LED or an RGB LED with separate pins, set LED_RED_PIN below.
// Without a red LED the patterns are expressed with blue blink rates instead.
#define LED_BLUE_PIN 2
#define LED_RED_PIN  (-1)  // -1 = not present
#define LED_ACTIVE_HIGH 1

class LedIndicator {
 public:
  void begin();
  // Call from the main loop; non-blocking.
  void update(bool wifi_connected, bool backend_ok);
  const char *stateName() const;

 private:
  void write(bool blue_on, bool red_on);
  void setState(const char *name);

  bool wifi_connected_ = false;
  bool backend_ok_ = true;
  bool last_backend_ok_ = true;
  bool was_connected_ = false;
  uint32_t connected_since_ms_ = 0;
  uint32_t backend_change_ms_ = 0;
  const char *state_ = "offline";
};

extern LedIndicator g_led;
