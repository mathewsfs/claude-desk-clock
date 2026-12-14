# Tela principal e modelos de relógio: plano

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** escolher se o cartão do Claude aparece (sempre, só urgente, nunca) e ter 5 modelos para a tela de hora.

**Spec:** `docs/2026-12-14-tela-principal-e-modelos-design.md`.

## Global Constraints

- Imagem ≤ 491520 bytes; a memória com GIF tocando não pode cair muito abaixo de ~17 KB.
- Gravar pela rede, só com o dono avisado.
- Nada de fonte ou arquivo extra.
- Sem commit.

## Review Focus

1. **Modo 1 com cartão não urgente:** a tela fica na rotação, e o cartão urgente que chega depois aparece.
2. **Troca de `card_mode` com o cartão na tela:** a tela sai do cartão no próximo laço, sem tela preta presa.
3. **Analógico:** o redesenho de 1 s não deixa rastro de ponteiro e não segura o laço (a API continua respondendo).
4. **Por extenso:** horas e minutos de 0 a 59 sem palavra errada; 1 h e 13 h no singular ("é uma"); meio-dia e meia-noite.
5. **Modelo inválido em `/set` ou em `settings.json` antigo:** cai no Clássico, sem travar.

---

### Task 1: Núcleo testável (native)

**Arquivos:**
- `lib/core/screen_policy.h/.cpp`:
  - `Card` ganha `bool urgent`;
  - `card_set(card, now, ttl, urgent)`;
  - `bool card_visible(const Card&, uint32_t now, int card_mode)`.
- `lib/core/clock_words.h/.cpp`: `void time_words(int hour, int minute, char* hour_part, size_t, char* minute_part, size_t, char* period, size_t)`.
- `lib/core/seven_seg.h/.cpp`: `uint8_t seg_mask(int digit)` (bits a–g; fora de 0–9 dá 0).

- [ ] **Testes, que devem falhar antes:**
  - `test_screen_policy`: `card_visible` nos modos 0, 1 e 2, com cartão urgente e não urgente, e com cartão vencido.
  - `test_clock_words`:
    - 10:15 → "são dez" / "e quinze" / "da manhã";
    - 13:00 → "é uma" / "em ponto" / "da tarde";
    - 0:30 → "meia-noite" / "e meia" / "";
    - 12:00 → "meio-dia" / "em ponto" / "";
    - 3:43 → "são três" / "e quarenta e três" / "da madrugada";
    - 21:01 → "são nove" / "e um" / "da noite";
    - 19:59 → "e cinquenta e nove";
    - todos os 1440 minutos sem texto vazio e cabendo no buffer.
  - `test_seven_seg`: 0, 1, 8 e 7; o 10 dá 0.
- [ ] **Implementar.** `pio test -e native` tudo verde.

### Task 2: Firmware

- **`settings`:** campos `card_mode` (0–2) e `face` (0–4). Valor fora da faixa ao carregar mantém o padrão (0).
- **`web`:**
  - `POST /card` aceita `urgent=0|1` (outro valor → 400);
  - `/set` aceita `card_mode` e `face`, e a troca de `face` chama `screen_face_changed()`;
  - `/settings` e `/status` mostram os campos novos, mais `temp` e `weather_desc`.
- **`screen`:** usa `card_visible`; `screen_card_updated(ttl, urgent)`; `screen_face_changed()`.
- **`weather.cpp`:** fica com a busca do clima e `weather_draw` despacha para `faces.cpp`.
- **`faces.cpp`:** os 5 modelos, com redesenho por minuto (o Analógico também por segundo e o Retrô pelos dois-pontos).

- [ ] Compilar, com imagem ≤ 491520. Gravar a 0.4.0 avisando o dono. Conferir:
  - `/set?face=9` dá 400;
  - `card_mode` 2 com o cartão na tela vai para a rotação;
  - `POST /card?urgent=2` dá 400;
  - percorrer os 5 modelos e conferir a memória livre em `/status`.

### Task 3: PC (`clock_api.py` e serviço)

- [ ] **Testes, que devem falhar antes:**
  - `test_card_put_sends_urgent_flag` (com `urgent=True` vai `urgent=1`; sem ele, nada);
  - `test_push_marks_urgent_when_waiting` (Pusher passa `urgent` adiante).
- [ ] **Implementar:**
  - `card_put(data, ttl, urgent=False)`;
  - `Pusher.push(data, now, urgent=False)`;
  - no `run()`, `urgent=summary.waiting > 0`;
  - reiniciar o serviço e conferir no log.

### Task 4: Página

- [ ] **Estado:** seletor "Tela principal" com 3 opções (`/set?card_mode=`), e a miniatura desenha o modelo escolhido.
- [ ] **Ajustes:** "Modelo do relógio" com as 5 miniaturas (`/set?face=`).
- [ ] Na rotação, o item do relógio passa a se chamar "Relógio".
- [ ] Enviar com `clock_api.py www`. Prévias PC e celular numa rodada só; corrigir; no máximo mais uma rodada.
- [ ] README e memória.
