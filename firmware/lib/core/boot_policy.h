#pragma once
#include <stdint.h>

// O último reinício foi por falha (exceção ou watchdog)? Código = rst_reason do SDK do ESP8266.
// Nesse caso o relógio sobe em modo seguro: um GIF que derruba o decodificador não vira laço de reinícios.
bool reset_was_crash(uint32_t reason);
