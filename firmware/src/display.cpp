#include "display.h"

#include <Arduino.h>
#include <TFT_eSPI.h>

static const uint8_t BACKLIGHT_PIN = 5;
static const int PWM_RANGE = 1023;

static TFT_eSPI tft;
static int bl_level = 52;
static bool bl_inverted = true;

TFT_eSPI& display_tft() { return tft; }

void display_begin() {
    tft.init();
    tft.setRotation(0);
    tft.fillScreen(TFT_BLACK);
}

void display_color_test() {
    const uint16_t colors[] = {TFT_RED, TFT_GREEN, TFT_BLUE};
    for (uint16_t color : colors) {
        tft.fillScreen(color);
        delay(800);
    }
    tft.fillScreen(TFT_BLACK);
    tft.drawRect(0, 0, 240, 240, TFT_WHITE);  // borda: mostra se a imagem está deslocada
}

void display_info(const char* line1, const char* line2) {
    tft.fillRect(2, 80, 236, 90, TFT_BLACK);
    tft.setTextColor(TFT_WHITE, TFT_BLACK);
    tft.setTextDatum(MC_DATUM);
    tft.drawString(line1, 120, 105, 4);
    tft.drawString(line2, 120, 145, 2);
}

void backlight_set(int level_pct, bool inverted) {
    bl_level = constrain(level_pct, 0, 100);
    bl_inverted = inverted;
    analogWriteRange(PWM_RANGE);
    int duty = bl_level * PWM_RANGE / 100;
    analogWrite(BACKLIGHT_PIN, inverted ? PWM_RANGE - duty : duty);
}

int backlight_level() { return bl_level; }

bool backlight_inverted() { return bl_inverted; }

void display_set_gamma(int gamma) {
    tft.writecommand(0x26);  // GAMSET
    tft.writedata(gamma);
}
