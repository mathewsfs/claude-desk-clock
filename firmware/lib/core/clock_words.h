#pragma once
#include <stddef.h>

// Hora por extenso em português (UTF-8): "são dez" / "e quinze" / "da manhã". period fica vazio no meio-dia e na meia-noite.
void time_words(int hour, int minute, char* hour_part, size_t hour_len, char* minute_part, size_t minute_len, char* period,
                size_t period_len);
