#pragma once
#include <stddef.h>
#include <stdint.h>

#include "screen_policy.h"

static const char* const CARD_FILE = "/card.gif";
static const char* const ROTATION_FILE = "/rotation.json";
static const char* const GIF_DIR = "/gifs/";
// temporários de nome fixo: "<nome>.tmp" passava do limite de 31 caracteres do LittleFS
static const char* const CARD_TMP = "/card.tmp";
static const char* const GIF_TMP = "/gif.tmp";

// safe_mode: depois de um reinício por falha, ignora a rotação salva (só clima) até a próxima POST /rotation
void screen_begin(bool safe_mode);
bool screen_safe_mode();
void screen_loop();
// chamados pela API
void screen_card_updated(uint32_t ttl_s, bool urgent);
// modelo da tela de hora trocado: redesenha se ela estiver na tela
void screen_face_changed();
// Modo da tela ou GIF fixo trocado: sai do modo seguro (é escolha do dono) e escolhe a tela de novo.
void screen_main_changed();
bool screen_card_keep(uint32_t ttl_s);
void screen_card_clear();
void screen_rotation_changed(const RotationItem* items, int n);
// antes de apagar ou trocar um arquivo que pode estar tocando
void screen_release(const char* path);
uint32_t screen_card_remaining_s();
// "card", "gif:<nome>" ou "weather"
void screen_name(char* out, size_t len);
