#pragma once

#include <Arduino.h>

// Measures the ESP32's own IP-layer traffic by wrapping the lwIP netif
// input/output hooks. This is an exact byte count for traffic carried by the
// ESP32's Wi-Fi interface (IPv4/IPv6 only; 802.11 overhead excluded).
//
// It does NOT and cannot measure other devices' traffic: see
// docs/architecture.md for what is measurable from a Wi-Fi client.
class TrafficCounters {
 public:
  void install();
  void poll();  // publishes a snapshot into the shared state

 private:
  bool installed_ = false;
  uint32_t last_publish_ms_ = 0;
};

extern TrafficCounters g_counters;

// Totals since boot (monotonic; reset only on reboot).
uint64_t countersRxBytes();
uint64_t countersTxBytes();
uint32_t countersRxPackets();
uint32_t countersTxPackets();
