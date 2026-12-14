#pragma once

// Toca um GIF do LittleFS em loop, sem bloquear: player_tick() desenha o próximo quadro quando chega a hora.
bool player_open(const char* path);
void player_close();
// false se o GIF deu erro no meio (quem chama troca de tela).
bool player_tick();
bool player_active();
const char* player_path();
