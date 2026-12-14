#include "faces.h"
#include "trig.h"

#include <TFT_eSPI.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "clock_words.h"
#include "display.h"
#include "seven_seg.h"
#include "validate.h"

static const uint16_t BG = TFT_BLACK;
static const uint16_t WHITE = TFT_WHITE;
static const uint16_t ORANGE = TFT_ORANGE;
static const uint16_t GREY = TFT_LIGHTGREY;
static const uint16_t DIM = 0x6B4D;          // cinza médio
static const uint16_t AMBER = 0xFD80;        // LED âmbar aceso
static const uint16_t AMBER_GHOST = 0x28A0;  // segmento apagado, visível de leve
static const char* const WEEKDAYS[] = {"dom", "seg", "ter", "qua", "qui", "sex", "sáb"};

static TFT_eSPI& tft() { return display_tft(); }

// ---------- texto com acento: as fontes da TFT_eSPI só têm ASCII, então é, á, ê e ã ganham o sinal à mão ----------

static char mark_of(const unsigned char* p) {
    if (p[0] != 0xC3)
        return 0;
    switch (p[1]) {
    case 0xA1:
    case 0xA9:
        return '/';
    case 0xAA:
        return '^';
    case 0xA3:
        return '~';
    default:
        return 0;
    }
}

static void draw_mark(char kind, int cx, int base, int h, uint16_t color) {
    TFT_eSPI& t = tft();
    for (int dx = 0; dx < 2; ++dx) {  // 2 px de espessura
        if (kind == '/') {
            t.drawLine(cx - 1 + dx, base, cx + 2 + dx, base - h, color);
        } else if (kind == '^') {
            t.drawLine(cx - 3 + dx, base, cx + dx, base - h, color);
            t.drawLine(cx + dx, base - h, cx + 3 + dx, base, color);
        } else {
            t.drawLine(cx - 4, base - dx, cx - 2, base - h - dx + 1, color);
            t.drawLine(cx - 2, base - h - dx + 1, cx + 1, base - dx, color);
            t.drawLine(cx + 1, base - dx, cx + 3, base - h - dx + 1, color);
        }
    }
}

// Desenha UTF-8 com datum ML, MC ou MR (y = meio da linha). Devolve a largura.
static int draw_pt(const char* utf8, int x, int y, int font, uint8_t datum, uint16_t fg) {
    TFT_eSPI& t = tft();
    char ascii[48];
    fold_ascii(utf8, ascii, sizeof ascii);
    t.setTextDatum(datum);
    t.setTextColor(fg, BG);
    t.drawString(ascii, x, y, font);
    int w = t.textWidth(ascii, font);
    int left = datum == MC_DATUM ? x - w / 2 : datum == MR_DATUM ? x - w : x;
    int top = y - t.fontHeight(font) / 2;
    // altura do acento: 1 px acima das minúsculas (medido no simulador nas fontes 2 e 4)
    int base = top + 4;
    int h = font == 4 ? 3 : 2;
    int idx = 0;
    for (const unsigned char* p = reinterpret_cast<const unsigned char*>(utf8); *p && ascii[idx]; ++idx) {
        char kind = mark_of(p);
        if (kind) {
            char prefix[48];
            memcpy(prefix, ascii, idx);
            prefix[idx] = '\0';
            char one[2] = {ascii[idx], '\0'};
            draw_mark(kind, left + t.textWidth(prefix, font) + t.textWidth(one, font) / 2 - 1, base, h, fg);
        }
        p += *p < 0x80 ? 1 : *p >= 0xF0 ? 4 : *p >= 0xE0 ? 3 : 2;
    }
    return w;
}

// Temperatura com o grau desenhado (as fontes não têm °), alinhada à direita em right_x.
static void draw_temp(const FaceInfo& f, int right_x, int y, int font, uint16_t color) {
    if (!f.have_weather)
        return;
    TFT_eSPI& t = tft();
    char buf[8];
    snprintf(buf, sizeof buf, "%d", f.temp);
    int r = font == 4 ? 3 : 2;
    t.setTextDatum(MR_DATUM);
    t.setTextColor(color, BG);
    t.drawString(buf, right_x - 2 * r - 3, y, font);
    int top = y - t.fontHeight(font) / 2;
    t.drawCircle(right_x - r - 1, top + r + 3, r, color);
}

static void date_text(const FaceInfo& f, char* out, size_t len) {
    snprintf(out, len, "%s %02d/%02d", WEEKDAYS[f.wday % 7], f.mday, f.mon);
}

// ---------- 0: Clássico ----------

static void classic(const FaceInfo& f, bool changed) {
    if (!changed)
        return;
    TFT_eSPI& t = tft();
    char line[48];
    t.setTextDatum(MC_DATUM);

    char city[33];
    fold_ascii(f.city, city, sizeof city);
    t.fillRect(0, 8, 240, 24, BG);
    t.setTextColor(GREY, BG);
    t.drawString(city, 120, 20, 2);

    t.fillRect(0, 50, 240, 60, BG);
    t.setTextColor(WHITE, BG);
    if (f.synced) {
        snprintf(line, sizeof line, "%02d:%02d", f.hour, f.minute);
        t.drawString(line, 120, 80, 7);
    } else {
        t.drawString("--:--", 120, 80, 4);
    }

    t.fillRect(0, 122, 240, 30, BG);
    if (f.synced) {
        date_text(f, line, sizeof line);
        draw_pt(line, 120, 137, 4, MC_DATUM, GREY);
    }

    t.fillRect(0, 160, 240, 72, BG);
    if (f.have_weather) {
        snprintf(line, sizeof line, "%d C", f.temp);
        t.setTextDatum(MC_DATUM);
        t.setTextColor(ORANGE, BG);
        t.drawString(line, 120, 180, 4);
        int w = t.textWidth(line, 4);
        t.drawCircle(120 + w / 2 - t.textWidth("C", 4) - 4, 172, 3, ORANGE);
        t.setTextColor(GREY, BG);
        t.drawString(f.desc, 120, 212, 2);
    } else {
        t.setTextColor(DIM, BG);
        t.drawString("sem clima", 120, 195, 2);
    }
}

// ---------- 1: Gigante ----------

static void giant(const FaceInfo& f, bool changed) {
    if (!changed)
        return;
    TFT_eSPI& t = tft();
    char hh[4] = "--", mm[4] = "--";
    if (f.synced) {
        snprintf(hh, sizeof hh, "%02d", f.hour);
        snprintf(mm, sizeof mm, "%02d", f.minute);
    }
    t.setTextDatum(MC_DATUM);
    t.setTextPadding(t.textWidth("88", 8) + 8);  // sobrescreve sem apagar antes: não pisca
    t.setTextColor(WHITE, BG);
    t.drawString(hh, 120, 68, 8);
    t.setTextColor(ORANGE, BG);
    t.drawString(mm, 120, 152, 8);
    t.setTextPadding(0);

    t.fillRect(0, 200, 240, 30, BG);
    if (f.synced) {
        char line[24];
        date_text(f, line, sizeof line);
        draw_pt(line, 14, 214, 4, ML_DATUM, GREY);
    }
    draw_temp(f, 228, 214, 4, ORANGE);
}

// ---------- 2: Analógico ----------

static const int CX = 120, CY = 120, R = 113;
static float drawn_hour_deg = -1, drawn_min_deg = -1, drawn_sec_deg = -1;

static void polar(float deg, float r, int& x, int& y) {
    x = CX + static_cast<int>(lroundf(cos_deg(deg - 90) * r));
    y = CY + static_cast<int>(lroundf(sin_deg(deg - 90) * r));
}

static void hand(float deg, int len, int width, int tail, uint16_t color) {
    int tx, ty, bx, by, lx, ly, rx, ry;
    polar(deg, len, tx, ty);
    polar(deg + 180, tail, bx, by);
    polar(deg - 90, width, lx, ly);
    polar(deg + 90, width, rx, ry);
    TFT_eSPI& t = tft();
    t.fillTriangle(tx, ty, lx, ly, rx, ry, color);
    t.fillTriangle(bx, by, lx, ly, rx, ry, color);
}

static void second_hand(float deg, uint16_t color) {
    int tx, ty, bx, by;
    polar(deg, 98, tx, ty);
    polar(deg + 180, 18, bx, by);
    TFT_eSPI& t = tft();
    t.drawLine(bx, by, tx, ty, color);
    t.drawLine(bx + 1, by, tx + 1, ty, color);
}

static void dial() {
    TFT_eSPI& t = tft();
    for (int i = 0; i < 60; ++i) {
        int x0, y0, x1, y1;
        if (i % 5 == 0) {
            polar(i * 6, R - 13, x0, y0);
            polar(i * 6, R - 1, x1, y1);
            uint16_t c = i % 15 == 0 ? WHITE : GREY;
            t.drawLine(x0, y0, x1, y1, c);
            t.drawLine(x0 + 1, y0, x1 + 1, y1, c);
            if (i % 15 == 0) {
                t.drawLine(x0, y0 + 1, x1, y1 + 1, c);
            }
        } else {
            polar(i * 6, R - 4, x0, y0);
            t.fillCircle(x0, y0, 1, DIM);
        }
    }
}

static void analog(const FaceInfo& f, bool full, bool changed_minute) {
    TFT_eSPI& t = tft();
    if (full) {
        dial();
        drawn_hour_deg = drawn_min_deg = drawn_sec_deg = -1;
    }
    if (!f.synced) {
        if (changed_minute)
            draw_pt("sem hora", CX, CY, 4, MC_DATUM, DIM);
        return;
    }
    float hour_deg = (f.hour % 12) * 30.0f + f.minute * 0.5f;
    float min_deg = f.minute * 6.0f;
    float sec_deg = f.second * 6.0f;

    // apaga o que mudou (pintando com o fundo) e redesenha tudo por cima, na ordem: textos, horas, minutos, segundos
    if (drawn_sec_deg >= 0)
        second_hand(drawn_sec_deg, BG);
    if (drawn_hour_deg >= 0 && drawn_hour_deg != hour_deg)
        hand(drawn_hour_deg, 58, 5, 12, BG);
    if (drawn_min_deg >= 0 && drawn_min_deg != min_deg)
        hand(drawn_min_deg, 88, 4, 14, BG);

    // com padding o texto novo cobre o velho (de 10 para 9 graus, de "qua" para "qui") sem apagar antes
    t.setTextPadding(t.textWidth("-88", 4));
    draw_temp(f, CX + 22, CY - 50, 4, GREY);
    char line[24];
    date_text(f, line, sizeof line);
    t.setTextPadding(t.textWidth("qua 88/88", 2) + 8);
    draw_pt(line, CX, CY + 50, 2, MC_DATUM, GREY);
    t.setTextPadding(0);

    hand(hour_deg, 58, 5, 12, WHITE);
    hand(min_deg, 88, 4, 14, WHITE);
    second_hand(sec_deg, ORANGE);
    t.fillCircle(CX, CY, 5, ORANGE);
    t.fillCircle(CX, CY, 2, BG);
    drawn_hour_deg = hour_deg;
    drawn_min_deg = min_deg;
    drawn_sec_deg = sec_deg;
}

// ---------- 3: Retrô (LED de 7 segmentos) ----------

static void seven(int x, int y, int w, int h, int th, uint8_t mask) {
    int half = h / 2, r = th / 2;
    int hx = x + r + 1, hw = w - th - 2, vh = half - r - 2;
    const int16_t seg[7][4] = {
        {static_cast<int16_t>(hx), static_cast<int16_t>(y), static_cast<int16_t>(hw), static_cast<int16_t>(th)},  // a
        {static_cast<int16_t>(x + w - th), static_cast<int16_t>(y + r + 1), static_cast<int16_t>(th), static_cast<int16_t>(vh)},  // b
        {static_cast<int16_t>(x + w - th), static_cast<int16_t>(y + half + 1), static_cast<int16_t>(th), static_cast<int16_t>(vh)},  // c
        {static_cast<int16_t>(hx), static_cast<int16_t>(y + h - th), static_cast<int16_t>(hw), static_cast<int16_t>(th)},  // d
        {static_cast<int16_t>(x), static_cast<int16_t>(y + half + 1), static_cast<int16_t>(th), static_cast<int16_t>(vh)},  // e
        {static_cast<int16_t>(x), static_cast<int16_t>(y + r + 1), static_cast<int16_t>(th), static_cast<int16_t>(vh)},  // f
        {static_cast<int16_t>(hx), static_cast<int16_t>(y + half - r), static_cast<int16_t>(hw), static_cast<int16_t>(th)},  // g
    };
    for (int i = 0; i < 7; ++i)
        tft().fillRoundRect(seg[i][0], seg[i][1], seg[i][2], seg[i][3], r, mask & (1 << i) ? AMBER : AMBER_GHOST);
}

static const uint8_t DASH = 0x40;  // só o segmento do meio

static void retro(const FaceInfo& f, bool full, bool changed_minute) {
    TFT_eSPI& t = tft();
    const int top = 46, h = 88, w = 44, th = 9;
    if (changed_minute) {
        static const char* const DAYS[] = {"DOM", "SEG", "TER", "QUA", "QUI", "SEX", "SAB"};
        t.setTextDatum(MC_DATUM);
        t.setTextPadding(60);
        t.setTextColor(f.synced ? AMBER : AMBER_GHOST, BG);
        t.drawString(f.synced ? DAYS[f.wday % 7] : "---", 120, 22, 4);
        t.setTextPadding(0);

        const int xs[4] = {14, 66, 130, 182};
        int digits[4] = {f.hour / 10, f.hour % 10, f.minute / 10, f.minute % 10};
        for (int i = 0; i < 4; ++i)
            seven(xs[i], top, w, h, th, f.synced ? seg_mask(digits[i]) : DASH);

        // linha de baixo: dia.mês à esquerda, temperatura à direita
        const int by = 168, bw = 22, bh = 40, bt = 5;
        int date[4] = {f.mday / 10, f.mday % 10, f.mon / 10, f.mon % 10};
        const int dx[4] = {14, 40, 74, 100};
        for (int i = 0; i < 4; ++i)
            seven(dx[i], by, bw, bh, bt, f.synced ? seg_mask(date[i]) : DASH);
        t.fillRect(66, by + bh - 5, 5, 5, f.synced ? AMBER : AMBER_GHOST);

        bool temp_ok = f.have_weather && f.temp > -10 && f.temp < 100;
        uint8_t t0 = !temp_ok ? DASH : f.temp < 0 ? DASH : f.temp >= 10 ? seg_mask(f.temp / 10) : 0;
        uint8_t t1 = !temp_ok ? DASH : seg_mask(abs(f.temp) % 10);
        seven(158, by, bw, bh, bt, t0);
        seven(184, by, bw, bh, bt, t1);
        uint16_t ring = temp_ok ? AMBER : AMBER_GHOST;
        t.drawCircle(218, by + 6, 5, ring);
        t.drawCircle(218, by + 6, 4, ring);
    }
    // dois-pontos piscando a cada segundo
    uint16_t colon = f.synced && f.second % 2 == 0 ? AMBER : AMBER_GHOST;
    t.fillRoundRect(115, top + 22, 10, 10, 2, colon);
    t.fillRoundRect(115, top + h - 32, 10, 10, 2, colon);
    (void)full;
}

// ---------- 4: Por extenso ----------

// Quebra `text` (UTF-8) em até 2 linhas que caibam em max_w na fonte 4.
static int wrap(const char* text, int max_w, char lines[2][48]) {
    char ascii[48];
    fold_ascii(text, ascii, sizeof ascii);
    if (tft().textWidth(ascii, 4) <= max_w) {
        snprintf(lines[0], 48, "%s", text);
        return 1;
    }
    // maior começo que cabe, cortando num espaço
    const char* best = nullptr;
    for (const char* p = strchr(text, ' '); p; p = strchr(p + 1, ' ')) {
        char head[48];
        size_t n = static_cast<size_t>(p - text);
        if (n >= sizeof head)
            break;
        memcpy(head, text, n);
        head[n] = '\0';
        fold_ascii(head, ascii, sizeof ascii);
        if (tft().textWidth(ascii, 4) > max_w)
            break;
        best = p;
    }
    if (!best) {
        snprintf(lines[0], 48, "%s", text);
        return 1;
    }
    snprintf(lines[0], 48, "%.*s", static_cast<int>(best - text), text);
    snprintf(lines[1], 48, "%s", best + 1);
    return 2;
}

static void words(const FaceInfo& f, bool changed) {
    if (!changed)
        return;
    TFT_eSPI& t = tft();
    t.fillRect(0, 0, 240, 200, BG);
    if (!f.synced) {
        draw_pt("sem hora", 120, 100, 4, MC_DATUM, DIM);
    } else {
        char hp[32], mp[48], pp[24];
        time_words(f.hour, f.minute, hp, sizeof hp, mp, sizeof mp, pp, sizeof pp);
        char ml[2][48];
        int n_min = wrap(mp, 204, ml);
        const int line_h = 34;
        int lines = 1 + n_min + (pp[0] ? 1 : 0);
        int y = 100 - (lines - 1) * line_h / 2;
        draw_pt(hp, 18, y, 4, ML_DATUM, WHITE);
        for (int i = 0; i < n_min; ++i)
            draw_pt(ml[i], 18, y += line_h, 4, ML_DATUM, ORANGE);
        if (pp[0])
            draw_pt(pp, 18, y += line_h, 4, ML_DATUM, DIM);
    }
    t.fillRect(0, 204, 240, 30, BG);
    if (f.synced) {
        char line[24];
        date_text(f, line, sizeof line);
        draw_pt(line, 18, 218, 2, ML_DATUM, GREY);
    }
    draw_temp(f, 224, 218, 2, ORANGE);
}

// ---------- despacho ----------

static int drawn_minute = -99, drawn_second = -99;
static bool drawn_synced = false;
static uint32_t drawn_stamp = 0xFFFFFFFF;

void face_draw(int face, const FaceInfo& f, bool full) {
    full = full || f.synced != drawn_synced;  // "sem hora" some quando a hora chega
    int minute = f.synced ? f.hour * 60 + f.minute : -2;
    int second = f.synced ? f.second : -2;
    bool changed_minute = full || minute != drawn_minute || f.weather_stamp != drawn_stamp;
    if (!changed_minute && second == drawn_second)
        return;
    if (full)
        tft().fillScreen(BG);
    switch (face) {
    case 1:
        giant(f, changed_minute);
        break;
    case 2:
        analog(f, full, changed_minute);
        break;
    case 3:
        retro(f, full, changed_minute);
        break;
    case 4:
        words(f, changed_minute);
        break;
    default:
        classic(f, changed_minute);
        break;
    }
    drawn_minute = minute;
    drawn_second = second;
    drawn_stamp = f.weather_stamp;
    drawn_synced = f.synced;
}
