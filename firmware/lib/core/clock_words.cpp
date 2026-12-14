#include "clock_words.h"

#include <stdio.h>

static const char* const UNITS[] = {"", "um", "dois", "três", "quatro", "cinco", "seis", "sete", "oito", "nove"};
static const char* const TEENS[] = {"dez", "onze", "doze", "treze", "catorze", "quinze", "dezesseis", "dezessete", "dezoito", "dezenove"};
static const char* const TENS[] = {"", "", "vinte", "trinta", "quarenta", "cinquenta"};
static const char* const HOURS[] = {"", "uma", "duas", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze"};

static void number(int n, char* out, size_t len) {
    if (n < 10)
        snprintf(out, len, "%s", UNITS[n]);
    else if (n < 20)
        snprintf(out, len, "%s", TEENS[n - 10]);
    else if (n % 10)
        snprintf(out, len, "%s e %s", TENS[n / 10], UNITS[n % 10]);
    else
        snprintf(out, len, "%s", TENS[n / 10]);
}

void time_words(int hour, int minute, char* hour_part, size_t hour_len, char* minute_part, size_t minute_len, char* period,
                size_t period_len) {
    if (hour == 0)
        snprintf(hour_part, hour_len, "meia-noite");
    else if (hour == 12)
        snprintf(hour_part, hour_len, "meio-dia");
    else if (hour % 12 == 1)
        snprintf(hour_part, hour_len, "é uma");
    else
        snprintf(hour_part, hour_len, "são %s", HOURS[hour % 12]);

    if (minute == 0) {
        snprintf(minute_part, minute_len, "em ponto");
    } else if (minute == 30) {
        snprintf(minute_part, minute_len, "e meia");
    } else {
        char n[32];
        number(minute, n, sizeof n);
        snprintf(minute_part, minute_len, "e %s", n);
    }

    const char* p = hour == 0 || hour == 12 ? "" : hour < 6 ? "da madrugada" : hour < 12 ? "da manhã" : hour < 18 ? "da tarde" : "da noite";
    snprintf(period, period_len, "%s", p);
}
