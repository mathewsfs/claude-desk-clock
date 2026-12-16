#pragma once

struct Settings {
    int brightness;
    int night_brightness;
    int night_start;
    int night_end;
    char city[33];
    int gamma;
    int mode;           // 0 só relógio, 1 só GIF, 2 só Claude, 3 GIF + Claude quando chamar, 4 relógio + Claude quando chamar
    int face;           // modelo da tela de hora (faces.h)
    char gif_fixed[32]; // nos modos de GIF: vazio = alternar a lista, senão só este GIF
};

Settings& settings();
void settings_load();
bool settings_save();
// Cidade: 1 a 32 bytes, letras (UTF-8 inclusive), números, espaço, hífen e vírgula.
bool valid_city(const char* city);
