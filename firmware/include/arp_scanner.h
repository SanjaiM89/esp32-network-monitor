#pragma once

#include <Arduino.h>

// Discovers LAN neighbours by forcing ARP resolution for every host in the
// subnet and reading lwIP's ARP table. ARP is layer-2, so this finds devices
// on the same broadcast domain regardless of whether they respond to ping.
class ArpScanner {
 public:
  void begin();
  void start();   // spawns the scanning task
  void scanNow(); // request an immediate scan
  uint32_t lastScanAgeMs() const;

 private:
  static void taskEntry(void *arg);
  void taskLoop();
  void scanSubnet();

  TaskHandle_t task_ = nullptr;
  volatile bool scan_requested_ = false;
  volatile uint32_t last_scan_ms_ = 0;
};

extern ArpScanner g_scanner;
