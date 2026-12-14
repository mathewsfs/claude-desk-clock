#include <initializer_list>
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

static void cartao_visivel_nos_cinco_modos() {
    Card normal{}, urgente{};
    card_set(normal, 1000, 180);
    card_set(urgente, 1000, 180, true);
    // 0 só relógio e 1 só GIF: nunca
    for (int mode = 0; mode <= 1; ++mode) {
        TEST_ASSERT_FALSE(card_visible(normal, 2000, mode));
        TEST_ASSERT_FALSE(card_visible(urgente, 2000, mode));
    }
    // 2 só Claude: sempre que houver
    TEST_ASSERT_TRUE(card_visible(normal, 2000, 2));
    TEST_ASSERT_TRUE(card_visible(urgente, 2000, 2));
    // 3 e 4: só quando chamar
    for (int mode = 3; mode <= 4; ++mode) {
        TEST_ASSERT_FALSE(card_visible(normal, 2000, mode));
        TEST_ASSERT_TRUE(card_visible(urgente, 2000, mode));
    }
    // vencido não aparece em modo nenhum
    TEST_ASSERT_FALSE(card_visible(urgente, 1000 + 180000, 2));
    // reenvio sem urgente desliga o urgente
    card_set(urgente, 3000, 180, false);
    TEST_ASSERT_FALSE(card_visible(urgente, 4000, 3));
}

static bool a_b_exist(const char* name) { return strcmp(name, "a.gif") == 0 || strcmp(name, "b.gif") == 0; }

static const RotationItem LISTA[] = {{false, "", 60}, {true, "sumiu.gif", 30}, {true, "a.gif", 30}};

static void modos_de_relogio_escolhem_relogio() {
    for (int mode : {0, 2, 4})
        TEST_ASSERT_EQUAL(PICK_CLOCK, screen_pick(mode, "b.gif", LISTA, 3, -1, a_b_exist));
}

static void fixo_existente_vence_a_lista() {
    TEST_ASSERT_EQUAL(PICK_FIXED, screen_pick(1, "b.gif", LISTA, 3, -1, a_b_exist));
    TEST_ASSERT_EQUAL(PICK_FIXED, screen_pick(3, "b.gif", LISTA, 3, 2, a_b_exist));
}

static void fixo_apagado_volta_a_alternar() {
    TEST_ASSERT_EQUAL(2, screen_pick(1, "sumiu.gif", LISTA, 3, -1, a_b_exist));
}

static void lista_pula_relogio_e_gif_apagado() {
    TEST_ASSERT_EQUAL(2, screen_pick(3, "", LISTA, 3, -1, a_b_exist));
    TEST_ASSERT_EQUAL(2, screen_pick(3, "", LISTA, 3, 2, a_b_exist));
}

static void mesmo_gif_tocando_continua() {
    TEST_ASSERT_TRUE(screen_keep(0, 0, true));  // lista de um GIF só: o fim do tempo não recomeça a animação
}

static void gif_diferente_ou_parado_abre_de_novo() {
    TEST_ASSERT_FALSE(screen_keep(1, 0, true));
    TEST_ASSERT_FALSE(screen_keep(0, 0, false));  // GIF trocado no envio: o player foi fechado
    TEST_ASSERT_FALSE(screen_keep(0, -1, true));  // modo trocado: escolhe de novo
    TEST_ASSERT_FALSE(screen_keep(PICK_CLOCK, PICK_CLOCK, true));
}

static void sem_gif_mostravel_mostra_relogio() {
    TEST_ASSERT_EQUAL(PICK_CLOCK, screen_pick(1, "", LISTA, 1, -1, a_b_exist));
    TEST_ASSERT_EQUAL(PICK_CLOCK, screen_pick(1, "", LISTA, 0, -1, a_b_exist));
    TEST_ASSERT_EQUAL(PICK_CLOCK, screen_pick(3, "sumiu.gif", LISTA, 2, -1, a_b_exist));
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
    RUN_TEST(cartao_visivel_nos_cinco_modos);
    RUN_TEST(modos_de_relogio_escolhem_relogio);
    RUN_TEST(fixo_existente_vence_a_lista);
    RUN_TEST(fixo_apagado_volta_a_alternar);
    RUN_TEST(lista_pula_relogio_e_gif_apagado);
    RUN_TEST(sem_gif_mostravel_mostra_relogio);
    RUN_TEST(mesmo_gif_tocando_continua);
    RUN_TEST(gif_diferente_ou_parado_abre_de_novo);
    return UNITY_END();
}
