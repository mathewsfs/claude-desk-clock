#include "weather.h"

#include <ArduinoJson.h>
#include <ESP8266HTTPClient.h>
#include <ESP8266WiFi.h>
#include <TFT_eSPI.h>
#include <time.h>

#include "display.h"
#include "faces.h"
#include "secrets.h"
#include "settings.h"
#include "validate.h"

static const uint32_t REFRESH_MS = 10UL * 60 * 1000;
static const uint32_t RETRY_MS = 60UL * 1000;

static bool have_weather = false;
static int temperature = 0;
static char description[40] = "";
static uint32_t last_fetch_ms = 0;
static bool fetched_once = false;
static bool failed_last = false;
static uint32_t weather_stamp = 0;

void clock_begin() {
    // Brasília: UTC-3 o ano todo, sem horário de verão (troque aqui para outro fuso)
    configTime(-3 * 3600, 0, "pool.ntp.org", "a.st1.ntp.br");
}

bool clock_synced() { return time(nullptr) > 1700000000; }

int clock_hour() {
    if (!clock_synced())
        return -1;
    time_t now = time(nullptr);
    struct tm t;
    localtime_r(&now, &t);
    return t.tm_hour;
}

static String url_encode(const char* s) {
    static const char HEX_DIGITS[] = "0123456789ABCDEF";
    String out;
    for (const unsigned char* p = reinterpret_cast<const unsigned char*>(s); *p; ++p) {
        if (isalnum(*p) || *p == '-' || *p == ',') {
            out += static_cast<char>(*p);
        } else {
            out += '%';
            out += HEX_DIGITS[*p >> 4];
            out += HEX_DIGITS[*p & 0x0F];
        }
    }
    return out;
}

static bool fetch() {
    WiFiClient client;
    HTTPClient http;
    http.setTimeout(5000);
    String url = String("http://api.openweathermap.org/data/2.5/weather?q=") + url_encode(settings().city) +
                 "&appid=" WEATHER_KEY "&units=metric&lang=pt_br";
    if (!http.begin(client, url))
        return false;
    int code = http.GET();
    bool ok = false;
    if (code == HTTP_CODE_OK) {
        JsonDocument filter;
        filter["main"]["temp"] = true;
        filter["weather"][0]["description"] = true;
        JsonDocument doc;
        if (!deserializeJson(doc, http.getStream(), DeserializationOption::Filter(filter)) &&
            doc["main"]["temp"].is<float>()) {
            temperature = static_cast<int>(lroundf(doc["main"]["temp"].as<float>()));
            fold_ascii(doc["weather"][0]["description"] | "", description, sizeof description);
            ok = true;
        }
    }
    http.end();
    return ok;
}

void weather_refresh_now() { fetched_once = false; }

void weather_loop() {
    uint32_t now = millis();
    uint32_t wait = failed_last ? RETRY_MS : REFRESH_MS;
    if (fetched_once && now - last_fetch_ms < wait)
        return;
    fetched_once = true;
    last_fetch_ms = now;
    bool ok = fetch();
    failed_last = !ok;
    if (ok) {
        have_weather = true;
        ++weather_stamp;
    }
}

bool weather_current(int& temp, const char*& desc) {
    temp = temperature;
    desc = description;
    return have_weather;
}

void weather_draw(bool full) {
    FaceInfo f{};
    f.synced = clock_synced();
    if (f.synced) {
        time_t now = time(nullptr);
        struct tm t{};
        localtime_r(&now, &t);
        f.hour = t.tm_hour;
        f.minute = t.tm_min;
        f.second = t.tm_sec;
        f.wday = t.tm_wday;
        f.mday = t.tm_mday;
        f.mon = t.tm_mon + 1;
    }
    f.have_weather = have_weather;
    f.temp = temperature;
    f.desc = description;
    f.city = settings().city;
    f.weather_stamp = weather_stamp;
    face_draw(settings().face, f, full);
}
