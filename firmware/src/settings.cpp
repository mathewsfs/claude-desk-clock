#include "settings.h"

#include <ArduinoJson.h>
#include <LittleFS.h>
#include <string.h>

#include "secrets.h"
#include "validate.h"

static const char* SETTINGS_FILE = "/settings.json";
// valores lidos do firmware de fábrica em 14/12/2026
static Settings current{52, 39, 18, 7, WEATHER_CITY, 1, 0, 0};

Settings& settings() { return current; }

bool valid_city(const char* city) {
    size_t len = strlen(city);
    if (len == 0 || len > 32)
        return false;
    for (size_t i = 0; i < len; ++i) {
        unsigned char c = city[i];
        bool ok = c >= 0x80 || isalnum(c) || c == ' ' || c == '-' || c == ',';
        if (!ok)
            return false;
    }
    return true;
}

static int clamp_or(JsonVariantConst v, int lo, int hi, int fallback) {
    if (!v.is<int>())
        return fallback;
    int x = v.as<int>();
    return x < lo || x > hi ? fallback : x;
}

void settings_load() {
    File f = LittleFS.open(SETTINGS_FILE, "r");
    if (!f)
        return;
    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, f);
    f.close();
    if (err)
        return;
    current.brightness = clamp_or(doc["brightness"], 0, 100, current.brightness);
    current.night_brightness = clamp_or(doc["night_brightness"], 0, 100, current.night_brightness);
    current.night_start = clamp_or(doc["night_start"], 0, 23, current.night_start);
    current.night_end = clamp_or(doc["night_end"], 0, 23, current.night_end);
    int gamma = clamp_or(doc["gamma"], 1, 8, current.gamma);
    if (valid_gamma(gamma))
        current.gamma = gamma;
    current.card_mode = clamp_or(doc["card_mode"], 0, 2, current.card_mode);
    current.face = clamp_or(doc["face"], 0, 4, current.face);
    const char* city = doc["city"] | "";
    if (valid_city(city)) {
        strncpy(current.city, city, sizeof current.city - 1);
        current.city[sizeof current.city - 1] = '\0';
    }
}

bool settings_save() {
    JsonDocument doc;
    doc["brightness"] = current.brightness;
    doc["night_brightness"] = current.night_brightness;
    doc["night_start"] = current.night_start;
    doc["night_end"] = current.night_end;
    doc["city"] = current.city;
    doc["gamma"] = current.gamma;
    doc["card_mode"] = current.card_mode;
    doc["face"] = current.face;
    File f = LittleFS.open("/settings.tmp", "w");
    if (!f)
        return false;
    bool ok = serializeJson(doc, f) > 0;
    f.close();
    if (!ok)
        return false;
    LittleFS.remove(SETTINGS_FILE);
    return LittleFS.rename("/settings.tmp", SETTINGS_FILE);
}
