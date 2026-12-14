#pragma once
#include <stddef.h>
#include <stdint.h>

// Nome de arquivo da biblioteca: [A-Za-z0-9._-]{1,31}, sem "..".
bool valid_name(const char* name);
// Assinatura GIF87a/GIF89a e largura e altura entre 1 e 240 (tela 240x240).
bool gif_header_ok(const uint8_t* head, size_t len);
// O envio cabe deixando a reserva livre para o cartão.
bool upload_allowed(size_t fs_free, size_t incoming, size_t reserve = 65536);
// Tira acentos do português (UTF-8) para as fontes da tela; outro caractere fora do ASCII vira "?".
void fold_ascii(const char* in, char* out, size_t out_len);
// Curva de gama do ST7789 (comando GAMSET): 1, 2, 4 ou 8.
bool valid_gamma(int gamma);
