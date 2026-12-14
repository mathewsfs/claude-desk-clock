#include "gif_player.h"

#include <AnimatedGIF.h>
#include <Arduino.h>
#include <LittleFS.h>
#include <TFT_eSPI.h>
#include <new>
#include <string.h>

#include "display.h"

static const int SCREEN = 240;
static const int MIN_FRAME_MS = 20;
static const int STILL_REFRESH_MS = 1000;  // GIF de um quadro: não redesenhar sem parar

// alocado só enquanto toca: a tela de clima devolve ~26 KB, que a gravação pela rede precisa
static AnimatedGIF* gif = nullptr;
static File gif_file;
static bool active = false;
static char current_path[48] = "";
static int offset_x = 0;
static int offset_y = 0;
static uint32_t next_frame_ms = 0;
static uint16_t line_buf[SCREEN];

static void* gif_open_file(const char* name, int32_t* size) {
    gif_file = LittleFS.open(name, "r");
    if (!gif_file)
        return nullptr;
    *size = gif_file.size();
    return &gif_file;
}

static void gif_close_file(void* handle) {
    if (handle)
        static_cast<File*>(handle)->close();
}

static int32_t gif_read_file(GIFFILE* pfile, uint8_t* buf, int32_t len) {
    File* f = static_cast<File*>(pfile->fHandle);
    int32_t n = len;
    // como nos exemplos da biblioteca: ler até o último byte quebra o seek depois
    if (pfile->iSize - pfile->iPos < len)
        n = pfile->iSize - pfile->iPos - 1;
    if (n <= 0)
        return 0;
    n = f->read(buf, n);
    pfile->iPos = f->position();
    return n;
}

static int32_t gif_seek_file(GIFFILE* pfile, int32_t position) {
    File* f = static_cast<File*>(pfile->fHandle);
    f->seek(position);
    pfile->iPos = static_cast<int32_t>(f->position());
    return pfile->iPos;
}

static void gif_draw(GIFDRAW* draw) {
    TFT_eSPI& tft = display_tft();
    int width = draw->iWidth;
    int x0 = offset_x + draw->iX;
    int y = offset_y + draw->iY + draw->y;
    if (x0 + width > SCREEN)
        width = SCREEN - x0;
    if (y >= SCREEN || x0 >= SCREEN || width < 1)
        return;
    uint8_t* s = draw->pPixels;
    uint16_t* palette = draw->pPalette;
    if (draw->ucDisposalMethod == 2) {
        for (int x = 0; x < width; ++x)
            if (s[x] == draw->ucTransparent)
                s[x] = draw->ucBackground;
        draw->ucHasTransparency = 0;
    }
    if (!draw->ucHasTransparency) {
        for (int x = 0; x < width; ++x)
            line_buf[x] = palette[s[x]];
        tft.setAddrWindow(x0, y, width, 1);
        tft.pushPixels(line_buf, width);
        return;
    }
    // com transparência: só os trechos opacos são desenhados
    uint8_t transparent = draw->ucTransparent;
    int x = 0;
    while (x < width) {
        int start = x;
        int count = 0;
        while (x < width && s[x] != transparent)
            line_buf[count++] = palette[s[x++]];
        if (count) {
            tft.setAddrWindow(x0 + start, y, count, 1);
            tft.pushPixels(line_buf, count);
        }
        while (x < width && s[x] == transparent)
            ++x;
    }
}

void player_close() {
    if (gif) {
        if (active)
            gif->close();
        delete gif;
        gif = nullptr;
    }
    active = false;
    current_path[0] = '\0';
}

bool player_open(const char* path) {
    player_close();
    gif = new (std::nothrow) AnimatedGIF;
    if (!gif)
        return false;
    gif->begin(BIG_ENDIAN_PIXELS);
    if (!gif->open(path, gif_open_file, gif_close_file, gif_read_file, gif_seek_file, gif_draw)) {
        player_close();
        return false;
    }
    int w = gif->getCanvasWidth();
    int h = gif->getCanvasHeight();
    if (w < 1 || w > SCREEN || h < 1 || h > SCREEN) {
        active = true;  // para o player_close fechar o arquivo
        player_close();
        return false;
    }
    offset_x = (SCREEN - w) / 2;
    offset_y = (SCREEN - h) / 2;
    // tela cheia: o primeiro quadro cobre tudo, então trocar de GIF não pisca; menor que a tela: limpa as bordas
    if (w < SCREEN || h < SCREEN)
        display_tft().fillScreen(TFT_BLACK);
    strncpy(current_path, path, sizeof current_path - 1);
    current_path[sizeof current_path - 1] = '\0';
    active = true;
    next_frame_ms = millis();
    return true;
}

bool player_tick() {
    if (!active)
        return true;
    uint32_t now = millis();
    if (static_cast<int32_t>(now - next_frame_ms) < 0)
        return true;
    TFT_eSPI& tft = display_tft();
    int delay_ms = 0;
    tft.startWrite();
    int result = gif->playFrame(false, &delay_ms);
    tft.endWrite();
    if (result < 0) {
        player_close();
        return false;
    }
    if (result == 0)
        gif->reset();  // fim da animação: recomeça
    if (delay_ms < MIN_FRAME_MS)
        delay_ms = result == 0 ? STILL_REFRESH_MS : MIN_FRAME_MS;
    next_frame_ms = now + delay_ms;
    return true;
}

bool player_active() { return active; }

const char* player_path() { return current_path; }
