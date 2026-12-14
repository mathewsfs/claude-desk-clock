#include "net_policy.h"

NetAction net_decide(const NetState& s, uint32_t now_ms, uint32_t ap_after_ms, uint32_t restart_after_ms) {
    if (s.connected)
        return s.ap_active ? NetAction::StopAp : NetAction::None;
    // já conectou antes: queda longa vira reinício; nunca conectou: fica no ponto de acesso esperando o celular
    if (s.ever_connected)
        return static_cast<uint32_t>(now_ms - s.disconnected_since_ms) >= restart_after_ms ? NetAction::Restart : NetAction::None;
    if (!s.ap_active && static_cast<uint32_t>(now_ms - s.boot_ms) >= ap_after_ms)
        return NetAction::StartAp;
    return NetAction::None;
}
