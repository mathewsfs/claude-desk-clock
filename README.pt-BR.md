# claude-desk-clock

**Firmware próprio que transforma um "smart weather clock" barato, com ESP8266, numa tela de status do Claude Code na mesa.**

[Read in English](README.md)

Enquanto o Claude Code trabalha, o relógio mostra um cartão ao vivo com cada terminal:
- o que cada sessão está fazendo (editando arquivo, rodando comando, pensando);
- qual delas espera por você, e há quanto tempo;
- o seu consumo semanal.

Entre um chamado e outro ele é relógio de mesa: um de 5 modelos de relógio ou os seus GIFs, tudo ajustado por uma página que o próprio relógio serve.

> Projeto comunitário não oficial, sem vínculo nem endosso da Anthropic.

![Página de configuração servida pelo relógio](docs/img/page.png)

![Os cinco modelos de relógio](docs/img/faces.png)

## O que ele faz

- **Cartão de status do Claude Code.** Cada sessão aparece com bolinha colorida e nome, mais o que está fazendo e há quanto tempo. Quando alguma precisa de você, aparece um cartão grande "PRECISA DE VOCÊ" com o motivo e o comando. A ordem é: esperando, rodando, pronto, livre.
- **Escolha da tela principal.** São cinco modos:
  - "Só relógio" e "Só GIF" nunca mostram o cartão;
  - "Só Claude" mostra o cartão o tempo todo;
  - "GIF + Claude" e "Relógio + Claude" mostram os GIFs ou o relógio, e o cartão só quando alguma sessão espera você.
- **Cinco modelos de relógio:**
  - Clássico: hora, data, temperatura e clima;
  - Gigante: horas e minutos enormes;
  - Analógico: com ponteiro de segundos;
  - Retrô: LED de 7 segmentos âmbar;
  - Por extenso: "são cinco e vinte e sete da tarde".
- **Biblioteca de GIFs.**
  - Envie GIFs arrastando para a página. O que passar de 240×240 é reduzido no navegador antes de ir; o `clock_api.py gif add` faz o mesmo no PC.
  - Alterne uma lista de GIFs, com o tempo de cada um, ou deixe um fixo. As duas coisas ficam gravadas na flash. GIF enviado pela página entra na lista, e apagar tira dela.
- **Página de configuração dentro do relógio.** É um HTML único guardado na flash, sem nada da internet.
  - Segue o tema claro ou escuro do sistema e funciona no celular e no PC.
  - Ajustes: brilho, modo noturno, cidade e gama.
- **Seguro por padrão.**
  - Gravar firmware e trocar a página pedem senha; o resto fica aberto na sua rede local.
  - Envios gravam num arquivo temporário e só substituem o antigo se chegarem inteiros e válidos.
  - Reinício em série por falha (um GIF corrompido, por exemplo) sobe em modo seguro.
  - Sem WiFi por 3 minutos, o relógio abre um ponto de acesso de socorro, onde dá para trocar o WiFi ou enviar firmware.

## Hardware

É o "Smart Weather Clock" vendido online com vários nomes. O projeto foi feito e testado em **um aparelho**: o JUZIPi **"SD Pro"**, com firmware de fábrica **V1.0.6**.

| Item | Valor |
|---|---|
| Chip | ESP8266 (ESP-12F), 4 MB de flash (DIO, 40 MHz). A USB é **só energia** |
| Tela | ST7789 240×240, sem pino CS, SPI modo 3 |
| Pinos | CLK 14, MOSI 13, DC 0, RST 2, luz de fundo PWM no GPIO 5 (invertida) |

Se o seu relógio for outro modelo, ou tiver outra versão de fábrica, os pinos ou a rota de gravação de fábrica podem mudar. Leia os avisos antes de gravar.

## Como funciona

```
hooks do Claude Code ──> hook_state.py ──> ~/.local/state/smart-clock/sessions/*.json
                                                      │
statusline (opcional) ──> usage.json ─────────────────┤
                                                      ▼
                        claude_status_daemon.py (serviço de usuário do systemd, laço de 1 s)
                          desenha um GIF 240×240 com Pillow (render.py)
                                                      │  HTTP POST /card (validade 3 min, renovada a cada 1 min)
                                                      ▼
                        relógio ESP8266 (firmware/): cartão por cima, ou GIFs + modelos de relógio
```

- Se o PC desligar, o cartão vence sozinho e o relógio volta para o relógio ou os GIFs, conforme o modo.
- O daemon lê o modo a cada 30 s. Em "Só Claude" o cartão fica; nos modos "+ Claude" ele só vai enquanto alguma sessão espera você; em "Só relógio" e "Só GIF" ele nunca vai.

## O que precisa

- **O relógio**, na mesma rede do PC.
- **PC com Linux.** O daemon usa `/proc` para saber quando um processo do Claude Code fechou, além de `systemd --user`, `notify-send` e `pw-play` para os sons (opcional). Só foi usado no Fedora.
- **Python 3** com **Pillow**.
- **PlatformIO** (`pio`), para compilar o firmware. Ele baixa sozinho o compilador e as bibliotecas nas versões fixadas.
- **Claude Code.**
- **Chave gratuita do OpenWeatherMap**, para o clima. O firmware de fábrica já tem uma, se você configurou pelo app do fabricante.
- Opcional: a fonte Fira Code instalada, usada no cartão. Sem ela, entra Noto Sans Mono, DejaVu Sans Mono ou Liberation Mono.

## Passo a passo

### 1. Ache o relógio e confira o firmware de fábrica

Descubra o IP do relógio no roteador e rode:

```bash
export CLOCK_HOST=192.168.1.50          # IP do seu relógio; clock_api.py e o daemon leem daqui
curl http://$CLOCK_HOST/config          # firmware de fábrica: devolve a configuração em JSON
```

O firmware de fábrica responde no `/config` o nome e a senha do WiFi e a chave do clima, **em texto puro e sem senha**. A rota de gravação dele também não tem senha. Esse é um dos motivos para trocá-lo, e também é o que torna o próximo passo possível.

### 2. Crie o `firmware/include/secrets.h`

Gere a partir do `/config` de fábrica (nada é impresso na tela):

```bash
python3 tools/make_secrets.py $CLOCK_HOST
```

Ou copie `firmware/include/secrets.example.h` para `firmware/include/secrets.h` e preencha à mão.

O `secrets.h` guarda:
- o seu WiFi;
- o **usuário e a senha da OTA**, usados em toda gravação seguinte e para enviar a página;
- nome e senha do ponto de acesso de socorro;
- a chave e a cidade do clima.

Ele fica fora do git. Guarde uma cópia num lugar seguro.

O fuso está fixo no firmware em **UTC-3** (Brasília, sem horário de verão). Para outro fuso, troque `configTime(-3 * 3600, ...)` em `firmware/src/weather.cpp`.

### 3. Compile e teste

```bash
cd firmware
pio test -e native      # lógica pura: rede, cartão e rotação, noturno, validações, por extenso, 7 segmentos
pio run -e relogio      # gera .pio/build/relogio/firmware.bin
```

A imagem **precisa ter no máximo 491.520 bytes (480 KB)**. A OTA exige que a imagem nova caiba ao lado da atual (a de fábrica tem ~489 KB). As versões das bibliotecas estão fixadas no `platformio.ini`; os números de memória abaixo valem para elas.

### 4. Primeira gravação: pela rota de fábrica

A V1.0.6 de fábrica aceita firmware em `/update_ota`:
- no campo multipart `update`;
- sem senha;
- **o nome do arquivo precisa começar com `SDP`**.

```bash
cp .pio/build/relogio/firmware.bin /tmp/SDP_custom.bin
curl -m 120 -F "update=@/tmp/SDP_custom.bin" -w "%{http_code}\n" http://$CLOCK_HOST/update_ota
# espere até 90 s
curl http://$CLOCK_HOST/status          # {"version":"0.5.1", ...}
```

Daqui em diante, as gravações passam pela **nossa** OTA, que pede a senha do `secrets.h`:

```bash
python3 ../clock_api.py ota .pio/build/relogio/firmware.bin
```

> **Leia antes de gravar.**
> - Não tem botão de desfazer.
> - Não deu para testar a rota de fábrica em outros modelos ou versões.
> - Se uma versão sua travar antes de conectar no WiFi, a única volta é abrir o relógio e gravar pela serial: adaptador USB-serial de 3,3 V, com GPIO0 no GND ao ligar.
> - Teste cada mudança com `pio test` antes. Faça a segunda gravação com a mesma base e a versão +1, para provar que a OTA funciona antes de acrescentar recursos.

### 5. Envie a página de configuração

```bash
python3 clock_api.py www firmware/www/index.html     # mesma senha da OTA, até 64 KB
```

Abra `http://<ip-do-relógio>/`. Sem a página, o relógio serve uma mínima embutida.

### 6. GIFs do mascote (opcional)

Veja [`assets/clawd/CREDITS.md`](assets/clawd/CREDITS.md). Eles não são redistribuídos aqui; sem eles, o cartão só fica sem o mascote.

### 7. Hooks do Claude Code

Acrescente no `~/.claude/settings.json`, com o caminho do seu `hook_state.py`:

```json
{
  "hooks": {
    "SessionStart":       [{"hooks": [{"type": "command", "command": "python3 -I /caminho/claude-desk-clock/hook_state.py SessionStart", "timeout": 5, "async": true}]}],
    "UserPromptSubmit":   [{"hooks": [{"type": "command", "command": "python3 -I /caminho/claude-desk-clock/hook_state.py UserPromptSubmit", "timeout": 5, "async": true}]}],
    "PreToolUse":         [{"hooks": [{"type": "command", "command": "python3 -I /caminho/claude-desk-clock/hook_state.py PreToolUse", "timeout": 5, "async": true}]}],
    "PostToolUse":        [{"hooks": [{"type": "command", "command": "python3 -I /caminho/claude-desk-clock/hook_state.py PostToolUse", "timeout": 5, "async": true}]}],
    "PostToolUseFailure": [{"hooks": [{"type": "command", "command": "python3 -I /caminho/claude-desk-clock/hook_state.py PostToolUseFailure", "timeout": 5, "async": true}]}],
    "PermissionRequest":  [{"hooks": [{"type": "command", "command": "python3 -I /caminho/claude-desk-clock/hook_state.py PermissionRequest", "timeout": 5, "async": true}]}],
    "Stop":               [{"hooks": [{"type": "command", "command": "python3 -I /caminho/claude-desk-clock/hook_state.py Stop", "timeout": 5, "async": true}]}],
    "Notification":       [{"hooks": [{"type": "command", "command": "python3 -I /caminho/claude-desk-clock/hook_state.py Notification", "timeout": 5, "async": true}]}],
    "SessionEnd":         [{"hooks": [{"type": "command", "command": "python3 -I /caminho/claude-desk-clock/hook_state.py SessionEnd", "timeout": 5, "async": true}]}]
  }
}
```

- O hook nunca falha: qualquer erro sai com código 0.
- Ele grava um JSON por sessão. Cada um guarda:
  - a ferramenta em uso, com um resumo da entrada;
  - o prompt (80 primeiros caracteres);
  - a hora de início do turno;
  - o PID do processo `claude`.
- Nada sai do PC além do que aparece na tela do relógio.

### 8. Consumo semanal (opcional)

A barra de cima mostra o seu limite semanal. A fonte mais barata é a barra de status do Claude Code, que recebe `rate_limits` a cada atualização. Acrescente ao seu script de statusline (ele lê o JSON da entrada padrão, precisa do `jq`):

```bash
input=$(cat)
pct=$(jq -r '.rate_limits.seven_day.used_percentage // empty' <<<"$input")
reset=$(jq -r '.rate_limits.seven_day.resets_at // "null"' <<<"$input")
dir="$HOME/.local/state/smart-clock"
if [ -n "$pct" ] && [ -d "$dir" ]; then
  printf '{"fetched_at": %s, "source": "statusline", "usage": {"seven_day": {"pct": %.0f, "resets_at": %s}}}' \
    "$(date +%s)" "$pct" "$reset" > "$dir/usage.json.$$" && mv -f "$dir/usage.json.$$" "$dir/usage.json"
fi
```

Se ninguém atualizar esse arquivo por 30 min, o daemon consulta `api.anthropic.com/api/oauth/usage` direto, com o token de `~/.claude/.credentials.json`. Essa API responde 429 com frequência, então depois de uma falha o daemon espera mais a cada vez, até 1 h.

### 9. Rode o daemon como serviço de usuário

`~/.config/systemd/user/smart-clock-status.service`:

```ini
[Unit]
Description=Status do Claude Code no relógio da mesa
After=network-online.target

[Service]
Type=simple
Environment=CLOCK_HOST=192.168.1.50
WorkingDirectory=/caminho/claude-desk-clock
ExecStart=/usr/bin/python3 /caminho/claude-desk-clock/claude_status_daemon.py
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now smart-clock-status
journalctl --user -u smart-clock-status -f
```

- **Sons.** O daemon toca um som quando uma sessão passa a esperar você e quando uma que rodava termina. Para desligar, acrescente `Environment=SMART_CLOCK_SOUND=0`.
- **Aviso no PC.** Se o relógio passar 10 min sem responder, aparece uma notificação no PC, e outra quando ele volta.

## O cartão de status

- **Lista** (normal).
  - A barra de cima mostra o consumo semanal e quando ele zera.
  - Cada terminal ocupa uma linha com:
    - bolinha na cor do estado (amarelo esperando, laranja rodando, verde pronto, cinza livre);
    - nome da sessão;
    - há quanto tempo está nesse estado;
    - o que está fazendo ("Editando Hero.tsx", "Bash · npm test", "Pensando", "Pronto").
  - A barra de baixo mostra o resumo ("2 RODANDO · 1 PRONTO") e a hora.
- **Cartão** (quando alguma sessão precisa de você). Ele mostra:
  - "PRECISA DE VOCÊ" e o nome da sessão, grande;
  - o motivo ("Pediu permissão");
  - um chip com a ferramenta e o comando;
  - há quanto tempo está esperando.
- **Nome da sessão.** O nome dado com `/rename`; sem ele, o título que o Claude Code gera; sem nenhum dos dois, o nome da pasta. Nome comprido diminui a fonte, depois perde as palavras de ligação e só então é cortado.
- **Esc e permissão negada.** O Claude Code não dispara o evento de fim nesses casos, mas grava "[Request interrupted by user]" no transcript. O daemon lê essa marca, e o terminal aparece como "Interrompido" em vez de ficar preso em "esperando".

## Página de configuração e API

A página em `http://<ip-do-relógio>/` tem quatro abas:
- **Estado:** o que está na tela, com miniatura ao vivo, e a **tela principal**.
- **Rotação:** alternar a lista (ordem, tempo de cada item, adicionar e tirar) ou deixar um GIF fixo.
- **GIFs:** enviar arrastando (GIF maior é reduzido no navegador), e apagar.
- **Ajustes:** modelo do relógio, brilho, modo noturno, cidade e gama.

O relógio atende um cliente por vez, então a página manda os pedidos em fila.

API HTTP (porta 80). Erros voltam com código HTTP de erro e mensagem curta:
- 400: entrada inválida;
- 401: senha;
- 404: não existe;
- 413: GIF maior que 240×240 ou página maior que 64 KB;
- 507: sem espaço.

| Rota | O que faz |
|---|---|
| `GET /status` | versão, memória e flash livres, sinal do WiFi, reconexões, tela atual (`card`, `gif:<nome>`, `weather`), validade do cartão, gama, modo seguro, `mode`, `face`, `gif_fixed`, `temp`, `weather_desc` |
| `POST /card?ttl=S&urgent=0\|1` (multipart `file`) | guarda o GIF do cartão por S segundos (1–3600); ele aparece conforme o `mode` |
| `GET /card/keep?ttl=S` | renova; 404 se já venceu |
| `GET /card/clear`, `GET /card/file` | tira o cartão / devolve o cartão |
| `POST /gif/upload` (multipart `file`, `?name=`) | guarda GIF de até 240×240 em `/gifs/`; mantém 64 KB livres |
| `GET /gif/list`, `GET /gif/delete?name=`, `GET /gif/file?name=` | a biblioteca |
| `GET /rotation`, `POST /rotation` (JSON) | `[{"type":"gif","name":"x.gif","seconds":60}]`, até 16; itens `weather` de versões antigas são aceitos e pulados; vazia = relógio nos modos de GIF |
| `GET /settings` | ajustes atuais (sem segredos) |
| `GET /set?brightness=&night_brightness=&night_start=&night_end=&city=&gamma=&mode=&face=&gif_fixed=` | brilho 0–100; noturno em horas 0–23 (pode virar a meia-noite); cidade do clima; gama 1/2/4/8; `mode` 0 só relógio, 1 só GIF, 2 só Claude, 3 GIF + Claude quando chamar, 4 relógio + Claude quando chamar; `face` 0 Clássico, 1 Gigante, 2 Analógico, 3 Retrô, 4 Por extenso; `gif_fixed` um GIF da biblioteca para ficar fixo, vazio para alternar a lista (404 se não existir; apagar esse GIF volta a alternar) |
| `POST /www/upload` (usuário e senha, multipart `file`) | troca a página (até 64 KB) |
| `POST /update` (usuário e senha) | OTA do firmware; `GET /restart` reinicia |

O mesmo pela linha de comando:

```bash
python3 clock_api.py status
python3 clock_api.py gif add ~/Downloads/algum.gif legal.gif     # reduz para caber em 240×240
python3 clock_api.py rotation set '[{"type":"gif","name":"legal.gif","seconds":120},{"type":"gif","name":"outro.gif","seconds":60}]'
python3 clock_api.py set mode=3 face=3 brightness=40
python3 clock_api.py set gif_fixed=legal.gif                              # gif_fixed= volta a alternar
python3 push_card.py "Título" "linha 1" "linha 2"               # aviso de 60 s por cima de tudo
```

## Recuperação

- **Modo seguro.** Se o relógio reiniciar por falha (exceção ou watchdog), ele sobe ignorando a rotação salva e mostra só o relógio. O `/status` passa a mostrar `"safe_mode":true`. Para sair, apague o GIF suspeito e salve a rotação de novo (ou escolha o modo de novo); o botão "Salvar" da página fica habilitado no modo seguro para isso.
- **Ponto de acesso de socorro.** Se o WiFi não conectar em 3 min depois de ligar, o relógio abre a rede definida em `AP_SSID`/`AP_PASS` e avisa na tela. Em `http://192.168.4.1/` dá para trocar o WiFi ou enviar firmware.
- **Quedas de WiFi.** O relógio reconecta sozinho, e reinicia depois de 10 min desconectado.
- **Volta ao de fábrica.** O fabricante publica o firmware em github.com/JUZIPi-tech/SD_PRO (V1.1.8, que nunca rodamos). Grave com `clock_api.py ota`. Ele deve voltar com o ponto de acesso de configuração do fabricante, porque o sistema de arquivos muda.

## Números e limites

- **Espaço para GIFs.** A biblioteca guarda cerca de 1,8 MB (64 KB ficam de reserva). Um GIF de 480×480 com uns 100 quadros vira 0,7 a 1,1 MB, então cabem dois ou três desses. A página reduz GIF de até 300 quadros; mais longo que isso, use o `clock_api.py gif add`.
- **Memória.** Medida na 0.5.0: ~40 KB livres num modelo de relógio e ~16,5 KB com GIF ou cartão tocando. A OTA funciona nos dois casos (testado na 0.4.1, que usa a mesma RAM). No ESP8266 os textos fixos do código e as tabelas do `sinf`/`cosf` da libm (~1 KB) ficam na RAM; por isso o analógico usa uma aproximação própria do seno.
- **Desgaste da flash.** O cartão é regravado a cada mudança (no mínimo 5 s entre envios, 20 s se só a ferramenta mudou), sempre no mesmo arquivo. O LittleFS espalha o desgaste.
- **A maior parte da API não tem senha.** Só a OTA e o envio da página pedem. Deixe o relógio numa rede de confiança.
- **Um cliente por vez.** É como o `ESP8266WebServer` funciona.
- **Fontes.** O clima vem do OpenWeatherMap a cada 10 min. A hora vem por NTP (`pool.ntp.org`).

## Como foi feito

O projeto inteiro foi desenhado e feito com o Claude Code, em sessões de programação em par. O caminho foi sempre o mesmo: desenho curto, plano, execução com teste antes do código e revisão independente no fim. Os documentos de desenho e os planos estão em `docs/`. Eles registram cada decisão, inclusive as que deram errado, como a calibração de fábrica da tela que trocou laranja por azul, ou o leitor de GIF do navegador que só existe em páginas HTTPS (o relógio serve HTTP simples, então a página passou a ler o GIF com código próprio).

Testes:

```bash
cd firmware && pio test -e native            # lógica do firmware
python3 -m unittest discover -s tests        # lado do PC (os testes de GIF da página precisam do Node; sem ele, são pulados)
```

## Licença

MIT, para o código e a documentação deste repositório. Ela não cobre o mascote do Claude (personagem da Anthropic) nem o firmware, o manual ou a interface web do fabricante, e nada disso vem incluído.
