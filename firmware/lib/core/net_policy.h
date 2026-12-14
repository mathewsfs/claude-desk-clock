#pragma once
#include <stdint.h>

enum class NetAction { None, StartAp, StopAp, Restart };

struct NetState {
    bool connected;
    bool ever_connected;
    bool ap_active;
    uint32_t boot_ms;
    uint32_t disconnected_since_ms;
};

// Decide o que fazer com a rede. Tempos em millis(); a subtração sem sinal aguenta a volta dos 49 dias.
NetAction net_decide(const NetState& s, uint32_t now_ms, uint32_t ap_after_ms = 180000, uint32_t restart_after_ms = 600000);
