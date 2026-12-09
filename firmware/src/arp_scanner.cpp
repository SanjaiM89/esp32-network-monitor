#include "arp_scanner.h"

#include <WiFi.h>
#include <esp_netif.h>
#include <esp_netif_net_stack.h>

#include "config_store.h"
#include "lwip/etharp.h"
#include "lwip/ip4_addr.h"
#include "lwip/netif.h"
#include "netmon_state.h"

ArpScanner g_scanner;

namespace {

constexpr size_t kChunk = 8;

struct ChunkResult {
  ip4_addr_t targets[kChunk];
  size_t target_count = 0;
  DeviceRecord found[16];
  size_t found_count = 0;
};

struct ScanCtx {
  ChunkResult *result;
  struct netif *netif;
};

esp_err_t scanChunkInTcpip(void *arg) {
  ScanCtx *ctx = static_cast<ScanCtx *>(arg);
  ChunkResult *r = ctx->result;

  for (size_t i = 0; i < r->target_count; ++i) {
    (void)etharp_request(ctx->netif, &r->targets[i]);
  }

  for (size_t i = 0; i < ARP_TABLE_SIZE && r->found_count < 16; ++i) {
    ip4_addr_t *ip = nullptr;
    struct netif *nf = nullptr;
    struct eth_addr *eth = nullptr;
    if (etharp_get_entry(i, &ip, &nf, &eth) && ip && eth) {
      DeviceRecord &d = r->found[r->found_count++];
      d.ip = IPAddress(ip4_addr1(ip), ip4_addr2(ip), ip4_addr3(ip), ip4_addr4(ip));
      memcpy(d.mac, eth->addr, 6);
      d.first_seen_ms = 0;
      d.last_seen_ms = 0;
    }
  }
  return ESP_OK;
}

}  // namespace

void ArpScanner::begin() {
  if (task_) return;
  xTaskCreatePinnedToCore(taskEntry, "arp_scan", 4096, this, 2, &task_, 0);
}

void ArpScanner::start() { begin(); }

void ArpScanner::scanNow() { scan_requested_ = true; }

uint32_t ArpScanner::lastScanAgeMs() const {
  if (last_scan_ms_ == 0) return UINT32_MAX;
  return millis() - last_scan_ms_;
}

void ArpScanner::taskEntry(void *arg) {
  static_cast<ArpScanner *>(arg)->taskLoop();
}

void ArpScanner::taskLoop() {
  for (;;) {
    if (WiFi.status() == WL_CONNECTED) {
      scanSubnet();
      last_scan_ms_ = millis();
    }
    scan_requested_ = false;
    // Sleep in small slices so scanNow() reacts quickly.
    uint32_t waited = 0;
    while (waited < g_config.scanIntervalMs() && !scan_requested_) {
      vTaskDelay(pdMS_TO_TICKS(250));
      waited += 250;
    }
  }
}

void ArpScanner::scanSubnet() {
  esp_netif_t *esp_netif = esp_netif_get_handle_from_ifkey("WIFI_STA_DEF");
  if (!esp_netif) return;
  struct netif *nf = static_cast<struct netif *>(esp_netif_get_netif_impl(esp_netif));
  if (!nf) return;

  const IPAddress my_ip = WiFi.localIP();
  const IPAddress mask = WiFi.subnetMask();
  if (my_ip == IPAddress(0, 0, 0, 0)) return;

  ip4_addr_t self_addr, mask_addr;
  IP4_ADDR(&self_addr, my_ip[0], my_ip[1], my_ip[2], my_ip[3]);
  IP4_ADDR(&mask_addr, mask[0], mask[1], mask[2], mask[3]);
  const uint32_t network = self_addr.addr & mask_addr.addr;

  // Only /24-style scans are supported; bail out on huge subnets.
  const uint32_t host_bits = ~mask_addr.addr;
  if (host_bits == 0xFFFFFFFF) return;

  ChunkResult result;

  for (uint32_t base = 1; base < 255; base += kChunk) {
    result = ChunkResult();
    for (size_t i = 0; i < kChunk && base + i < 255; ++i) {
      const uint32_t host = base + i;
      ip4_addr_t target;
      ip4_addr_set_u32(&target, network | lwip_htonl(host));
      if (target.addr == self_addr.addr) continue;
      result.targets[result.target_count++] = target;
    }
    if (result.target_count == 0) continue;

    ScanCtx ctx{&result, nf};
    if (esp_netif_tcpip_exec(scanChunkInTcpip, &ctx) == ESP_OK && result.found_count) {
      g_state.mergeDevices(result.found, result.found_count);
    }
    vTaskDelay(pdMS_TO_TICKS(30));
  }
}
