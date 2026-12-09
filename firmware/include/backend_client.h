#pragma once

#include <Arduino.h>

// Periodically POSTs a telemetry sample (cumulative counters, device list,
// health) to the companion backend. Errors never block the rest of the device.
class BackendClient {
 public:
  void start();
  bool lastPostOk() const { return last_ok_; }

 private:
  static void taskEntry(void *arg);
  void taskLoop();
  bool postSample();

  TaskHandle_t task_ = nullptr;
  volatile bool last_ok_ = false;
  bool include_devices_next_ = true;
};

extern BackendClient g_backend;
