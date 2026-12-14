#pragma once

struct Settings {
    int brightness;
    int night_brightness;
    int night_start;
    int night_end;
    char city[33];
    int gamma;
    int card_mode;  // 0 Claude por cima, 1 só urgente, 2 nunca
    int face;       // modelo da tela de hora (faces.h)
};

Settings& settings();
void settings_load();
bool settings_save();
// Cidade: 1 a 32 bytes, letras (UTF-8 inclusive), números, espaço, hífen e vírgula.
bool valid_city(const char* city);
