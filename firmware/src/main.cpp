#include <Arduino.h>
#include <ESP8266WiFi.h>
#include <LittleFS.h>

#include "boot_policy.h"
#include "display.h"
#include "net.h"
#include "screen.h"
#include "settings.h"
#include "weather.h"
#include "web.h"

static bool screens_on = false;
static String shown;
static uint32_t last_check = 0;

void setup() {
    // o layout da flash é outro que o de fábrica: na primeira vez o LittleFS não monta e é formatado
    if (!LittleFS.begin()) {
        LittleFS.format();
        LittleFS.begin();
    }
    settings_load();
    display_begin();
    display_set_gamma(settings().gamma);
    backlight_set(settings().brightness, true);
    display_color_test();
    display_info("relogio " APP_VERSION, "conectando...");
    net_begin();
    clock_begin();
    web_begin();
    screen_begin(reset_was_crash(ESP.getResetInfoPtr()->reason));
}

void loop() {
    web_loop();
    net_loop();
    bool connected = WiFi.status() == WL_CONNECTED;
    if (net_ap_active()) {
        // socorro: a tela diz onde configurar pelo celular
        screens_on = false;
        String line = "socorro " + WiFi.softAPIP().toString();
        if (line != shown) {
            shown = line;
            display_info("Relogio-Setup", line.c_str());
        }
        return;
    }
    if (connected && !screens_on) {
        screens_on = true;  // depois da primeira conexão as telas seguem mesmo se o WiFi cair um pouco
        shown = "";
    }
    if (!screens_on)
        return;
    if (connected && millis() - last_check >= 1000) {
        last_check = millis();
        weather_loop();
    }
    screen_loop();
}
