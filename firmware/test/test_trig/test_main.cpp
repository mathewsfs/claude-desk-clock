#include <cmath>
#include <unity.h>
#include "trig.h"

void setUp() {}
void tearDown() {}

static void angulos_exatos() {
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.0f, sin_deg(0));
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 1.0f, sin_deg(90));
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.0f, sin_deg(180));
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, -1.0f, sin_deg(270));
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 1.0f, cos_deg(0));
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, -1.0f, cos_deg(180));
}

static void angulos_fora_da_volta() {
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, -1.0f, sin_deg(-90));
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 1.0f, sin_deg(450));
    TEST_ASSERT_FLOAT_WITHIN(0.0001f, 0.0f, cos_deg(-90));
}

// o raio maior do analógico é 113 px: erro < 0,002 dá menos de 0,25 px
static void perto_do_seno_de_verdade() {
    for (float d = -90; d <= 720; d += 0.5f) {
        float rad = d * 3.14159265f / 180.0f;
        TEST_ASSERT_FLOAT_WITHIN(0.002f, std::sin(rad), sin_deg(d));
        TEST_ASSERT_FLOAT_WITHIN(0.002f, std::cos(rad), cos_deg(d));
    }
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(angulos_exatos);
    RUN_TEST(angulos_fora_da_volta);
    RUN_TEST(perto_do_seno_de_verdade);
    return UNITY_END();
}
