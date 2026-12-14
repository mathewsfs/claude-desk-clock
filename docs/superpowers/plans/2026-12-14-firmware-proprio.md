# Firmware próprio do relógio — plano de execução

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** trocar o firmware fechado do relógio JUZIPi SD Pro (ESP8266) por um nosso, gravado só pela rede, com cartão do Claude por cima de uma rotação de GIFs e hora + clima, e adaptar o daemon do PC.

**Architecture:** firmware Arduino/PlatformIO em `firmware/`. A lógica pura (política de rede, validade do cartão, rotação, noturno, validações) fica em `firmware/lib/core` e é testada no PC com `pio test -e native`. O hardware (tela, WiFi, servidor HTTP, LittleFS) fica em `firmware/src`. O lado do PC (`clock_api.py`, `claude_status_daemon.py`) fala com a API nova.

**Tech Stack:** PlatformIO 6.2 (brew), platform espressif8266 (Arduino core 3.x), TFT_eSPI, AnimatedGIF (bitbank2), ArduinoJson 7, Unity (testes native), Python 3 stdlib + Pillow (já usado).

**Spec:** `docs/2026-12-14-firmware-proprio-design.md`

## Global Constraints

- Imagem do firmware sempre ≤ 491520 bytes (480 KB). Conferir com `stat -c %s firmware/.pio/build/relogio/firmware.bin` depois de cada build.
- Build para 4 MB, `board_build.flash_mode = dio`, `board_build.ldscript = eagle.flash.4m2m.ld`, LittleFS.
- Tela: ST7789 240x240 sem CS, SPI mode 3, CLK GPIO14, MOSI GPIO13, DC GPIO0, RST GPIO2, luz de fundo PWM GPIO5 (provavelmente invertida). Não confirmado.
- Nenhuma resposta da API expõe a senha do WiFi, a senha do OTA, a senha do ponto de acesso ou a chave do clima.
- Segredos só em `firmware/include/secrets.h` (gerado, fora do git) e em um arquivo local de credenciais do dono.
- Erros da API com código HTTP de erro e mensagem curta em português.
- Fuso fixo UTC-3; NTP `pool.ntp.org` com reserva `a.st1.ntp.br`.
- Validade do cartão: 180 s, renovada a cada 60 s. Ponto de acesso de socorro depois de 3 min sem conectar desde o boot; reinício depois de 10 min desconectado, se já tinha conectado.
- Reserva de 64 KB livres na flash para o cartão.
- Git local em `smart-clock` sem remoto; **nenhum commit sem pedido do dono** (CLAUDE.md global).
- **Sem plano B físico**: não há adaptador USB-serial. A base (Task 4) leva só o que mantém rede e OTA vivas.
- Antes de cada gravação no relógio, avisar o dono e gravar só com ele presente (ele precisa olhar a tela).

## Review Focus

1. Envio interrompido no meio (cartão ou GIF): o arquivo pela metade nunca toca e o anterior continua (grava em `.tmp` e renomeia só no fim).
2. Roteador reinicia (queda curta, < 10 min): reconecta sem reiniciar o relógio, e o cartão expira certo se o PC sumir. Coberto por teste de `net_policy` e `card_policy`.
3. `millis()` dá a volta (49 dias): todas as contas de tempo usam subtração sem sinal. Teste com tempos perto de `0xFFFFFFFF` nas duas políticas.
4. Arquivo que não é GIF, GIF corrompido ou maior que 240x240: recusado no envio por `gif_header_ok()` (teste native), e um GIF que falha ao abrir é pulado na rotação, sem laço de reinício.
5. Flash cheia: envio recusado com HTTP 507 antes de gravar, mantendo a reserva de 64 KB (teste de `upload_allowed()`).

---

### Task 1: Ferramentas, esqueleto e segredos

**Files:**
- Create: `.gitignore`, `firmware/platformio.ini`, `firmware/src/main.cpp` (vazio por enquanto: `setup`/`loop` sem nada), `firmware/include/secrets.example.h`, `firmware/test/test_smoke/test_main.cpp`, `tools/make_secrets.py`

**Interfaces:**
- Produces: `secrets.h` com `WIFI_SSID`, `WIFI_PASS`, `OTA_USER` (`"relogio"`), `OTA_PASS`, `AP_SSID` (`"Relogio-Setup"`), `AP_PASS`, `WEATHER_KEY`, `WEATHER_CITY` (`"Sao Paulo,BR"`), como `#define` de strings.

- [ ] **Step 1:** `git init` em `smart-clock` (sem commit). `.gitignore` com `firmware/.pio/`, `firmware/include/secrets.h`, `__pycache__/`, `cards/last_card.jpg`.
- [ ] **Step 2:** `brew install platformio`. Expected: `pio --version` mostra 6.2.x.
- [ ] **Step 3:** `platformio.ini` com dois ambientes: `relogio` (platform espressif8266, board esp12e, framework arduino, flash_mode dio, ldscript 4m2m, filesystem littlefs, `upload_protocol` sem uso, `build_flags = -DAPP_VERSION=\"0.1.0\"`, lib_deps só `bodmer/TFT_eSPI` por enquanto, mais a configuração do TFT_eSPI por `build_flags`: `USER_SETUP_LOADED`, `ST7789_DRIVER`, `TFT_WIDTH=240`, `TFT_HEIGHT=240`, `TFT_CS=-1`, `TFT_DC=0`, `TFT_RST=2`, `TFT_MOSI=13`, `TFT_SCLK=14`, `TFT_SPI_MODE=SPI_MODE3`, `LOAD_GLCD`, `LOAD_FONT2`, `LOAD_FONT4`, `LOAD_FONT7`, `SPI_FREQUENCY=40000000`) e `native` (platform native, test_framework unity, `lib_compat_mode = off`).
- [ ] **Step 4:** teste de fumaça `test_smoke` (`TEST_ASSERT_EQUAL(2, 1 + 1)`). Run: `cd firmware && pio test -e native`. Expected: 1 teste, PASSED.
- [ ] **Step 5:** `tools/make_secrets.py`: lê `/config` do relógio uma vez (ssid, password, weatherkey), gera `OTA_PASS` e `AP_PASS` com `secrets.token_urlsafe(12)`, grava `firmware/include/secrets.h` (modo 600) e acrescenta a um arquivo local de credenciais do dono uma seção "Relógio (firmware próprio)" com OTA e ponto de acesso. Não imprime nenhum valor; recusa sobrescrever `secrets.h` existente. Run: `python3 -I -B tools/make_secrets.py`. Expected: "secrets.h criado" e nenhum segredo na saída.
- [ ] **Step 6:** `cd firmware && pio run -e relogio`. Expected: SUCCESS e `firmware.bin` ≤ 491520 bytes.

### Task 2: Etapa 0 — ensaio do caminho de gravação

**Files:** nenhum (só operação).

- [ ] **Step 1:** avisar o dono que o relógio vai reiniciar uma vez.
- [ ] **Step 2:** copiar `docs/firmware-original/SDPro_V1.0.6_20260525_174828.bin` para o scratchpad e enviar: `curl -s -m 120 -F "update=@<copia>;filename=SDPro_V1.0.6.bin" -w "%{http_code}" http://<ip-do-relógio>/update_ota`. Expected: `200`.
- [ ] **Step 3:** esperar até 90 s pelo ping. Expected: responde. `/config` ainda diz a mesma cidade e `/theme/list` é igual ao de antes (Photo ligado). Se não voltar em 5 min, parar e avisar o dono (religar na tomada).

### Task 3: Política de rede (pura)

**Files:**
- Create: `firmware/lib/core/net_policy.h`, `firmware/lib/core/net_policy.cpp`, `firmware/test/test_net_policy/test_main.cpp`

**Interfaces:**
- Produces:
  - `enum class NetAction { None, StartAp, StopAp, Restart };`
  - `struct NetState { bool connected; bool ever_connected; bool ap_active; uint32_t boot_ms; uint32_t disconnected_since_ms; };`
  - `NetAction net_decide(const NetState& s, uint32_t now_ms, uint32_t ap_after_ms = 180000, uint32_t restart_after_ms = 600000);`

- [ ] **Step 1:** testes:
  - `nunca_conectou_abre_ap_aos_3_min`: com `now - boot = 179999` → None; com 180000 → StartAp.
  - `ap_ja_ativo_nao_reabre`.
  - `conectou_com_ap_ativo_fecha_ap` → StopAp.
  - `queda_curta_nao_reinicia`: ever_connected, desconectado há 599999 → None.
  - `queda_longa_reinicia`: 600000 → Restart.
  - `nunca_conectou_nao_reinicia`: 1 h sem conectar → None (o AP fica para o celular).
  - `millis_da_volta`: `disconnected_since_ms = 0xFFFFFF00`, `now_ms = 0x00000100` → None; `now_ms = 600000 + 0xFFFFFF00` (com overflow) → Restart.
- [ ] **Step 2:** `pio test -e native -f test_net_policy`. Expected: FAIL (não compila, `net_decide` não existe).
- [ ] **Step 3:** implementar `net_decide` com subtração sem sinal.
- [ ] **Step 4:** `pio test -e native`. Expected: todos PASSED.

### Task 4: Base segura (firmware 0.1.0)

**Files:**
- Modify: `firmware/src/main.cpp`
- Create: `firmware/src/display.cpp/.h` (iniciar tela, luz de fundo, tela de teste), `firmware/src/net.cpp/.h` (WiFi, AP, credenciais), `firmware/src/web.cpp/.h` (rotas)

**Interfaces:**
- Consumes: `net_decide` (Task 3), `secrets.h` (Task 1).
- Produces:
  - `GET /status` JSON: `{"version","uptime_s","reset_reason","heap_free","fs_free","rssi","reconnects","ap_active"}`.
  - `GET /backlight?level=0..100&invert=0|1`: muda na hora, sem gravar; responde o estado aplicado.
  - `POST /update` via `ESP8266HTTPUpdateServer` com `OTA_USER`/`OTA_PASS`.
  - `GET /restart`.
  - Com AP ativo: `GET /` formulário de rede; `POST /wifi` grava `/wifi.json` (`{"ssid","pass"}`) e reinicia.
  - Credenciais: `/wifi.json` se existir, senão `secrets.h`.

- [ ] **Step 1:** `setup()`:
  - `LittleFS.begin()`, e formatar se falhar (o layout é diferente do de fábrica);
  - WiFi STA com `setAutoReconnect(true)`, hostname `relogio`;
  - servidor HTTP;
  - tela de teste: vermelho, verde e azul por 1 s cada, depois fundo preto com "relogio 0.1.0" e o IP.

  `loop()`: `server.handleClient()`, aplicar `net_decide` a cada 1 s (StartAp → `WiFi.mode(WIFI_AP_STA)` + `softAP(AP_SSID, AP_PASS)`; StopAp; Restart → `ESP.restart()`), contar reconexões.
- [ ] **Step 2:** luz de fundo: `analogWriteRange(1023)`, nível 52 % com `invert=1` por padrão (como a comunidade).
- [ ] **Step 3:** `cd firmware && pio run -e relogio`. Expected: SUCCESS, imagem ≤ 491520 bytes. `pio test -e native` continua PASSED.
- [ ] **Step 4:** copiar o binário para o scratchpad como `SDP_base_0.1.0.bin` e gerar `SDP_base_0.1.1.bin` (mesmo código com `APP_VERSION` 0.1.1) para o teste de regravação.

### Task 5: Gravar a base no relógio

**Files:** nenhum (operação). Precisa do dono olhando a tela.

- [ ] **Step 1:** `systemctl --user stop smart-clock-status.service`. Avisar o dono e esperar o ok dele para gravar.
- [ ] **Step 2:** `curl -s -m 120 -F "update=@SDP_base_0.1.0.bin" -w "%{http_code}" http://<ip-do-relógio>/update_ota`. Expected: `200`.
- [ ] **Step 3:** esperar até 90 s. `curl http://<ip-do-relógio>/status`. Expected: `"version":"0.1.0"`. Se não aparecer em 5 min, procurar o MAC `<MAC>` na LAN (nmap); se sumiu, pedir ao dono para religar na tomada e esperar 3 min para o ponto de acesso "Relogio-Setup" aparecer no celular dele.
- [ ] **Step 4:** perguntar ao dono o que a tela mostra. Se preta: testar `GET /backlight?level=80&invert=0` e `invert=1`. Se continuar preta ou com cores/riscos errados, ajustar a configuração da tela (ordem RGB/BGR, inversão de cor, rotação) e regravar por `POST /update` com usuário e senha. Expected: as três cores e o texto com o IP aparecem certos.
- [ ] **Step 5:** gravar `SDP_base_0.1.1.bin` pela nossa OTA: `curl -u relogio:<OTA_PASS> -F "firmware=@SDP_base_0.1.1.bin" http://<ip-do-relógio>/update`. Expected: `/status` mostra `0.1.1`. **Critério da etapa 1 cumprido:** a volta pela rede funciona.
- [ ] **Step 6:** `/status` sem senha nem chave (grep por `OTA_PASS`, `WIFI_PASS` e `WEATHER_KEY` na resposta). Expected: nada encontrado.

### Task 6: Política das telas (pura)

**Files:**
- Create: `firmware/lib/core/screen_policy.h/.cpp`, `firmware/lib/core/validate.h/.cpp`, `firmware/test/test_screen_policy/test_main.cpp`, `firmware/test/test_validate/test_main.cpp`
- Modify: `firmware/platformio.ini` (lib_deps `bitbank2/AnimatedGIF`, `bblanchon/ArduinoJson@^7` nos dois ambientes onde forem usados)

**Interfaces:**
- Produces:
  - `struct Card { bool present; uint32_t until_ms; }`, com `card_set(Card&, uint32_t now, uint32_t ttl_s)`, `card_keep(Card&, uint32_t now, uint32_t ttl_s)` (sem efeito se `!present`), `card_clear(Card&)` e `bool card_active(const Card&, uint32_t now)`.
  - `struct RotationItem { bool is_gif; char name[32]; uint16_t seconds; }`.
  - `int rotation_parse(const char* json, RotationItem* out, int max)`: devolve o número de itens, ou -1 se inválido. Item sem `seconds` ou com `seconds` 0 é inválido; `type` desconhecido é inválido.
  - `int rotation_next(const RotationItem* items, int n, int current, bool (*exists)(const char*))`: próximo índice, pulando GIF que não existe; devolve -1 se nada for mostrável (quem chama mostra o clima).
  - `bool is_night(int hour, int start, int end)`: o intervalo pode virar a meia-noite (18→7).
  - `bool valid_name(const char*)`: `[A-Za-z0-9._-]{1,31}`, sem `..`.
  - `bool gif_header_ok(const uint8_t* head, size_t len)`: assinatura `GIF87a`/`GIF89a` e largura e altura (bytes 6–9, little-endian) entre 1 e 240.
  - `bool upload_allowed(size_t fs_free, size_t incoming, size_t reserve = 65536)`.
  - `void fold_ascii(const char* in, char* out, size_t out_len)`: tira acentos de UTF-8 do português (á→a, ç→c, …) para as fontes da tela.

- [ ] **Step 1:** testes:
  - **Cartão:**
    - expira em `ttl*1000`;
    - `keep` estende;
    - `keep` sem cartão não cria;
    - `clear`;
    - perto da volta do `millis`.
  - **Rotação:**
    - JSON válido com gif e weather;
    - `seconds` 0 → -1;
    - tipo desconhecido → -1;
    - JSON quebrado → -1;
    - pula GIF inexistente;
    - todos inexistentes → -1;
    - dá a volta no fim da lista.
  - **Noturno:**
    - `is_night(18|23|0|6, 18, 7)` = true;
    - `is_night(7|12|17, 18, 7)` = false;
    - `start == end` = nunca.
  - **Nomes:**
    - `pokemon.gif` ok;
    - `../x`, `a/b`, vazio e 32 caracteres recusados.
  - **Cabeçalho:**
    - GIF89a 240x240 ok;
    - 241 de largura recusado;
    - `\xFF\xD8` (JPEG) recusado;
    - menos de 10 bytes recusado.
  - **Espaço:** `upload_allowed(100000, 30000)` = false; `upload_allowed(200000, 30000)` = true.
  - **Acentos:** `fold_ascii("nuvens dispersas, céu")` = `"nuvens dispersas, ceu"`.
- [ ] **Step 2:** `pio test -e native`. Expected: FAIL (não compila).
- [ ] **Step 3:** implementar. `rotation_parse` com ArduinoJson.
- [ ] **Step 4:** `pio test -e native`. Expected: todos PASSED.

### Task 7: Firmware de uso (0.2.0)

**Files:**
- Create: `firmware/src/gif_player.cpp/.h` (AnimatedGIF lendo do LittleFS, desenho linha a linha na tela; struct do GIF alocada uma vez), `firmware/src/weather.cpp/.h` (OpenWeatherMap e tela de hora + clima), `firmware/src/settings.cpp/.h` (`/settings.json`)
- Modify: `firmware/src/web.cpp`, `firmware/src/main.cpp`, `firmware/src/display.cpp`

**Interfaces:**
- Consumes: tudo da Task 6 e as rotas da Task 4 (que continuam).
- Produces: as rotas do desenho:
  - Cartão:
    - `POST /card?ttl=S` (multipart `file`; grava `/card.tmp`; confere `gif_header_ok` e `upload_allowed`; renomeia para `/card.gif`);
    - `GET /card/keep?ttl=S`;
    - `GET /card/clear`.
  - Biblioteca:
    - `POST /gif/upload` (multipart `file`, `valid_name`; `.tmp` e depois renomeia);
    - `GET /gif/list` (`{"files":[{"name","size"}],"fs_free"}`);
    - `GET /gif/delete?name=`.
  - Rotação: `POST /rotation` (corpo JSON; grava `/rotation.json` só se `rotation_parse` ≥ 0) e `GET /rotation`.
  - Ajustes: `GET /set?brightness=&night_brightness=&night_start=&night_end=&city=` (cada um validado; inválido → 400).
  - `/status` ganha `"screen"` (`card`|`gif:<nome>`|`weather`) e `"card_ttl_s"`.
  - Códigos: 400 (entrada inválida), 404 (arquivo não existe), 413 (GIF maior que 240x240), 507 (sem espaço).
  - GIFs ficam em `/gifs/`.

- [ ] **Step 1:** implementar o laço de telas:
  - cartão ativo → toca `/card.gif` em loop;
  - senão, a rotação avança quando o item atual cumpre os `seconds`;
  - GIF que falha ao abrir é pulado;
  - lista vazia ou -1 → clima.
- [ ] **Step 2:** tela de hora + clima:
  - hora HH:MM em fonte 7;
  - data, temperatura e descrição (`fold_ascii`) em fonte 4/2;
  - cidade;
  - clima a cada 10 min por `http://api.openweathermap.org/data/2.5/weather?q=<cidade>&appid=<chave>&units=metric&lang=pt_br`, com filtro do ArduinoJson;
  - sem clima, só a hora; sem NTP, `--:--`.
- [ ] **Step 3:** brilho: aplicar `is_night` a cada minuto. Padrão: 52, noturno 39, das 18 às 7 (valores lidos do relógio em 14/12).
- [ ] **Step 4:** `pio run -e relogio`. Expected: SUCCESS, ≤ 491520 bytes. `pio test -e native` PASSED.
- [ ] **Step 5:** gravar pela nossa OTA (avisar o dono antes). Expected: `/status` em `0.2.0`, `"screen":"weather"`, e o dono vê hora e clima.
- [ ] **Step 6:** verificar pela API:
  - enviar `cards/preview_working.gif` para `/card?ttl=30`: `"screen":"card"` e ele vê o cartão;
  - depois de 30 s, volta ao clima;
  - um JPEG em `/gif/upload` → 400;
  - nome `../x` → 400;
  - GIF de teste de 1 quadro em `/gif/upload`, rotação `[{"type":"gif","name":"teste.gif","seconds":10},{"type":"weather","seconds":10}]` → alterna;
  - `/status` com o `heap_free` medido (anotar no README).

### Task 8: Lado do PC

**Files:**
- Modify: `clock_api.py` (reescrito), `claude_status_daemon.py`, `README.md`
- Create: `tests/test_clock_api.py`, `tests/test_pusher.py`

**Interfaces:**
- Consumes: rotas da Task 7.
- Produces, em `clock_api.py`:
  - `status()`;
  - `card_put(data: bytes, ttl: int)`, `card_keep(ttl)`, `card_clear()`;
  - `gif_upload(name, data)`, `gif_list()`, `gif_delete(name)`;
  - `rotation_get()`, `rotation_set(items: list)`;
  - `settings(**kw)`;
  - `ota(path, user, password)`.

  CLI: `status`, `gif add <arquivo> [nome]`, `gif list`, `gif del <nome>`, `rotation get|set <json>`, `set chave=valor…`, `card clear`, `ota <arquivo.bin>` (lê usuário e senha de `firmware/include/secrets.h`). Erro HTTP vira exceção com o código e a mensagem do relógio.

- [ ] **Step 1:** testes com servidor HTTP falso (`http.server` numa thread, porta 0):
  - `card_put` manda multipart com campo `file` para `/card?ttl=180`;
  - `card_keep` chama `/card/keep?ttl=180`;
  - erro 507 vira exceção com o código;
  - `rotation_set` manda JSON no corpo.

  Para o `Pusher` novo, com um `clock_api` falso:
  - `push` chama `card_put` uma vez, sem toggle;
  - `keep_alive` só renova depois de 60 s;
  - `clear` chama `card_clear`.

  Run: `python3 -I -B -m unittest discover -s tests`. Expected: os novos falham.
- [ ] **Step 2:** reescrever `clock_api.py` e mudar o daemon:
  - `Pusher.push` → `card_put(data, 180)`; renovação a cada 60 s;
  - modo relógio depois de 30 min → `card_clear()`, e na volta reenvia;
  - teste de vida → `status()`;
  - remover `FILE_NAMES`, `PHOTO_THEME`, `CLOCK_THEME`, `PHOTO_INTERVAL`, `prepare_clock` e `show_clock_theme`.
- [ ] **Step 3:** `python3 -I -B -m unittest discover -s tests`. Expected: todos OK, inclusive os antigos.
- [ ] **Step 4:** README: API nova, comandos, como gravar (`clock_api.py ota`), socorro pelo celular, volta para a V1.0.6, medidas de memória. Tirar "Caminho futuro".
- [ ] **Step 5:** `systemctl --user start smart-clock-status.service`. Expected:
  - o log mostra "tela: …" sem falhas;
  - o dono vê o cartão do Claude;
  - depois de `card clear` pela CLI, vê o clima.
- [ ] **Step 6:** atualizar a memória `relogio-smart-weather-clock.md` (firmware próprio no ar, versão, rotas, onde ficam os segredos) e a linha dela no `MEMORY.md`.
