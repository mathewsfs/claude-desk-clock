#include <string.h>
#include <unity.h>

#include "screen_policy.h"

void setUp() {}
void tearDown() {}

static void cartao_expira_no_ttl() {
    Card c{};
    card_set(c, 1000, 180);
    TEST_ASSERT_TRUE(card_active(c, 1000 + 179999));
    TEST_ASSERT_FALSE(card_active(c, 1000 + 180000));
}

static void keep_estende() {
    Card c{};
    card_set(c, 1000, 180);
    TEST_ASSERT_TRUE(card_keep(c, 1000 + 100000, 180));
    TEST_ASSERT_TRUE(card_active(c, 1000 + 100000 + 179999));
}

static void keep_sem_cartao_nao_cria() {
    Card c{};
    TEST_ASSERT_FALSE(card_keep(c, 1000, 180));
    TEST_ASSERT_FALSE(card_active(c, 1001));
}

static void keep_de_cartao_vencido_nao_revive() {
    Card c{};
    card_set(c, 1000, 10);
    TEST_ASSERT_FALSE(card_keep(c, 1000 + 20000, 180));
    TEST_ASSERT_FALSE(card_active(c, 1000 + 20001));
}

static void clear_apaga() {
    Card c{};
    card_set(c, 1000, 180);
    card_clear(c);
    TEST_ASSERT_FALSE(card_active(c, 1001));
}

static void cartao_perto_da_volta_do_millis() {
    Card c{};
    card_set(c, 0xFFFFF000u, 180);
    TEST_ASSERT_TRUE(card_active(c, 0x00001000u));
    TEST_ASSERT_FALSE(card_active(c, 0xFFFFF000u + 180000u));
}

static RotationItem items[16];

static void rotacao_valida() {
    const char* json = "[{\"type\":\"gif\",\"name\":\"pokemon.gif\",\"seconds\":120},{\"type\":\"weather\",\"seconds\":60}]";
    TEST_ASSERT_EQUAL(2, rotation_parse(json, items, 16));
    TEST_ASSERT_TRUE(items[0].is_gif);
    TEST_ASSERT_EQUAL_STRING("pokemon.gif", items[0].name);
    TEST_ASSERT_EQUAL(120, items[0].seconds);
    TEST_ASSERT_FALSE(items[1].is_gif);
    TEST_ASSERT_EQUAL(60, items[1].seconds);
}

static void rotacao_vazia_vale() { TEST_ASSERT_EQUAL(0, rotation_parse("[]", items, 16)); }

static void rotacao_invalida() {
    TEST_ASSERT_EQUAL(-1, rotation_parse("[{\"type\":\"weather\",\"seconds\":0}]", items, 16));
    TEST_ASSERT_EQUAL(-1, rotation_parse("[{\"type\":\"weather\",\"seconds\":3601}]", items, 16));
    TEST_ASSERT_EQUAL(-1, rotation_parse("[{\"type\":\"weather\"}]", items, 16));
    TEST_ASSERT_EQUAL(-1, rotation_parse("[{\"type\":\"video\",\"seconds\":5}]", items, 16));
    TEST_ASSERT_EQUAL(-1, rotation_parse("[{\"type\":\"gif\",\"name\":\"../x\",\"seconds\":5}]", items, 16));
    TEST_ASSERT_EQUAL(-1, rotation_parse("[{\"type\":\"gif\",\"seconds\":5}]", items, 16));
    TEST_ASSERT_EQUAL(-1, rotation_parse("[{\"type\":", items, 16));
    TEST_ASSERT_EQUAL(-1, rotation_parse("{\"type\":\"weather\",\"seconds\":5}", items, 16));
    TEST_ASSERT_EQUAL(-1, rotation_parse("[{\"type\":\"weather\",\"seconds\":5},{\"type\":\"weather\",\"seconds\":5}]", items, 1));
}

static bool only_a_exists(const char* name) { return strcmp(name, "a.gif") == 0; }
static bool none_exists(const char*) { return false; }

static void proximo_pula_gif_inexistente_e_da_a_volta() {
    RotationItem list[3] = {{true, "a.gif", 5}, {true, "b.gif", 5}, {false, "", 5}};
    TEST_ASSERT_EQUAL(0, rotation_next(list, 3, -1, only_a_exists));
    TEST_ASSERT_EQUAL(2, rotation_next(list, 3, 0, only_a_exists));
    TEST_ASSERT_EQUAL(0, rotation_next(list, 3, 2, only_a_exists));
}

static void proximo_sem_nada_mostravel() {
    RotationItem list[2] = {{true, "a.gif", 5}, {true, "b.gif", 5}};
    TEST_ASSERT_EQUAL(-1, rotation_next(list, 2, -1, none_exists));
    TEST_ASSERT_EQUAL(-1, rotation_next(list, 0, -1, none_exists));
}

static void noturno_vira_a_meia_noite() {
    TEST_ASSERT_TRUE(is_night(18, 18, 7));
    TEST_ASSERT_TRUE(is_night(23, 18, 7));
    TEST_ASSERT_TRUE(is_night(0, 18, 7));
    TEST_ASSERT_TRUE(is_night(6, 18, 7));
    TEST_ASSERT_FALSE(is_night(7, 18, 7));
    TEST_ASSERT_FALSE(is_night(12, 18, 7));
    TEST_ASSERT_FALSE(is_night(17, 18, 7));
    TEST_ASSERT_TRUE(is_night(2, 1, 5));
    TEST_ASSERT_FALSE(is_night(5, 1, 5));
    TEST_ASSERT_FALSE(is_night(3, 4, 4));
}

static void cartao_visivel_por_modo() {
    Card normal{}, urgente{};
    card_set(normal, 1000, 180);
    card_set(urgente, 1000, 180, true);
    // 0: Claude por cima
    TEST_ASSERT_TRUE(card_visible(normal, 2000, 0));
    TEST_ASSERT_TRUE(card_visible(urgente, 2000, 0));
    // 1: só quando precisa de você
    TEST_ASSERT_FALSE(card_visible(normal, 2000, 1));
    TEST_ASSERT_TRUE(card_visible(urgente, 2000, 1));
    // 2: nunca
    TEST_ASSERT_FALSE(card_visible(normal, 2000, 2));
    TEST_ASSERT_FALSE(card_visible(urgente, 2000, 2));
    // vencido não aparece em modo nenhum
    TEST_ASSERT_FALSE(card_visible(urgente, 1000 + 180000, 0));
    // reenvio sem urgente desliga o urgente
    card_set(urgente, 3000, 180, false);
    TEST_ASSERT_FALSE(card_visible(urgente, 4000, 1));
}

int main() {
    UNITY_BEGIN();
    RUN_TEST(cartao_expira_no_ttl);
    RUN_TEST(keep_estende);
    RUN_TEST(keep_sem_cartao_nao_cria);
    RUN_TEST(keep_de_cartao_vencido_nao_revive);
    RUN_TEST(clear_apaga);
    RUN_TEST(cartao_perto_da_volta_do_millis);
    RUN_TEST(rotacao_valida);
    RUN_TEST(rotacao_vazia_vale);
    RUN_TEST(rotacao_invalida);
    RUN_TEST(proximo_pula_gif_inexistente_e_da_a_volta);
    RUN_TEST(proximo_sem_nada_mostravel);
    RUN_TEST(noturno_vira_a_meia_noite);
    RUN_TEST(cartao_visivel_por_modo);
    return UNITY_END();
}
