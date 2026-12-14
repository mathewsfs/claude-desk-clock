#include <stdint.h>
#include <string.h>
#include <unity.h>

#include "validate.h"

void setUp() {}
void tearDown() {}

static void nomes() {
    TEST_ASSERT_TRUE(valid_name("pokemon.gif"));
    TEST_ASSERT_TRUE(valid_name("a_b-c.1.gif"));
    TEST_ASSERT_FALSE(valid_name(""));
    TEST_ASSERT_FALSE(valid_name("../x"));
    TEST_ASSERT_FALSE(valid_name("a..gif"));
    TEST_ASSERT_FALSE(valid_name("a/b"));
    TEST_ASSERT_FALSE(valid_name("com espaço.gif"));
    TEST_ASSERT_TRUE(valid_name("1234567890123456789012345678901"));
    TEST_ASSERT_FALSE(valid_name("12345678901234567890123456789012"));
}

static void cabecalho_gif() {
    const uint8_t ok[] = {'G', 'I', 'F', '8', '9', 'a', 240, 0, 240, 0};
    const uint8_t ok87[] = {'G', 'I', 'F', '8', '7', 'a', 80, 0, 80, 0};
    const uint8_t larga[] = {'G', 'I', 'F', '8', '9', 'a', 241, 0, 240, 0};
    const uint8_t alta[] = {'G', 'I', 'F', '8', '9', 'a', 240, 0, 0x10, 0x01};
    const uint8_t zero[] = {'G', 'I', 'F', '8', '9', 'a', 0, 0, 240, 0};
    const uint8_t jpeg[] = {0xFF, 0xD8, 0xFF, 0xE0, 0, 0, 0, 0, 0, 0};
    TEST_ASSERT_TRUE(gif_header_ok(ok, sizeof ok));
    TEST_ASSERT_TRUE(gif_header_ok(ok87, sizeof ok87));
    TEST_ASSERT_FALSE(gif_header_ok(larga, sizeof larga));
    TEST_ASSERT_FALSE(gif_header_ok(alta, sizeof alta));
    TEST_ASSERT_FALSE(gif_header_ok(zero, sizeof zero));
    TEST_ASSERT_FALSE(gif_header_ok(jpeg, sizeof jpeg));
    TEST_ASSERT_FALSE(gif_header_ok(ok, 9));
}

static void espaco() {
    TEST_ASSERT_FALSE(upload_allowed(90000, 30000));
    TEST_ASSERT_TRUE(upload_allowed(100000, 30000));
    TEST_ASSERT_TRUE(upload_allowed(95536, 30000));
    TEST_ASSERT_FALSE(upload_allowed(95535, 30000));
    TEST_ASSERT_FALSE(upload_allowed(1000, 30000));
    TEST_ASSERT_TRUE(upload_allowed(30000, 30000, 0));
}

static void acentos() {
    char out[64];
    fold_ascii("nuvens dispersas, céu", out, sizeof out);
    TEST_ASSERT_EQUAL_STRING("nuvens dispersas, ceu", out);
    fold_ascii("chuva moderada à noite, Ação, ÚMIDO", out, sizeof out);
    TEST_ASSERT_EQUAL_STRING("chuva moderada a noite, Acao, UMIDO", out);
    fold_ascii("ok \xE2\x82\xAC fim", out, sizeof out);
    TEST_ASSERT_EQUAL_STRING("ok ? fim", out);
    fold_ascii("corte\xC3", out, sizeof out);
    TEST_ASSERT_EQUAL_STRING("corte?", out);
    fold_ascii("abcdefghij", out, 5);
    TEST_ASSERT_EQUAL_STRING("abcd", out);
}

static void gama() {
    TEST_ASSERT_TRUE(valid_gamma(1));
    TEST_ASSERT_TRUE(valid_gamma(2));
    TEST_ASSERT_TRUE(valid_gamma(4));
    TEST_ASSERT_TRUE(valid_gamma(8));
    TEST_ASSERT_FALSE(valid_gamma(0));
    TEST_ASSERT_FALSE(valid_gamma(3));
    TEST_ASSERT_FALSE(valid_gamma(16));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(nomes);
    RUN_TEST(cabecalho_gif);
    RUN_TEST(espaco);
    RUN_TEST(acentos);
    RUN_TEST(gama);
    return UNITY_END();
}
