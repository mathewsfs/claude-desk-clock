#include <unity.h>

#include "net_policy.h"

void setUp() {}
void tearDown() {}

static NetState fresh() {
    NetState s{};
    s.connected = false;
    s.ever_connected = false;
    s.ap_active = false;
    s.boot_ms = 1000;
    s.disconnected_since_ms = 1000;
    return s;
}

static void nunca_conectou_abre_ap_aos_3_min() {
    NetState s = fresh();
    TEST_ASSERT_EQUAL(NetAction::None, net_decide(s, 1000 + 179999));
    TEST_ASSERT_EQUAL(NetAction::StartAp, net_decide(s, 1000 + 180000));
}

static void ap_ja_ativo_nao_reabre() {
    NetState s = fresh();
    s.ap_active = true;
    TEST_ASSERT_EQUAL(NetAction::None, net_decide(s, 1000 + 500000));
}

static void conectou_com_ap_ativo_fecha_ap() {
    NetState s = fresh();
    s.ap_active = true;
    s.connected = true;
    s.ever_connected = true;
    TEST_ASSERT_EQUAL(NetAction::StopAp, net_decide(s, 1000 + 500000));
}

static void conectado_sem_ap_nao_faz_nada() {
    NetState s = fresh();
    s.connected = true;
    s.ever_connected = true;
    TEST_ASSERT_EQUAL(NetAction::None, net_decide(s, 1000 + 5000000));
}

static void queda_curta_nao_reinicia() {
    NetState s = fresh();
    s.ever_connected = true;
    s.disconnected_since_ms = 50000;
    TEST_ASSERT_EQUAL(NetAction::None, net_decide(s, 50000 + 599999));
}

static void queda_longa_reinicia() {
    NetState s = fresh();
    s.ever_connected = true;
    s.disconnected_since_ms = 50000;
    TEST_ASSERT_EQUAL(NetAction::Restart, net_decide(s, 50000 + 600000));
}

static void nunca_conectou_nao_reinicia() {
    NetState s = fresh();
    s.ap_active = true;
    TEST_ASSERT_EQUAL(NetAction::None, net_decide(s, 1000 + 3600000));
}

static void millis_da_volta() {
    NetState s = fresh();
    s.ever_connected = true;
    s.disconnected_since_ms = 0xFFFFFF00u;
    TEST_ASSERT_EQUAL(NetAction::None, net_decide(s, 0x00000100u));
    TEST_ASSERT_EQUAL(NetAction::Restart, net_decide(s, 0xFFFFFF00u + 600000u));
}

static void boot_perto_da_volta_abre_ap() {
    NetState s = fresh();
    s.boot_ms = 0xFFFFF000u;
    TEST_ASSERT_EQUAL(NetAction::None, net_decide(s, 0x00001000u));
    TEST_ASSERT_EQUAL(NetAction::StartAp, net_decide(s, 0xFFFFF000u + 180000u));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(nunca_conectou_abre_ap_aos_3_min);
    RUN_TEST(ap_ja_ativo_nao_reabre);
    RUN_TEST(conectou_com_ap_ativo_fecha_ap);
    RUN_TEST(conectado_sem_ap_nao_faz_nada);
    RUN_TEST(queda_curta_nao_reinicia);
    RUN_TEST(queda_longa_reinicia);
    RUN_TEST(nunca_conectou_nao_reinicia);
    RUN_TEST(millis_da_volta);
    RUN_TEST(boot_perto_da_volta_abre_ap);
    return UNITY_END();
}
