#pragma once
#include <stdint.h>

// Cartão do Claude: aparece por cima de tudo até vencer. Tempos em millis().
struct Card {
    bool present;
    bool urgent;  // o PC marca quando alguma sessão espera resposta
    uint32_t until_ms;
};

void card_set(Card& card, uint32_t now_ms, uint32_t ttl_s, bool urgent = false);
// Modos da tela: 0 só relógio, 1 só GIF, 2 só Claude, 3 GIF + Claude quando chamar, 4 relógio + Claude quando chamar.
// O cartão aparece sempre no modo 2 e, nos modos 3 e 4, só se for urgente (alguma sessão espera resposta).
bool card_visible(const Card& card, uint32_t now_ms, int mode);
// Renova um cartão ainda válido; cartão ausente ou vencido não revive (devolve false).
bool card_keep(Card& card, uint32_t now_ms, uint32_t ttl_s);
void card_clear(Card& card);
bool card_active(const Card& card, uint32_t now_ms);
uint32_t card_remaining_s(const Card& card, uint32_t now_ms);

struct RotationItem {
    bool is_gif;
    char name[32];
    uint16_t seconds;
};

// Lista JSON [{"type":"gif","name":"x.gif","seconds":N},{"type":"weather","seconds":N}].
// Devolve o número de itens ou -1 se algo for inválido (nada parcial).
int rotation_parse(const char* json, RotationItem* out, int max);
// Próximo item mostrável depois de `current` (-1 = começar do início), pulando GIF que não existe.
// Devolve -1 se nenhum for mostrável.
int rotation_next(const RotationItem* items, int n, int current, bool (*exists)(const char* name));

// O que mostrar sem cartão: o relógio, o GIF fixo ou o índice do próximo GIF da lista.
// Modos 0, 2 e 4 mostram o relógio; nos de GIF, o fixo vence se existir, a lista pula itens de relógio e GIFs
// apagados, e sem nada mostrável volta o relógio.
bool mode_shows_gifs(int mode);  // modos 1 e 3
const int PICK_CLOCK = -1;
const int PICK_FIXED = -2;
// A escolha é o GIF que já está tocando: segue tocando em vez de recomeçar.
bool screen_keep(int pick, int current, bool gif_playing);
int screen_pick(int mode, const char* fixed, const RotationItem* items, int n, int current, bool (*exists)(const char* name));

// Horário noturno [start, end), podendo virar a meia-noite; start == end = nunca.
bool is_night(int hour, int start, int end);
