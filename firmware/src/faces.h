#pragma once
#include <stdint.h>

// Dados de uma tela de hora. desc já vem em ASCII; city em UTF-8.
struct FaceInfo {
    bool synced;
    int hour, minute, second, wday, mday, mon;  // mon de 1 a 12
    bool have_weather;
    int temp;
    const char* desc;
    const char* city;
    uint32_t weather_stamp;  // muda a cada clima novo
};

// 0 Clássico, 1 Gigante, 2 Analógico, 3 Retrô, 4 Por extenso. Fora da faixa = Clássico.
static const int FACE_COUNT = 5;

// full = limpa a tela e desenha tudo; senão só o que mudou (minuto, segundo ou clima).
void face_draw(int face, const FaceInfo& f, bool full);
