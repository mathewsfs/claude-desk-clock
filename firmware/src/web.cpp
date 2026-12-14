#include "web.h"

#include <ArduinoJson.h>
#include <ESP8266HTTPUpdateServer.h>
#include <ESP8266WebServer.h>
#include <ESP8266WiFi.h>
#include <LittleFS.h>

#include "display.h"
#include "faces.h"
#include "net.h"
#include "screen.h"
#include "secrets.h"
#include "settings.h"
#include "validate.h"
#include "weather.h"

static ESP8266WebServer server(80);
static ESP8266HTTPUpdateServer updater;

static const char* TEXT = "text/plain; charset=utf-8";
static const size_t GIF_RESERVE = 65536;
static const char* const WWW_FILE = "/www/index.html";
static const size_t WWW_MAX = 65536;

static size_t fs_free() {
    FSInfo fs{};
    LittleFS.info(fs);
    return fs.totalBytes - fs.usedBytes;
}

static bool read_int(const char* name, int min, int max, int& out) {
    if (!server.hasArg(name))
        return false;
    const String& raw = server.arg(name);
    if (raw.isEmpty() || raw.length() > 5)
        return false;
    for (char c : raw)
        if (!isDigit(c))
            return false;
    out = raw.toInt();
    return out >= min && out <= max;
}

// ---------- envio de arquivos (cartão e biblioteca): grava em .tmp e só renomeia se tudo deu certo ----------

struct Upload {
    File file;
    int code;
    String error;
    String tmp_path;
    String final_path;
    size_t written;
    size_t free_at_start;
    size_t reserve;
    uint8_t head[10];
    size_t head_len;
    bool is_gif;      // confere o cabeçalho GIF
    size_t max_size;  // 0 = sem limite além da reserva
};

static Upload up;

static void upload_fail(int code, const String& msg) {
    if (up.code == 200) {
        up.code = code;
        up.error = msg;
    }
    if (up.file)
        up.file.close();
    if (!up.tmp_path.isEmpty())
        LittleFS.remove(up.tmp_path);
}

static void upload_start(const String& final_path, const String& tmp_path, size_t reserve, bool is_gif = true,
                         size_t max_size = 0) {
    up.code = 200;
    up.is_gif = is_gif;
    up.max_size = max_size;
    up.error = "";
    up.final_path = final_path;
    up.tmp_path = tmp_path;
    up.written = 0;
    up.head_len = 0;
    up.reserve = reserve;
    LittleFS.remove(tmp_path);
    up.free_at_start = fs_free();
    up.file = LittleFS.open(tmp_path, "w");
    if (!up.file)
        upload_fail(500, "não consegui abrir o arquivo");
}

static void upload_chunk(const uint8_t* buf, size_t len) {
    if (up.code != 200)
        return;
    if (up.max_size && up.written + len > up.max_size) {
        upload_fail(413, "arquivo grande demais");
        return;
    }
    while (up.is_gif && up.head_len < sizeof up.head && len > 0) {
        size_t take = min(len, sizeof up.head - up.head_len);
        memcpy(up.head + up.head_len, buf, take);
        up.head_len += take;
        if (up.head_len == sizeof up.head && !gif_header_ok(up.head, sizeof up.head)) {
            bool is_gif = memcmp(up.head, "GIF8", 4) == 0;
            upload_fail(is_gif ? 413 : 400, is_gif ? "GIF maior que 240x240" : "não é GIF");
            return;
        }
        break;
    }
    if (!upload_allowed(up.free_at_start, up.written + len, up.reserve)) {
        upload_fail(507, "sem espaço na flash");
        return;
    }
    if (up.file.write(buf, len) != len) {
        upload_fail(507, "falha ao gravar");
        return;
    }
    up.written += len;
}

static void upload_end() {
    if (up.code != 200)
        return;
    up.file.close();
    if (up.is_gif && up.head_len < sizeof up.head) {
        upload_fail(400, "não é GIF");
        return;
    }
    screen_release(up.final_path.c_str());
    // remove() do LittleFS apaga a pasta que fica vazia: garante a pasta e deixa o rename substituir o arquivo de uma vez
    int slash = up.final_path.lastIndexOf('/');
    if (slash > 0)
        LittleFS.mkdir(up.final_path.substring(0, slash));
    if (!LittleFS.rename(up.tmp_path, up.final_path))
        upload_fail(500, "não consegui salvar");
}

static void upload_handler(bool is_card) {
    HTTPUpload& u = server.upload();
    switch (u.status) {
    case UPLOAD_FILE_START: {
        if (is_card) {
            int ttl = 180;
            if (server.hasArg("ttl") && !read_int("ttl", 1, 3600, ttl)) {
                up.code = 200;
                up.tmp_path = "";
                upload_fail(400, "ttl de 1 a 3600");
                return;
            }
            int urgent = 0;
            if (server.hasArg("urgent") && !read_int("urgent", 0, 1, urgent)) {
                up.code = 200;
                up.tmp_path = "";
                upload_fail(400, "urgent: 0 ou 1");
                return;
            }
            upload_start(CARD_FILE, CARD_TMP, 0);
        } else {
            String name = server.hasArg("name") ? server.arg("name") : u.filename;
            if (!valid_name(name.c_str())) {
                up.code = 200;
                up.tmp_path = "";
                upload_fail(400, "nome inválido (letras, números, . _ -, até 31)");
                return;
            }
            upload_start(String(GIF_DIR) + name, GIF_TMP, GIF_RESERVE);
        }
        break;
    }
    case UPLOAD_FILE_WRITE:
        upload_chunk(u.buf, u.currentSize);
        break;
    case UPLOAD_FILE_END:
        upload_end();
        break;
    case UPLOAD_FILE_ABORTED:
        upload_fail(400, "envio interrompido");
        break;
    }
}

static void send_error_or(void (*ok)()) {
    if (up.code != 200) {
        server.send(up.code, TEXT, up.error);
        return;
    }
    ok();
}

// página de configuração: só com a senha da OTA (quem troca a página troca o que roda no navegador de quem abre)
static void www_upload_handler() {
    HTTPUpload& u = server.upload();
    switch (u.status) {
    case UPLOAD_FILE_START:
        if (!server.authenticate(OTA_USER, OTA_PASS)) {
            up.code = 200;
            up.tmp_path = "";
            upload_fail(401, "senha");
            return;
        }
        upload_start(WWW_FILE, "/www.tmp", GIF_RESERVE, false, WWW_MAX);
        break;
    case UPLOAD_FILE_WRITE:
        upload_chunk(u.buf, u.currentSize);
        break;
    case UPLOAD_FILE_END:
        upload_end();
        break;
    case UPLOAD_FILE_ABORTED:
        upload_fail(400, "envio interrompido");
        break;
    }
}

static void handle_www_done() {
    if (!server.authenticate(OTA_USER, OTA_PASS))
        return server.requestAuthentication();
    send_error_or([] { server.send(200, TEXT, "ok"); });
}

// ---------- rotas ----------

static void handle_status() {
    char screen[48];
    screen_name(screen, sizeof screen);
    int temp = 0;
    const char* raw_desc = "";
    bool have_weather = weather_current(temp, raw_desc);
    char temp_json[8] = "null";
    if (have_weather)
        snprintf(temp_json, sizeof temp_json, "%d", temp);
    char desc[40];  // o clima já vem em ASCII; aspas e barra sairiam do JSON
    size_t o = 0;
    for (const char* p = raw_desc; *p && o + 1 < sizeof desc; ++p)
        if (*p != '"' && *p != '\\')
            desc[o++] = *p;
    desc[o] = '\0';
    char body[704];
    snprintf(body, sizeof body,
             "{\"version\":\"%s\",\"uptime_s\":%lu,\"reset_reason\":\"%s\",\"heap_free\":%u,"
             "\"fs_free\":%u,\"rssi\":%d,\"reconnects\":%u,\"ap_active\":%s,"
             "\"backlight\":%d,\"backlight_inverted\":%s,\"screen\":\"%s\",\"card_ttl_s\":%u,\"time_synced\":%s,"
             "\"gamma\":%d,\"safe_mode\":%s,\"mode\":%d,\"face\":%d,\"gif_fixed\":\"%s\",\"temp\":%s,\"weather_desc\":\"%s\"}",
             APP_VERSION, static_cast<unsigned long>(millis() / 1000), ESP.getResetReason().c_str(),
             ESP.getFreeHeap(), static_cast<unsigned>(fs_free()), WiFi.RSSI(),
             static_cast<unsigned>(net_reconnects()), net_ap_active() ? "true" : "false", backlight_level(),
             backlight_inverted() ? "true" : "false", screen, static_cast<unsigned>(screen_card_remaining_s()),
             clock_synced() ? "true" : "false", settings().gamma, screen_safe_mode() ? "true" : "false",
             settings().mode, settings().face, settings().gif_fixed, temp_json, desc);
    server.send(200, "application/json", body);
}

static void handle_backlight() {
    int level = backlight_level();
    int inverted = backlight_inverted() ? 1 : 0;
    bool has_level = server.hasArg("level");
    bool has_invert = server.hasArg("invert");
    if ((!has_level && !has_invert) || (has_level && !read_int("level", 0, 100, level)) ||
        (has_invert && !read_int("invert", 0, 1, inverted))) {
        server.send(400, TEXT, "use level=0..100 e/ou invert=0|1");
        return;
    }
    backlight_set(level, inverted == 1);
    handle_status();
}

static void handle_card_done() {
    send_error_or([] {
        int ttl = 180;
        if (server.hasArg("ttl"))
            read_int("ttl", 1, 3600, ttl);
        int urgent = 0;
        if (server.hasArg("urgent"))
            read_int("urgent", 0, 1, urgent);
        screen_card_updated(ttl, urgent == 1);
        handle_status();
    });
}

static void handle_card_keep() {
    int ttl = 180;
    if (server.hasArg("ttl") && !read_int("ttl", 1, 3600, ttl)) {
        server.send(400, TEXT, "ttl de 1 a 3600");
        return;
    }
    if (!screen_card_keep(ttl)) {
        server.send(404, TEXT, "sem cartão ativo: envie de novo");
        return;
    }
    handle_status();
}

static void handle_card_clear() {
    screen_card_clear();
    handle_status();
}

static void handle_gif_done() {
    send_error_or([] { server.send(200, TEXT, "ok"); });
}

static void handle_gif_list() {
    JsonDocument doc;
    JsonArray files = doc["files"].to<JsonArray>();
    Dir dir = LittleFS.openDir(GIF_DIR);
    while (dir.next()) {
        String name = dir.fileName();
        if (name.endsWith(".tmp"))
            continue;
        JsonObject f = files.add<JsonObject>();
        f["name"] = name;
        f["size"] = dir.fileSize();
    }
    doc["fs_free"] = fs_free();
    String body;
    serializeJson(doc, body);
    server.send(200, "application/json", body);
}

static void handle_gif_file() {
    String name = server.arg("name");
    if (!valid_name(name.c_str())) {
        server.send(400, TEXT, "nome inválido");
        return;
    }
    File f = LittleFS.open(String(GIF_DIR) + name, "r");
    if (!f) {
        server.send(404, TEXT, "não existe");
        return;
    }
    server.sendHeader("Cache-Control", "max-age=60");
    server.streamFile(f, "image/gif");
    f.close();
}

static void handle_card_file() {
    File f = LittleFS.open(CARD_FILE, "r");
    if (!f) {
        server.send(404, TEXT, "sem cartão");
        return;
    }
    server.sendHeader("Cache-Control", "no-store");
    server.streamFile(f, "image/gif");
    f.close();
}

static void handle_settings_get() {
    JsonDocument doc;
    const Settings& s = settings();
    doc["brightness"] = s.brightness;
    doc["night_brightness"] = s.night_brightness;
    doc["night_start"] = s.night_start;
    doc["night_end"] = s.night_end;
    doc["city"] = s.city;
    doc["gamma"] = s.gamma;
    doc["mode"] = s.mode;
    doc["face"] = s.face;
    doc["gif_fixed"] = s.gif_fixed;
    String body;
    serializeJson(doc, body);
    server.send(200, "application/json", body);
}

static void handle_gif_delete() {
    String name = server.arg("name");
    if (!valid_name(name.c_str())) {
        server.send(400, TEXT, "nome inválido");
        return;
    }
    String path = String(GIF_DIR) + name;
    if (!LittleFS.exists(path)) {
        server.send(404, TEXT, "não existe");
        return;
    }
    screen_release(path.c_str());
    LittleFS.remove(path);
    if (name == settings().gif_fixed) {  // o fixo sumiu: volta a alternar
        settings().gif_fixed[0] = '\0';
        settings_save();
    }
    server.send(200, TEXT, "ok");
}

static void handle_rotation_get() {
    File f = LittleFS.open(ROTATION_FILE, "r");
    if (!f) {
        server.send(200, "application/json", "[]");
        return;
    }
    server.streamFile(f, "application/json");
    f.close();
}

static void handle_rotation_set() {
    static RotationItem parsed[16];
    const String& body = server.arg("plain");
    int n = rotation_parse(body.c_str(), parsed, 16);
    if (n < 0) {
        server.send(400, TEXT, "rotação inválida: [{\"type\":\"gif\",\"name\":\"x.gif\",\"seconds\":N}|{\"type\":\"weather\",\"seconds\":N}], até 16");
        return;
    }
    File f = LittleFS.open(ROTATION_FILE, "w");
    if (!f || f.print(body) != body.length()) {
        if (f)
            f.close();
        server.send(500, TEXT, "não consegui gravar");
        return;
    }
    f.close();
    screen_rotation_changed(parsed, n);
    server.send(200, TEXT, "ok");
}

static void handle_set() {
    Settings next = settings();
    struct Field {
        const char* name;
        int* target;
        int min;
        int max;
    } fields[] = {{"brightness", &next.brightness, 0, 100},
                  {"night_brightness", &next.night_brightness, 0, 100},
                  {"night_start", &next.night_start, 0, 23},
                  {"night_end", &next.night_end, 0, 23},
                  {"gamma", &next.gamma, 1, 8},
                  {"mode", &next.mode, 0, 4},
                  {"face", &next.face, 0, FACE_COUNT - 1}};
    bool any = false;
    for (Field& f : fields) {
        if (!server.hasArg(f.name))
            continue;
        any = true;
        if (!read_int(f.name, f.min, f.max, *f.target)) {
            server.send(400, TEXT, String(f.name) + " fora da faixa " + f.min + ".." + f.max);
            return;
        }
    }
    if (!valid_gamma(next.gamma)) {
        server.send(400, TEXT, "gamma: 1, 2, 4 ou 8");
        return;
    }
    bool gamma_changed = next.gamma != settings().gamma;
    bool face_changed = next.face != settings().face;
    if (server.hasArg("gif_fixed")) {
        any = true;
        String fixed = server.arg("gif_fixed");
        if (!fixed.isEmpty() && !valid_name(fixed.c_str())) {
            server.send(400, TEXT, "nome inválido");
            return;
        }
        if (!fixed.isEmpty() && !LittleFS.exists(String(GIF_DIR) + fixed)) {
            server.send(404, TEXT, "GIF não existe");
            return;
        }
        strncpy(next.gif_fixed, fixed.c_str(), sizeof next.gif_fixed - 1);
        next.gif_fixed[sizeof next.gif_fixed - 1] = '\0';
    }
    bool main_asked = server.hasArg("mode") || server.hasArg("gif_fixed");  // mesmo valor de novo também tira do modo seguro
    bool city_changed = false;
    if (server.hasArg("city")) {
        any = true;
        String city = server.arg("city");
        if (!valid_city(city.c_str())) {
            server.send(400, TEXT, "cidade inválida");
            return;
        }
        city_changed = city != next.city;
        strncpy(next.city, city.c_str(), sizeof next.city - 1);
        next.city[sizeof next.city - 1] = '\0';
    }
    if (!any) {
        server.send(400, TEXT, "use brightness, night_brightness, night_start, night_end, city, gamma, mode, face ou gif_fixed");
        return;
    }
    settings() = next;
    if (!settings_save()) {
        server.send(500, TEXT, "não consegui gravar");
        return;
    }
    if (city_changed)
        weather_refresh_now();
    if (gamma_changed)
        display_set_gamma(next.gamma);
    if (main_asked)
        screen_main_changed();
    if (face_changed)
        screen_face_changed();
    server.send(200, TEXT, "ok");
}

static void handle_root() {
    // a página completa mora na flash; no socorro (ou sem ela) vale a mínima embutida, que não depende de arquivo
    if (!net_ap_active()) {
        File f = LittleFS.open(WWW_FILE, "r");
        if (f) {
            server.sendHeader("Cache-Control", "no-cache");
            server.streamFile(f, "text/html; charset=utf-8");
            f.close();
            return;
        }
    }
    String page = F("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                    "<title>Relógio</title><h1>Relógio " APP_VERSION "</h1>");
    if (net_ap_active())
        page += F("<form method=post action=/wifi><p>Rede <input name=ssid maxlength=32></p>"
                  "<p>Senha <input name=pass type=password maxlength=64></p><button>Salvar e reiniciar</button></form>");
    page += F("<p><a href=/status>status</a> · <a href=/update>enviar firmware</a></p>");
    server.send(200, "text/html; charset=utf-8", page);
}

static void handle_wifi() {
    if (!net_ap_active()) {
        server.send(403, TEXT, "só com o ponto de acesso de socorro ativo");
        return;
    }
    String ssid = server.arg("ssid");
    String pass = server.arg("pass");
    if (ssid.isEmpty() || ssid.length() > 32 || pass.length() > 64) {
        server.send(400, TEXT, "rede de 1 a 32 caracteres, senha até 64");
        return;
    }
    if (!net_save_wifi(ssid, pass)) {
        server.send(500, TEXT, "não consegui gravar");
        return;
    }
    server.send(200, TEXT, "salvo, reiniciando");
    delay(500);
    ESP.restart();
}

static void handle_restart() {
    server.send(200, TEXT, "reiniciando");
    delay(500);
    ESP.restart();
}

void web_begin() {
    server.on("/", HTTP_GET, handle_root);
    server.on("/status", HTTP_GET, handle_status);
    server.on("/backlight", HTTP_GET, handle_backlight);
    server.on("/card", HTTP_POST, handle_card_done, [] { upload_handler(true); });
    server.on("/card/keep", HTTP_GET, handle_card_keep);
    server.on("/card/clear", HTTP_GET, handle_card_clear);
    server.on("/card/file", HTTP_GET, handle_card_file);
    server.on("/gif/upload", HTTP_POST, handle_gif_done, [] { upload_handler(false); });
    server.on("/gif/list", HTTP_GET, handle_gif_list);
    server.on("/gif/delete", HTTP_GET, handle_gif_delete);
    server.on("/gif/file", HTTP_GET, handle_gif_file);
    server.on("/settings", HTTP_GET, handle_settings_get);
    server.on("/www/upload", HTTP_POST, handle_www_done, www_upload_handler);
    server.on("/rotation", HTTP_GET, handle_rotation_get);
    server.on("/rotation", HTTP_POST, handle_rotation_set);
    server.on("/set", HTTP_GET, handle_set);
    server.on("/wifi", HTTP_POST, handle_wifi);
    server.on("/restart", HTTP_GET, handle_restart);
    server.onNotFound([] { server.send(404, TEXT, "não existe"); });
    updater.setup(&server, "/update", OTA_USER, OTA_PASS);
    server.begin();
}

void web_loop() { server.handleClient(); }
