# Modos da tela, GIF fixo e redutor na página — plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** trocar `card_mode` por 5 modos de tela, permitir GIF fixo ou alternando, e reduzir na página GIFs maiores que 240x240.

**Architecture:**
- **Firmware:** a escolha do que mostrar vira função pura em `lib/core/screen_policy`, testada no `native`.
- **Daemon:** decide se envia ou tira o cartão por uma função pura, com base no `mode` lido do `/status`.
- **Página:** codifica o GIF reduzido em JS puro, num bloco delimitado que um teste Python roda no node.

**Tech Stack:** PlatformIO (ESP8266, Unity no native), Python 3 + Pillow (unittest), JS sem dependências (node 26 só nos testes).

**Spec:** `docs/2026-12-14-modos-da-tela-design.md`

## Global Constraints

- `mode` 0 Só relógio, 1 Só GIF, 2 Só Claude, 3 GIF + Claude quando chamar, 4 Relógio + Claude quando chamar. Padrão 2.
- `gif_fixed`: vazio = alternar; senão, nome válido (`valid_name`), até 31 caracteres.
- Página: HTML único, sem nada da internet, até 64 KB (`WWW_MAX 65536`).
- Imagem do firmware ≤ 491520 B. Medir a RAM depois de compilar (referência 0.4.1: estática 34880 B; ~17 KB livres com GIF).
- Nada pessoal nos arquivos (o repositório é público): sem nome, IP, MAC ou cidade do dono.
- Gravar no relógio só avisando o dono antes. Commit e push só com pedido dele. Trabalho na branch `feat/modos-da-tela`.

## Review Focus

1. O GIF fixo é apagado da biblioteca: o relógio volta a alternar a lista, ou mostra o relógio, sem tela preta.
2. Modo de GIF com lista vazia, ou só com itens antigos de relógio: aparece o relógio.
3. GIF com transparência e quadros parciais (descarte 2 ou 3) reduzido na página: os quadros saem compostos e com fundo preto.
4. GIF enorme demais mesmo reduzido: o envio falha com a mensagem de espaço (507), e a aba não trava.
5. Modo trocado com o cartão na tela, ou modo 2 com o PC desligado: a tela sai do cartão sozinha, e o modo 2 mostra o relógio quando o cartão vence.

---

### Task 1: Política pura dos modos (firmware)

**Files:**
- Modify: `firmware/lib/core/screen_policy.h`, `firmware/lib/core/screen_policy.cpp`
- Test: `firmware/test/test_screen_policy/test_main.cpp`

**Interfaces:**
- Produces:
  - `bool card_visible(const Card&, uint32_t now_ms, int mode)`, que substitui o parâmetro `card_mode`.
  - `bool mode_shows_gifs(int mode)`.
  - `const int PICK_CLOCK = -1, PICK_FIXED = -2;`
  - `int screen_pick(int mode, const char* fixed, const RotationItem* items, int n, int current, bool (*exists)(const char*))`. Devolve `PICK_CLOCK`, `PICK_FIXED` ou o índice do próximo GIF da lista. Pula itens de relógio e GIFs que não existem.

- [ ] **Step 1:** testes novos (troca `cartao_visivel_por_modo` pelos 5 modos):
  - `cartao_visivel_nos_cinco_modos`:
    - cartão comum: visível só no modo 2;
    - cartão urgente: visível nos modos 2, 3 e 4;
    - modos 0 e 1: nunca.
  - `modos_de_relogio_escolhem_relogio`: `screen_pick` nos modos 0, 2 e 4 devolve `PICK_CLOCK`, com GIFs na lista e com o fixo definido.
  - `fixo_existente_vence_a_lista`: modo 1 e modo 3 com `fixed="b.gif"` existente devolvem `PICK_FIXED`.
  - `fixo_apagado_volta_a_alternar`: `fixed="sumiu.gif"` (não existe), lista `[a.gif]` → índice 0.
  - `lista_pula_relogio_e_gif_apagado`: lista `[weather, sumiu.gif, a.gif]`, `current=-1` → 2; com `current=2` → 2 de novo (volta ao único mostrável).
  - `sem_gif_mostravel_mostra_relogio`: lista `[weather]` ou vazia no modo 1 → `PICK_CLOCK`.
- [ ] **Step 2:** `pio test -e native -f test_screen_policy`. Expected: falha de compilação (`screen_pick` não existe).
- [ ] **Step 3:** implementar. `rotation_next` continua existindo; `screen_pick` usa `exists` e ignora `!is_gif`.
- [ ] **Step 4:** `pio test -e native`. Expected: tudo passa.

### Task 2: Ajustes, laço da tela e API (firmware 0.5.0)

**Files:**
- Modify:
  - `firmware/src/settings.h`, `firmware/src/settings.cpp`: `int mode` no lugar de `card_mode`; `char gif_fixed[32]`; padrão `{..., mode 2, gif_fixed ""}`; limitar `face` com `FACE_COUNT - 1`.
  - `firmware/src/screen.cpp`, `firmware/src/screen.h`: `screen_main_changed()` no lugar de `screen_face_changed()` para modo e fixo. Sai do modo seguro e escolhe a tela de novo. Troca de `face` continua redesenhando.
  - `firmware/src/web.cpp`:
    - `/set` aceita `mode` (0–4, senão 400 `"mode: 0 a 4"`) e `gif_fixed` (vazio ou nome válido de GIF existente; nome inválido 400, inexistente 404);
    - `/status` e `/settings` trocam `card_mode` por `mode` e acrescentam `gif_fixed`;
    - a mensagem de chaves válidas cita `mode` e `gif_fixed`.
  - `firmware/platformio.ini`: versão 0.5.0.

**Interfaces:**
- Consumes: Task 1.
- Produces: `/status` com `"mode"` (int) e `"gif_fixed"` (string); `/set?mode=&gif_fixed=`.

- [ ] **Step 1:** no `screen.cpp`:
  - `advance()` usa `screen_pick(settings().mode, safe_mode ? "" : settings().gif_fixed, ...)`;
  - `PICK_FIXED` abre `/gifs/<fixo>` e não troca por tempo;
  - `screen_name` informa o GIF que está tocando.
- [ ] **Step 2:** `pio test -e native` e `pio run -e relogio`. Expected:
  - os testes passam;
  - a imagem fica ≤ 491520 B;
  - a RAM estática fica anotada no registro.
- [ ] **Step 3:** avisar o dono e gravar pela OTA. Conferir no aparelho:
  - `mode=5` dá 400;
  - `gif_fixed=nao.gif` dá 404;
  - `mode=1` com `gif_fixed=""` passa a lista;
  - `mode=0` mostra o relógio;
  - `mode=3` com cartão comum mostra os GIFs, e com cartão urgente mostra o cartão;
  - a OTA funciona com GIF tocando.

### Task 3: Daemon segue o modo

**Files:**
- Modify: `claude_status_daemon.py`, `clock_api.py` (texto de ajuda: `mode`, `gif_fixed`)
- Test: `tests/test_modes.py` (novo)

**Interfaces:**
- Produces: `card_wanted(mode, waiting, idle_s) -> bool`. É verdadeiro quando:
  - modo 2 (sempre);
  - modos 3 e 4 com `waiting > 0`;
  - modo desconhecido (`None`), seguindo a regra antiga: `idle_s < CLOCK_AFTER_IDLE`.
  
  Nos modos 0 e 1 é sempre falso.

- [ ] **Step 1:** testes `test_card_wanted_*`, um por linha acima, mais `modo 2 parado há 2 h` → `True` e `modo 4 sem ninguém esperando` → `False`.
- [ ] **Step 2:** rodar. Expected: `ImportError`/`AttributeError`.
- [ ] **Step 3:** implementar `card_wanted`. No laço:
  - ler `clock_api.status()["mode"]` a cada `MODE_EVERY = 30` s, o que também conta como contato;
  - `want_clock = not card_wanted(...)`;
  - quando o motivo de tirar o cartão não for inatividade, registrar no log uma linha com o modo.
- [ ] **Step 4:** `python3 -I -B -m unittest discover -s tests`. Expected: OK.

### Task 4: Página

**Files:**
- Modify: `firmware/www/index.html`
- Test: `tests/test_page_gif.py` (novo; pula se não houver `node`)

**Interfaces:**
- Consumes: `/status` `mode` e `gif_fixed`; `/set?mode=` e `/set?gif_fixed=`.
- Produces: dentro de `// ---- gif-reduce:start` … `// ---- gif-reduce:end`, a função `encodeGif(frames, w, h) -> Uint8Array`, onde `frames = [{rgba: Uint8ClampedArray, delay: ms}]`. O bloco não usa DOM.

- [ ] **Step 1:** teste `test_encode_gif_round_trip`. Ele extrai o bloco, roda no node 6 quadros 240x240 (fundo de 2 cores e um quadrado que anda, com 120 ms cada) e decodifica com Pillow. Asserções:
  - tamanho `(240, 240)`;
  - 6 quadros;
  - durações `[120]*6`;
  - cada pixel a menos de 24 de distância do original;
  - arquivo menor que 6 quadros crus (6×240×240).
  
  Teste `test_encode_gif_merges_identical_frames`: 3 quadros iguais de 100 ms viram 1 quadro de 300 ms.
- [ ] **Step 2:** rodar. Expected: falha (bloco não existe).
- [ ] **Step 3:** implementar no bloco:
  - corte mediano em amostra de até 8 quadros, até 255 cores;
  - índice de cor por chave de 15 bits;
  - recorte da área que mudou, com descarte 1;
  - LZW com sub-blocos de 255;
  - laço NETSCAPE.
  
  Fora do bloco, `shrinkGif(file)` decodifica com `ImageDecoder`, desenha cada quadro em canvas 240 (fundo preto, proporção mantida) e chama `encodeGif`. Sem `ImageDecoder`, a mensagem é "este navegador não reduz GIF; reduza no PC com clock_api.py gif add".
- [ ] **Step 4:** demais mudanças na página:
  - **Estado:** seletor com os 5 modos (`aria-pressed`) e uma linha de ajuda.
  - **Rotação:** "Alternar a lista" ou "Um fixo", com um `select` da biblioteca. O item "Relógio" sai de "Adicionar". Itens de relógio de listas antigas somem do rascunho e do salvo.
  - **Envio:** GIF maior que 240 passa por `shrinkGif` com a nota "reduzindo".
  - **Rótulos:** "Na tela" mostra o nome do modo.
- [ ] **Step 5:** `python3 -I -B -m unittest discover -s tests`. Expected: OK.
- [ ] **Step 6:** enviar a página e fazer uma rodada de prévias, PC e celular, com o relógio de mentira (atualizado para `mode`/`gif_fixed`). Testar a redução de verdade com um GIF de 480x480 no Chrome sem tela. A página deve ter no máximo 64 KB.

### Task 5: Documentos e estado final

- [ ] README (inglês e português):
  - modos, GIF fixo e redução na página;
  - API com `mode` e `gif_fixed`;
  - `card_mode` sai do texto;
  - refazer `docs/img/page.png` com o seletor novo.
- [ ] No relógio do dono: `mode=3`, lista com `coding.gif`, alternando.
- [ ] Atualizar a memória do relógio.
- [ ] Revisão final com revisor novo (opus), Review Focus acima.
