#include "led_indicator.h"

#include <cstring>

LedIndicator g_led;

namespace {

void pinWrite(int pin, bool on) {
  if (pin < 0) return;
#if LED_ACTIVE_HIGH
  digitalWrite(pin, on ? HIGH : LOW);
#else
  digitalWrite(pin, on ? LOW : HIGH);
#endif
}

}  // namespace

void LedIndicator::begin() {
  if (LED_BLUE_PIN >= 0) {
    pinMode(LED_BLUE_PIN, OUTPUT);
    pinWrite(LED_BLUE_PIN, false);
  }
  if (LED_RED_PIN >= 0) {
    pinMode(LED_RED_PIN, OUTPUT);
    pinWrite(LED_RED_PIN, false);
  }
  backend_change_ms_ = millis();
  state_ = "offline";
}

void LedIndicator::write(bool blue_on, bool red_on) {
  pinWrite(LED_BLUE_PIN, blue_on);
  pinWrite(LED_RED_PIN, red_on);
}

const char *LedIndicator::stateName() const { return state_; }

void LedIndicator::setState(const char *name) {
  if (strcmp(state_, name) != 0) {
    state_ = name;
    Serial.printf("[led] %s\n", name);
  }
}

void LedIndicator::update(bool wifi_connected, bool backend_ok) {
  const uint32_t now = millis();
  const bool has_red = LED_RED_PIN >= 0;

  if (wifi_connected != was_connected_) {
    was_connected_ = wifi_connected;
    if (wifi_connected) connected_since_ms_ = now;
  }
  wifi_connected_ = wifi_connected;

  if (backend_ok != last_backend_ok_) {
    last_backend_ok_ = backend_ok;
    backend_change_ms_ = now;
  }
  backend_ok_ = backend_ok;

  if (!wifi_connected_) {
    // Not joined to the router: slow 1 Hz blink (red if the board has one).
    const bool on = (now / 500) % 2 == 0;
    write(has_red ? false : on, has_red ? on : false);
    setState("offline");
    return;
  }

  const uint32_t uptime_ms = now - connected_since_ms_;
  if (uptime_ms < 10000) {
    // Just connected: solid blue for 10 seconds.
    write(true, false);
    setState("connected");
    return;
  }

  const bool backend_stale = !backend_ok_ && (now - backend_change_ms_ > 10000);
  if (backend_stale) {
    // Wi-Fi is up but uploads keep failing: alternate red/blue, or fast blink.
    const bool phase = (now / 250) % 2 == 0;
    write(has_red ? !phase : phase, has_red ? phase : false);
    setState("degraded");
    return;
  }

  // Connected and reading data: double pulse every 10 seconds (heartbeat).
  const uint32_t phase = (uptime_ms - 10000) % 10000;
  const bool pulse = phase < 120 || (phase >= 240 && phase < 360);
  write(pulse, false);
  setState("active");
}
