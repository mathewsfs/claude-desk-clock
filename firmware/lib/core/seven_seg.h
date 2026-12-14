#pragma once
#include <stdint.h>

// Segmentos acesos de um dígito de 7 segmentos. Bits: a=1 (topo), b=2, c=4, d=8 (base), e=16, f=32, g=64 (meio).
uint8_t seg_mask(int digit);
