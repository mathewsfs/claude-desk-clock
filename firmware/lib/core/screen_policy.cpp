#include "screen_policy.h"

#include <ArduinoJson.h>
#include <string.h>

#include "validate.h"

void card_set(Card& card, uint32_t now_ms, uint32_t ttl_s, bool urgent) {
    card.present = true;
    card.urgent = urgent;
    card.until_ms = now_ms + ttl_s * 1000u;
}

bool card_active(const Card& card, uint32_t now_ms) {
    return card.present && static_cast<int32_t>(card.until_ms - now_ms) > 0;
}

bool card_keep(Card& card, uint32_t now_ms, uint32_t ttl_s) {
    if (!card_active(card, now_ms))
        return false;
    card.until_ms = now_ms + ttl_s * 1000u;
    return true;
}

void card_clear(Card& card) { card.present = false; }

bool card_visible(const Card& card, uint32_t now_ms, int mode) {
    return card_active(card, now_ms) && (mode == 2 || ((mode == 3 || mode == 4) && card.urgent));
}

uint32_t card_remaining_s(const Card& card, uint32_t now_ms) {
    return card_active(card, now_ms) ? (card.until_ms - now_ms) / 1000u : 0;
}

int rotation_parse(const char* json, RotationItem* out, int max) {
    JsonDocument doc;
    if (deserializeJson(doc, json) || !doc.is<JsonArrayConst>())
        return -1;
    JsonArrayConst list = doc.as<JsonArrayConst>();
    if (static_cast<int>(list.size()) > max)
        return -1;
    int n = 0;
    for (JsonObjectConst item : list) {
        if (item.isNull() || !item["seconds"].is<int>())
            return -1;
        int seconds = item["seconds"].as<int>();
        const char* type = item["type"] | "";
        if (seconds < 1 || seconds > 3600)
            return -1;
        RotationItem& slot = out[n++];
        slot.seconds = static_cast<uint16_t>(seconds);
        slot.name[0] = '\0';
        if (strcmp(type, "weather") == 0) {
            slot.is_gif = false;
        } else if (strcmp(type, "gif") == 0) {
            const char* name = item["name"] | "";
            if (!valid_name(name))
                return -1;
            slot.is_gif = true;
            strncpy(slot.name, name, sizeof slot.name - 1);
            slot.name[sizeof slot.name - 1] = '\0';
        } else {
            return -1;
        }
    }
    return n;
}

int rotation_next(const RotationItem* items, int n, int current, bool (*exists)(const char* name)) {
    for (int step = 1; step <= n; ++step) {
        int i = ((current < 0 ? -1 : current) + step) % n;
        if (!items[i].is_gif || exists(items[i].name))
            return i;
    }
    return -1;
}

bool mode_shows_gifs(int mode) { return mode == 1 || mode == 3; }

bool screen_keep(int pick, int current, bool gif_playing) { return gif_playing && pick >= 0 && pick == current; }

int screen_pick(int mode, const char* fixed, const RotationItem* items, int n, int current, bool (*exists)(const char* name)) {
    if (!mode_shows_gifs(mode))
        return PICK_CLOCK;
    if (fixed[0] && exists(fixed))
        return PICK_FIXED;
    for (int step = 1; step <= n; ++step) {
        int i = ((current < 0 ? -1 : current) + step) % n;
        if (items[i].is_gif && exists(items[i].name))
            return i;
    }
    return PICK_CLOCK;
}

bool is_night(int hour, int start, int end) {
    if (start == end)
        return false;
    if (start < end)
        return hour >= start && hour < end;
    return hour >= start || hour < end;
}
