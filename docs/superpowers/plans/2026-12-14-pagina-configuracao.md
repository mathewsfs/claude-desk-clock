# Página de configuração no relógio — plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** página de configuração servida pelo relógio e GIF redimensionado automaticamente no `clock_api.py`.

**Spec:** `docs/2026-12-14-pagina-configuracao-design.md` (e o desenho do firmware, `docs/2026-12-14-firmware-proprio-design.md`).

## Global Constraints

- Imagem do firmware ≤ 491520 bytes. Gravar só pela rede, avisando o dono.
- Nenhuma resposta expõe segredo (WiFi, OTA, AP, chave do clima).
- `POST /www/upload` com a mesma autenticação da OTA. Página ≤ 64 KB, respeitando a reserva de 64 KB da flash.
- Página sem dependência externa (funciona sem internet). Nada de commit sem pedido.

## Review Focus

1. **Página ausente ou corrompida:** `/` cai na página mínima embutida. O socorro nunca depende do arquivo.
2. **Rotação salva pela página:** o JSON montado no navegador é exatamente o que o `rotation_parse` aceita.
   Testar o envio real com 0, 1 e vários itens.
3. **GIF maior que 240x240 enviado pela página:** recusado no navegador, com mensagem. Se passar, o relógio responde 413
   e a página mostra o erro.
4. **`gif add` com GIF grande e animado:** sai com no máximo 240x240, o mesmo número de quadros e as mesmas durações
   (teste Python).
5. **`/gif/file` com nome inválido ou inexistente:** 400 ou 404, nunca serve outro arquivo (`valid_name`).

---

### Task 1: Rotas novas no firmware (0.3.0)

**Files:** modificar `firmware/src/web.cpp` e `firmware/platformio.ini`.

**Rotas:**
- `GET /settings`: `{"brightness","night_brightness","night_start","night_end","city","gamma"}`.
- `GET /gif/file?name=`:
  - `valid_name`, senão 400;
  - arquivo inexistente: 404;
  - `streamFile` como `image/gif`.
- `POST /www/upload`:
  - multipart `file`, com `server.authenticate(OTA_USER, OTA_PASS)`, senão 401;
  - grava em `/www.tmp` e renomeia para `/www/index.html` no fim;
  - limite de 65536 bytes (413) e `upload_allowed` com reserva de 64 KB (507).
- `GET /`:
  - se o ponto de acesso não estiver ativo e `/www/index.html` existir, `streamFile` como `text/html; charset=utf-8`;
  - senão, a página mínima embutida de hoje.

- [ ] **Step 1:** implementar. `pio test -e native`: 29/29. `pio run -e relogio`: SUCCESS e ≤ 491520.
- [ ] **Step 2:** gravar a 0.3.0 com `clock_api.py ota`. Conferir:
  - `/status` mostra `0.3.0`;
  - `/settings` sem segredo;
  - `/gif/file?name=../x` dá 400 e `/gif/file?name=nada.gif` dá 404;
  - `POST /www/upload` sem senha dá 401;
  - `/` continua na página mínima (ainda sem arquivo).

### Task 2: `clock_api.py`: envio da página e GIF redimensionado

**Files:** modificar `clock_api.py` e `tests/test_clock_api.py`; criar `tests/test_fit_gif.py`.

**Funções:**
- `www_upload(path, user=None, password=None)`: multipart `file` em `/www/upload`, com Basic auth vindo do `secrets.h`.
- `fit_gif(data: bytes, size=240) -> bytes`:
  - devolve igual se já couber;
  - senão, redimensiona todos os quadros mantendo a proporção (lado maior = 240), com as mesmas durações e `loop=0`;
  - erro claro se não for GIF.
- O CLI `gif add` passa por `fit_gif` e o novo `www ARQUIVO` envia a página.

- [ ] **Step 1:** testes:
  - `test_www_upload_uses_auth_and_file_field`;
  - `test_fit_gif_keeps_small_gif_untouched` (bytes iguais);
  - `test_fit_gif_shrinks_big_animated_gif`: 480x320 com 3 quadros de 100, 200 e 300 ms vira 240x160, com 3 quadros e as
    mesmas durações;
  - `test_fit_gif_rejects_non_gif` (PNG → `ValueError`).

  Run: `python3 -I -B -m unittest discover -s tests`. Expected: os novos falham.
- [ ] **Step 2:** implementar. Rodar de novo. Expected: todos OK.

### Task 3: A página

**Files:** criar `firmware/www/index.html`.

- [ ] **Step 1:** página única, escura, com seções Estado, Rotação, GIFs e Ajustes.
  - Só usa as rotas da API: `/status`, `/settings`, `/gif/list`, `/gif/file`, `/gif/upload`, `/gif/delete`, `/rotation`,
    `/set`.
  - A validação de GIF no navegador usa `Image()`: dimensão ≤ 240 e tipo `image/gif`.
  - Erros do relógio aparecem com o texto que ele mandou.
  - Brilho só é enviado ao soltar o controle (`change`), não a cada movimento.
- [ ] **Step 2:** `clock_api.py www firmware/www/index.html`. Expected: 200, e `/` passa a servir a página.
- [ ] **Step 3:** prévia sem janela: Chrome headless (flatpak) com `--screenshot` em 390x844 (celular) e 1280x900, contra o
  relógio de verdade. Conferir no PNG.
- [ ] **Step 4:** pelo `clock_api.py`, salvar uma rotação com 0, 1 e vários itens montada igual à página. Expected: 200 e o
  `/status` alterna.
- [ ] **Step 5:** README (página, `www`, `gif add` redimensiona), memória do relógio, e pedir ao dono para abrir no celular.
