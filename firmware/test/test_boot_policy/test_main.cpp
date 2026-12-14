#include <unity.h>

#include "boot_policy.h"

void setUp() {}
void tearDown() {}

// códigos do rst_reason do SDK do ESP8266
static void reinicio_por_falha_entra_no_modo_seguro() {
    TEST_ASSERT_TRUE(reset_was_crash(1));  // REASON_WDT_RST
    TEST_ASSERT_TRUE(reset_was_crash(2));  // REASON_EXCEPTION_RST
    TEST_ASSERT_TRUE(reset_was_crash(3));  // REASON_SOFT_WDT_RST
}

static void reinicio_normal_nao_entra() {
    TEST_ASSERT_FALSE(reset_was_crash(0));  // REASON_DEFAULT_RST (ligou na tomada)
    TEST_ASSERT_FALSE(reset_was_crash(4));  // REASON_SOFT_RESTART (OTA, /restart, reinício por WiFi)
    TEST_ASSERT_FALSE(reset_was_crash(5));  // REASON_DEEP_SLEEP_AWAKE
    TEST_ASSERT_FALSE(reset_was_crash(6));  // REASON_EXT_SYS_RST
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(reinicio_por_falha_entra_no_modo_seguro);
    RUN_TEST(reinicio_normal_nao_entra);
    return UNITY_END();
}
