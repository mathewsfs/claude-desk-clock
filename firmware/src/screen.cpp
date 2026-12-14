#include "screen.h"

#include <Arduino.h>
#include <LittleFS.h>
#include <string.h>

#include "display.h"
#include "gif_player.h"
#include "settings.h"
#include "weather.h"

enum class Mode { None, Card, Gif, Weather };

static const int MAX_ITEMS = 16;
static Card card{};
static RotationItem items[MAX_ITEMS];
static int item_count = 0;
static int current_item = -1;
static uint32_t item_started_ms = 0;
static Mode mode = Mode::None;
static bool card_reload = false;
static uint32_t last_brightness_check = 0;
static int applied_brightness = -1;
static bool safe_mode = false;
static char playing[32] = "";  // GIF na tela, para o /status

static void gif_path(const char* name, char* out, size_t len) { snprintf(out, len, "%s%s", GIF_DIR, name); }

static bool gif_exists(const char* name) {
    char path[48];
    gif_path(name, path, sizeof path);
    return LittleFS.exists(path);
}

static void load_rotation() {
    File f = LittleFS.open(ROTATION_FILE, "r");
    if (!f) {
        item_count = 0;
        return;
    }
    String json = f.readString();
    f.close();
    int n = rotation_parse(json.c_str(), items, MAX_ITEMS);
    item_count = n < 0 ? 0 : n;
}

static void show_weather() {
    if (mode == Mode::Weather)
        return;  // nova tentativa sem GIF mostrável: redesenhar a tela toda piscaria a cada 30 s
    player_close();
    mode = Mode::Weather;
    weather_draw(true);
}

static void advance() {
    item_started_ms = millis();
    const Settings& s = settings();
    int pick = screen_pick(s.mode, safe_mode ? "" : s.gif_fixed, items, item_count, current_item, gif_exists);
    if (screen_keep(pick, current_item, mode == Mode::Gif))
        return;
    current_item = pick;
    if (pick == PICK_CLOCK) {
        show_weather();
        return;
    }
    const char* name = pick == PICK_FIXED ? s.gif_fixed : items[pick].name;
    char path[48];
    gif_path(name, path, sizeof path);
    if (player_open(path)) {
        mode = Mode::Gif;
        strncpy(playing, name, sizeof playing - 1);
        playing[sizeof playing - 1] = '\0';
    } else {
        show_weather();  // GIF corrompido: relógio no lugar dele até a próxima tentativa
    }
}

static void apply_brightness() {
    const Settings& s = settings();
    int hour = clock_hour();
    int level = hour >= 0 && is_night(hour, s.night_start, s.night_end) ? s.night_brightness : s.brightness;
    if (level != applied_brightness) {
        applied_brightness = level;
        backlight_set(level, backlight_inverted());
    }
}

void screen_begin(bool safe) {
    LittleFS.mkdir("/gifs");
    LittleFS.remove(CARD_FILE);  // cartão de antes do reinício já está velho
    LittleFS.remove(CARD_TMP);   // sobras de envio cortado por queda de energia
    LittleFS.remove(GIF_TMP);
    safe_mode = safe;
    if (!safe_mode)
        load_rotation();
}

bool screen_safe_mode() { return safe_mode; }

void screen_loop() {
    uint32_t now = millis();
    if (now - last_brightness_check >= 1000) {
        last_brightness_check = now;
        apply_brightness();
    }
    if (card_visible(card, now, settings().mode)) {
        if (mode != Mode::Card || card_reload) {
            card_reload = false;
            if (player_open(CARD_FILE)) {
                mode = Mode::Card;
            } else {
                card_clear(card);
                mode = Mode::None;
            }
        }
    } else if (mode == Mode::Card || mode == Mode::None) {
        current_item = -1;
        advance();
    } else if (mode_shows_gifs(settings().mode) && !(current_item == PICK_FIXED && mode == Mode::Gif)) {
        // passa a lista; sem GIF mostrável (ainda não enviado, ou o fixo falhou), tenta de novo a cada 30 s
        uint32_t slot_ms = current_item >= 0 ? static_cast<uint32_t>(items[current_item].seconds) * 1000u : 30000u;
        if (now - item_started_ms >= slot_ms)
            advance();
    }

    if (mode == Mode::Card || mode == Mode::Gif) {
        if (!player_tick()) {
            if (mode == Mode::Card)
                card_clear(card);
            show_weather();
        }
    } else if (mode == Mode::Weather) {
        weather_draw(false);
    }
}

void screen_card_updated(uint32_t ttl_s, bool urgent) {
    card_set(card, millis(), ttl_s, urgent);
    card_reload = true;
}

bool screen_card_keep(uint32_t ttl_s) { return card_keep(card, millis(), ttl_s); }

void screen_card_clear() {
    card_clear(card);
    screen_release(CARD_FILE);
    LittleFS.remove(CARD_FILE);
}

void screen_rotation_changed(const RotationItem* new_items, int n) {
    memcpy(items, new_items, sizeof(RotationItem) * n);
    item_count = n;
    safe_mode = false;
    if (mode != Mode::Card) {
        current_item = -1;
        advance();
    }
}

void screen_release(const char* path) {
    if (player_active() && strcmp(player_path(), path) == 0) {
        player_close();
        mode = Mode::None;  // o laço escolhe a próxima tela
    }
}

void screen_main_changed() {
    if (safe_mode) {
        safe_mode = false;
        load_rotation();
    }
    if (mode != Mode::Card) {
        current_item = -1;
        advance();
    }
}

void screen_face_changed() {
    if (mode == Mode::Weather)
        weather_draw(true);
}

uint32_t screen_card_remaining_s() { return card_remaining_s(card, millis()); }

void screen_name(char* out, size_t len) {
    if (mode == Mode::Card)
        snprintf(out, len, "card");
    else if (mode == Mode::Gif)
        snprintf(out, len, "gif:%s", playing);
    else
        snprintf(out, len, "weather");
}
