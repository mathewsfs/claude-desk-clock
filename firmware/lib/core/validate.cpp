#include "validate.h"

#include <string.h>

bool valid_name(const char* name) {
    size_t len = strlen(name);
    if (len == 0 || len > 31 || strstr(name, ".."))
        return false;
    for (size_t i = 0; i < len; ++i) {
        char c = name[i];
        bool ok = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '.' || c == '_' ||
                  c == '-';
        if (!ok)
            return false;
    }
    return true;
}

bool gif_header_ok(const uint8_t* head, size_t len) {
    if (len < 10 || (memcmp(head, "GIF87a", 6) != 0 && memcmp(head, "GIF89a", 6) != 0))
        return false;
    unsigned width = head[6] | (head[7] << 8);
    unsigned height = head[8] | (head[9] << 8);
    return width >= 1 && width <= 240 && height >= 1 && height <= 240;
}

bool upload_allowed(size_t fs_free, size_t incoming, size_t reserve) {
    return incoming <= fs_free && fs_free - incoming >= reserve;
}

// U+00C0..U+00FF (segundo byte 0x80..0xBF depois de 0xC3) sem acento
static const char LATIN1_FOLD[] = "AAAAAAACEEEEIIII"
                                  "DNOOOOOxOUUUUY?s"
                                  "aaaaaaaceeeeiiii"
                                  "dnooooo?ouuuuy?y";

void fold_ascii(const char* in, char* out, size_t out_len) {
    if (out_len == 0)
        return;
    size_t o = 0;
    const unsigned char* p = reinterpret_cast<const unsigned char*>(in);
    while (*p && o + 1 < out_len) {
        unsigned char c = *p;
        if (c < 0x80) {
            out[o++] = static_cast<char>(c);
            ++p;
            continue;
        }
        if (c == 0xC3 && p[1] >= 0x80 && p[1] <= 0xBF) {
            out[o++] = LATIN1_FOLD[p[1] - 0x80];
            p += 2;
            continue;
        }
        size_t extra = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : c >= 0xC0 ? 1 : 0;
        out[o++] = '?';
        ++p;
        for (size_t i = 0; i < extra && *p >= 0x80 && *p <= 0xBF; ++i)
            ++p;
    }
    out[o] = '\0';
}

bool valid_gamma(int gamma) { return gamma == 1 || gamma == 2 || gamma == 4 || gamma == 8; }
