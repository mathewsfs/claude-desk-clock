#include <string.h>
#include <unity.h>

#include "clock_words.h"

void setUp() {}
void tearDown() {}

static char hp[32], mp[48], pp[24];

static void check(int h, int m, const char* hour, const char* minute, const char* period) {
    time_words(h, m, hp, sizeof hp, mp, sizeof mp, pp, sizeof pp);
    TEST_ASSERT_EQUAL_STRING(hour, hp);
    TEST_ASSERT_EQUAL_STRING(minute, mp);
    TEST_ASSERT_EQUAL_STRING(period, pp);
}

static void exemplos() {
    check(10, 15, "são dez", "e quinze", "da manhã");
    check(13, 0, "é uma", "em ponto", "da tarde");
    check(0, 30, "meia-noite", "e meia", "");
    check(12, 0, "meio-dia", "em ponto", "");
    check(3, 43, "são três", "e quarenta e três", "da madrugada");
    check(21, 1, "são nove", "e um", "da noite");
    check(19, 59, "são sete", "e cinquenta e nove", "da noite");
    check(2, 20, "são duas", "e vinte", "da madrugada");
    check(12, 30, "meio-dia", "e meia", "");
    check(6, 0, "são seis", "em ponto", "da manhã");
    check(18, 12, "são seis", "e doze", "da noite");
    check(11, 16, "são onze", "e dezesseis", "da manhã");
}

static void todos_os_minutos() {
    for (int h = 0; h < 24; ++h)
        for (int m = 0; m < 60; ++m) {
            memset(hp, 'x', sizeof hp);
            memset(mp, 'x', sizeof mp);
            time_words(h, m, hp, sizeof hp, mp, sizeof mp, pp, sizeof pp);
            TEST_ASSERT_TRUE(strlen(hp) > 0 && strlen(hp) < sizeof hp);
            TEST_ASSERT_TRUE(strlen(mp) > 0 && strlen(mp) < sizeof mp);
            TEST_ASSERT_NULL(strstr(mp, "  "));
        }
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(exemplos);
    RUN_TEST(todos_os_minutos);
    return UNITY_END();
}
