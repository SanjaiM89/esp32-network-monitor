#include "traffic_counters.h"

#include <WiFi.h>
#include <esp_netif.h>
#include <esp_netif_net_stack.h>

#include "lwip/etharp.h"
#include "lwip/netif.h"
#include "lwip/prot/ethernet.h"
#include "netmon_state.h"

TrafficCounters g_counters;

namespace {

portMUX_TYPE counter_mux = portMUX_INITIALIZER_UNLOCKED;
uint64_t rx_bytes = 0;
uint64_t tx_bytes = 0;
uint32_t rx_packets = 0;
uint32_t tx_packets = 0;

netif_input_fn original_input = nullptr;
netif_linkoutput_fn original_linkoutput = nullptr;

bool isIpFrame(const struct pbuf *p) {
  if (!p || p->len < sizeof(struct eth_hdr)) return false;
  const struct eth_hdr *eth = static_cast<const struct eth_hdr *>(p->payload);
  return eth->type == PP_HTONS(ETHTYPE_IP) || eth->type == PP_HTONS(ETHTYPE_IPV6);
}

uint16_t ipFrameLength(const struct pbuf *p) {
  return p->tot_len > sizeof(struct eth_hdr) ? p->tot_len - sizeof(struct eth_hdr) : 0;
}

err_t counted_input(struct pbuf *p, struct netif *inp) {
  if (isIpFrame(p)) {
    const uint16_t len = ipFrameLength(p);
    portENTER_CRITICAL(&counter_mux);
    rx_bytes += len;
    ++rx_packets;
    portEXIT_CRITICAL(&counter_mux);
  }
  return original_input(p, inp);
}

err_t counted_output(struct netif *netif, struct pbuf *p) {
  if (isIpFrame(p)) {
    const uint16_t len = ipFrameLength(p);
    portENTER_CRITICAL(&counter_mux);
    tx_bytes += len;
    ++tx_packets;
    portEXIT_CRITICAL(&counter_mux);
  }
  return original_linkoutput(netif, p);
}

struct InstallCtx {
  struct netif *netif;
  bool ok;
};

esp_err_t installInTcpip(void *arg) {
  InstallCtx *ctx = static_cast<InstallCtx *>(arg);
  struct netif *nf = ctx->netif;
  if (!nf || !nf->input || !nf->linkoutput) {
    ctx->ok = false;
    return ESP_FAIL;
  }
  if (original_input == nullptr) {
    original_input = nf->input;
    nf->input = counted_input;
  }
  if (original_linkoutput == nullptr) {
    original_linkoutput = nf->linkoutput;
    nf->linkoutput = counted_output;
  }
  ctx->ok = true;
  return ESP_OK;
}

}  // namespace

void TrafficCounters::install() {
  if (installed_) return;
  esp_netif_t *esp_netif = esp_netif_get_handle_from_ifkey("WIFI_STA_DEF");
  if (!esp_netif) return;
  struct netif *nf = static_cast<struct netif *>(esp_netif_get_netif_impl(esp_netif));
  if (!nf) return;

  InstallCtx ctx{nf, false};
  if (esp_netif_tcpip_exec(installInTcpip, &ctx) == ESP_OK && ctx.ok) {
    installed_ = true;
    Serial.println("[counters] IP-layer byte counters installed");
  }
}

void TrafficCounters::poll() {
  if (!installed_) install();
  if (!installed_) return;
  if (millis() - last_publish_ms_ < 500) return;
  last_publish_ms_ = millis();

  CounterInfo info;
  info.available = true;
  portENTER_CRITICAL(&counter_mux);
  info.rx_bytes = rx_bytes;
  info.tx_bytes = tx_bytes;
  info.rx_packets = rx_packets;
  info.tx_packets = tx_packets;
  portEXIT_CRITICAL(&counter_mux);
  g_state.setCounters(info);
}

uint64_t countersRxBytes() {
  portENTER_CRITICAL(&counter_mux);
  const uint64_t v = rx_bytes;
  portEXIT_CRITICAL(&counter_mux);
  return v;
}

uint64_t countersTxBytes() {
  portENTER_CRITICAL(&counter_mux);
  const uint64_t v = tx_bytes;
  portEXIT_CRITICAL(&counter_mux);
  return v;
}

uint32_t countersRxPackets() {
  portENTER_CRITICAL(&counter_mux);
  const uint32_t v = rx_packets;
  portEXIT_CRITICAL(&counter_mux);
  return v;
}

uint32_t countersTxPackets() {
  portENTER_CRITICAL(&counter_mux);
  const uint32_t v = tx_packets;
  portEXIT_CRITICAL(&counter_mux);
  return v;
}
