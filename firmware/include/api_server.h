#pragma once

#include <Arduino.h>
#include <WebServer.h>

// Local HTTP API exposed by the ESP32 itself.
class ApiServer {
 public:
  void begin();
  void loop();

 private:
  void handleStatus();
  void handleDevices();
  void handleGetConfig();
  void handlePostConfig();
  void handleScan();
  void handleReboot();
  void handleOtaUpload();
  void handleOtaFinish();
  bool authorized();

  WebServer server_{80};
  bool ota_error_ = false;
};

extern ApiServer g_api;
