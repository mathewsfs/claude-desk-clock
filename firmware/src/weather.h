#pragma once

void clock_begin();
bool clock_synced();
int clock_hour();  // -1 sem hora

// Busca o clima a cada 10 min (1 min depois de uma falha). Só chama com WiFi conectado.
void weather_loop();
void weather_refresh_now();
// Desenha hora + clima. full = limpa a tela; senão só redesenha se o minuto ou o clima mudaram.
void weather_draw(bool full);
// Último clima lido (false se ainda não há).
bool weather_current(int& temp, const char*& desc);
