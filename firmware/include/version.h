#pragma once

#define FW_NAME    "ESP32 Network Monitor"
#define FW_VERSION "1.0.0"
#define FW_BUILD   __DATE__ " " __TIME__

// Defaults (overridable from NVS / captive portal)
#define DEFAULT_SAMPLE_INTERVAL_MS 2000
#define DEFAULT_SCAN_INTERVAL_MS   20000
#define MIN_SAMPLE_INTERVAL_MS     1000
#define MAX_SAMPLE_INTERVAL_MS     5000

#define AP_SETUP_SSID      "ESP32-NetMon-Setup"
#define AP_SETUP_TIMEOUT   (10UL * 60UL * 1000UL)  // 10 minutes
