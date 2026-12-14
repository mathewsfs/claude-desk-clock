#pragma once

// Seno e cosseno em graus sem a libm: o sinf/cosf do ESP8266 traz ~1 KB de tabelas para a RAM.
// Aproximação de Bhaskara I, erro máximo ~0,0016 (menos de 0,2 px no raio de 113).
float sin_deg(float deg);
float cos_deg(float deg);
