#pragma once

class TFT_eSPI;
TFT_eSPI& display_tft();

void display_begin();
void display_color_test();
void display_info(const char* line1, const char* line2);
void backlight_set(int level_pct, bool inverted);
int backlight_level();
bool backlight_inverted();
// Curva de gama do painel (comando GAMSET): 1, 2, 4 ou 8. Não mexe nas cores.
void display_set_gamma(int gamma);
