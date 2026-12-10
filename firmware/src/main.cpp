#include <Arduino.h>
#include <ESPmDNS.h>
#include <WiFi.h>
#include <esp_task_wdt.h>
#include <soc/rtc_cntl_reg.h>

#include "api_server.h"
#include "arp_scanner.h"
#include "backend_client.h"
#include "config_store.h"
#include "led_indicator.h"
#include "netmon_state.h"
#include "telemetry.h"
#include "traffic_counters.h"
#include "version.h"
#include "wifi_manager.h"

static bool services_started = false;

static void startServices() {
  if (services_started) return;
  Serial.println("[app] starting services");
  g_counters.install();
  g_api.begin();
  g_scanner.start();
  g_backend.start();
  if (MDNS.begin("esp32-netmon")) {
    MDNS.addService("http", "tcp", 80);
  }
  services_started = true;
}

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.printf("\n%s v%s (%s)\n", FW_NAME, FW_VERSION, FW_BUILD);

#ifdef NETMON_RELAX_BROWNOUT
  // Workaround for marginal USB supplies on some dev boards: the Wi-Fi
  // calibration peak trips the detector even though the board runs fine.
  // Prefer a better USB port/cable; see docs/installation.md.
  WRITE_PERI_REG(RTC_CNTL_BROWN_OUT_REG, 0);
#endif

  g_state.begin();
  g_config.begin();
  g_led.begin();
  g_wifi.begin();

  if (g_wifi.connected()) {
    startServices();
  }

  // Task watchdog: the loop task must check in; HTTP OTA resets it manually.
  esp_task_wdt_init(60, true);
  esp_task_wdt_add(NULL);
}

void loop() {
  esp_task_wdt_reset();
  g_wifi.loop();
  g_led.update(g_wifi.connected(), g_backend.lastPostOk());

  if (g_wifi.connected() && !services_started) {
    startServices();
  }
  if (services_started) {
    g_api.loop();
    g_counters.poll();
  }
  delay(2);
}
