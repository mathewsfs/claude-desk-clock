#include "net.h"

#include <ESP8266WiFi.h>
#include <LittleFS.h>

#include "net_policy.h"
#include "secrets.h"

static const char* WIFI_FILE = "/wifi.txt";
static const uint32_t AP_RETRY_MS = 60000;

static NetState state{};
static uint32_t reconnects = 0;
static uint32_t last_tick = 0;
static uint32_t last_retry = 0;
static String ssid;
static String pass;

static String read_line(File& f) {
    String line = f.readStringUntil('\n');
    if (line.endsWith("\r"))
        line.remove(line.length() - 1);
    return line;
}

static void load_credentials() {
    File f = LittleFS.open(WIFI_FILE, "r");
    if (f) {
        ssid = read_line(f);
        pass = read_line(f);
        f.close();
    }
    if (ssid.isEmpty()) {
        ssid = WIFI_SSID;
        pass = WIFI_PASS;
    }
}

void net_begin() {
    load_credentials();
    WiFi.persistent(false);  // não regrava as credenciais na flash a cada begin
    WiFi.mode(WIFI_STA);
    WiFi.hostname("relogio");
    WiFi.setAutoReconnect(true);
    WiFi.begin(ssid, pass);
    uint32_t now = millis();
    state = NetState{false, false, false, now, now};
}

void net_loop() {
    uint32_t now = millis();
    if (now - last_tick < 1000)
        return;
    last_tick = now;

    bool connected = WiFi.status() == WL_CONNECTED;
    if (connected && !state.connected) {
        if (state.ever_connected)
            ++reconnects;
        state.ever_connected = true;
    }
    if (!connected && state.connected)
        state.disconnected_since_ms = now;
    state.connected = connected;

    switch (net_decide(state, now)) {
    case NetAction::StartAp:
        WiFi.mode(WIFI_AP_STA);
        WiFi.softAP(AP_SSID, AP_PASS);
        WiFi.setAutoReconnect(false);  // com o AP no ar, tentar sem parar faz o AP pular de canal
        state.ap_active = true;
        last_retry = now;
        break;
    case NetAction::StopAp:
        WiFi.softAPdisconnect(true);
        WiFi.mode(WIFI_STA);
        WiFi.setAutoReconnect(true);
        state.ap_active = false;
        break;
    case NetAction::Restart:
        ESP.restart();
        break;
    case NetAction::None:
        break;
    }

    if (state.ap_active && !connected && now - last_retry >= AP_RETRY_MS) {
        last_retry = now;
        WiFi.begin(ssid, pass);
    }
}

bool net_ap_active() { return state.ap_active; }

uint32_t net_reconnects() { return reconnects; }

bool net_save_wifi(const String& new_ssid, const String& new_pass) {
    File f = LittleFS.open(WIFI_FILE, "w");
    if (!f)
        return false;
    f.print(new_ssid + "\n" + new_pass + "\n");
    f.close();
    return true;
}
