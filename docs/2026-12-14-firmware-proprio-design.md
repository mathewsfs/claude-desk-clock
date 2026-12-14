# Firmware próprio do relógio — desenho

Data: 14/12/2026. Projeto pessoal.

## Intenção

O relógio de mesa (JUZIPi "SD Pro", ESP8266, tela 240x240) mostra o acompanhamento do Claude.
O firmware de fábrica é fechado. Por isso hoje existem vários problemas:
- **Quedas de WiFi:** o relógio já caiu duas vezes (04/11 e 14/12) e só voltou religando na tomada.
- **Desgaste da flash:** cada estado do Claude vira uma foto gravada na flash.
- **Contorno no daemon:** o `/photo/delete` religa todas as fotos, então o daemon alterna `claude_a`/`claude_b`.
- **Senha exposta:** a senha do WiFi aparece em texto puro em `/config`.

A ideia é trocar esse firmware por um nosso, que sirva de **base para ir montando ao longo do tempo**. O foco é o acompanhamento e as notificações do Claude. O resto vem depois: GIFs, clima e ideias que ainda não existem.

## Metas

- O cartão do Claude (GIF animado que o PC já gera em `render.py`) aparece na hora e por cima de tudo.
- Sem o cartão (Claude parado ou PC desligado), o relógio passa por uma **rotação** configurável: GIFs guardados nele e a tela de hora + clima.
- Ideias novas entram quase sempre só pelo PC, sem regravar o relógio: o PC gera um GIF e o manda para a biblioteca ou a rotação.
- O WiFi se recupera sozinho, sem tomada.
- Atualizações do firmware vão sempre pela rede.

## Não-metas (por agora)

- Os temas de fábrica: flip clock, previsão de 5 dias, mostrador, fotos estáticas como função separada (foto = GIF de um quadro).
- Integração com Home Assistant e ESPHome.
- Tela de toque ou sensores: a placa não tem.

## Anti-metas

- **Brick:** deixar o relógio sem rede e sem atualização. **Não há plano B físico**: o dono não tem adaptador USB-serial nem placa ESP8266 avulsa e aceitou o risco ("se der ruim, jogo fora", 14/12). Por isso a etapa 1 é a menor possível, só com padrões consagrados do core ESP8266, e nada entra nela que não sirva para manter rede e OTA vivas.
- **Status do Claude parado por dias** durante a troca.
- **Senha nova exposta:** a senha do WiFi ou a do OTA não podem aparecer em nenhuma resposta da API.

## Restrições e fatos medidos

- **Placa:**
  - ESP8266 (o binário original diz "Firmware ONLY supports ESP8266"), flash 4 MB.
  - Cabeçalho do binário original `e9 01 02 40`: modo DIO, 40 MHz, 4 MB.
  - Roda a V1.0.6 de fábrica: não tem a rota `/version`, que só existe a partir da V1.1.8.
  - A USB é **só energia**: dois cabos testados, nenhum aparelho no `lsusb`.
  - Gravação: só pela rede. O `/update_ota` de fábrica aceita POST multipart no campo `update`, e o nome do arquivo precisa começar com "SDP".
- **Tela:** ST7789V 240x240 sem pino CS, SPI mode 3. Pinos prováveis, iguais aos do GeekMagic Ultra (devices.esphome.io/devices/geekmagic-ultra):
  - CLK GPIO14, MOSI GPIO13;
  - DC GPIO0, RST GPIO2;
  - luz de fundo PWM GPIO5 (a comunidade usa invertida).

  **Não confirmado neste aparelho.**
- **Rede e PC:**
  - O relógio está na LAN em <ip-do-relógio> (DHCP). O PC não tem WiFi.
  - O daemon atual roda no PC (`smart-clock-status.service`, systemd do usuário) e envia o cartão no máximo a cada 5 s por mudança de estado, ou a cada 20 s quando só muda a ferramenta em uso.
- **Cartões do Claude:** GIF 240x240, 8 a 30 quadros, 8 a 24 KB.
- **Ajustes atuais lidos do relógio:**
  - a cidade do dono; brilho 52;
  - modo noturno ligado das 18h às 7h, com brilho 39;
  - NTP pool.ntp.org; 24 h; Celsius.
  - A chave do OpenWeatherMap e o WiFi estão no `/config` de fábrica e serão copiados uma vez para o arquivo local de segredos.
- **Versão de fábrica mais nova:** V1.1.8, em github.com/JUZIPi-tech/SD_PRO. Mesma API, só melhora NTP e fuso. É a versão de volta.

## Abordagens consideradas

- **A. O PC desenha tudo, o relógio só mostra.** Toda ideia nova seria Python. Descartada: sem PC sobra só a hora, e GIF quadro a quadro pela rede fica travado.
- **B. Cada ideia vira uma tela no firmware.** Funciona sem PC. Descartada: cada ideia exigiria C++ e regravação, pesado para algo que vai evoluir aos poucos.
- **C. Mistura (escolhida pelo dono).** O relógio tem poucos blocos genéricos (tocar GIF, cartão por cima, hora + clima, rotação). O PC compõe as ideias com eles. Só comportamento realmente novo pede firmware.

## Desenho

### Firmware (Arduino core ESP8266 + PlatformIO)

**Telas e prioridade**
1. **Cartão:** um GIF em `/card.gif`, válido até expirar.
   - O PC envia o GIF com uma validade em segundos e renova a validade sem reenviar o arquivo.
   - Quando expira (PC desligou, daemon caiu) ou o PC manda limpar, volta a rotação.
2. **Rotação:** lista em `/rotation.json`, com itens `{"type": "gif", "name": "...", "seconds": N}` ou `{"type": "weather", "seconds": N}`.
   - Lista vazia ou inválida = só a tela de clima.
   - GIF que sumiu da biblioteca é pulado.
3. **Hora + clima** (desenhada pelo relógio):
   - Conteúdo: hora grande HH:MM, data, temperatura, descrição curta e cidade.
   - Clima do OpenWeatherMap (`/data/2.5/weather`, http), atualizado a cada 10 min.
   - Sem clima, mostra só a hora. Sem hora sincronizada, mostra "--:--".
   - Fuso fixo UTC-3 (Brasília, sem horário de verão). NTP pool.ntp.org, com servidor de reserva.
4. **Brilho:** brilho normal e noturno, com horário de início e fim do noturno. Valem para todas as telas.

**GIFs**
- Tocados da flash (LittleFS), em loop, respeitando o tempo de cada quadro.
- 240x240 em tela cheia; menores ficam centralizados.
- **Biblioteca:** enviar, listar com tamanho, apagar.
  - Nome: só letras, números, `-`, `_`, `.`, até 31 caracteres.
  - Envio recusado se deixar menos de 64 KB livres (reserva do cartão).

**Rede e segurança contra brick**
- **Reconexão:** WiFi em modo estação com reconexão automática. Se ficar 10 min sem conexão, reinicia.
- **Ponto de acesso de socorro:** se não conectar em 3 min depois de ligar, abre o ponto de acesso "Relogio-Setup", protegido por senha, e continua tentando a rede de casa.
  - Pelo celular ele oferece uma página para trocar SSID e senha e outra para enviar firmware.
  - Cobre troca de roteador ou senha sem abrir o relógio.
- **OTA pela rede** com usuário e senha (HTTP basic). A senha fica num arquivo local de segredos, fora de qualquer resposta.
- **Segredos:** WiFi, senha do OTA, senha do ponto de acesso e chave do clima ficam em `firmware/include/secrets.h`, só local. Cidade, brilho e noturno ficam em `/settings.json` e mudam pela API.
- **Build:** 4 MB, modo DIO como o de fábrica (ou DOUT, que funciona em qualquer chip). Layout com LittleFS de cerca de 2 MB.
- **Imagem sempre ≤ 480 KB:** no ESP8266 a área de programa tem ~1 MB, e a OTA precisa que a imagem nova caiba ao lado da atual (a de fábrica tem 489 KB). Vale para a primeira gravação e para todas as seguintes.

**API HTTP** (porta 80, LAN, sem senha exceto o OTA)
- `GET /status` (JSON): versão, tempo ligado, motivo do último reinício, memória livre, flash livre, sinal do WiFi, número de reconexões, tela atual, segundos restantes do cartão.
- Cartão:
  - `POST /card?ttl=S`: corpo multipart, campo `file`, GIF;
  - `GET /card/keep?ttl=S`;
  - `GET /card/clear`.
- Biblioteca:
  - `POST /gif/upload` (multipart `file`);
  - `GET /gif/list`;
  - `GET /gif/delete?name=`.
- Rotação: `POST /rotation` (corpo JSON da lista) e `GET /rotation`.
- Ajustes: `GET /set?brightness=&night_brightness=&night_start=&night_end=&city=`.
- OTA:
  - `POST /update` (com senha);
  - `GET /restart`.
- Respostas de erro com código HTTP de erro. Nunca "OK" para chave inválida, como o de fábrica faz.

### PC

- **`clock_api.py`:** reescrito para a API nova, com os comandos `status`, `gif add/list/del`, `rotation get/set`, `set`, `card clear`, `ota <arquivo.bin>`.
- **`claude_status_daemon.py`:**
  - O `Pusher` passa a enviar o GIF para `/card` com validade de 180 s e renova com `/card/keep` a cada 60 s. Somem o revezamento `claude_a`/`claude_b`, o `prepare_clock` e a troca de temas.
  - Depois de 30 min sem atividade do Claude, limpa o cartão e o relógio cai na rotação.
  - O teste de vida passa a ser `/status`.
  - Sons, consumo e aviso de relógio fora do ar continuam iguais.
  - Ritmo mínimo de envio continua o atual (5 s / 20 s). O desgaste da flash fica igual ao de hoje, mas num único arquivo sobrescrito. Guardar o cartão na RAM é melhoria futura, se a memória livre medida permitir.
- **Testes:** os testes existentes em `tests/` são ajustados. A lógica pura do firmware (rotação, validade do cartão, horário noturno) fica separada do hardware e é testada no PC, no ambiente `native` do PlatformIO.

### Etapas

0. **Ensaio do caminho de gravação**
   - Regravar a própria V1.0.6 de fábrica (`docs/firmware-original/`) por cima dela, pelo `/update_ota`.
   - Só a área de programa muda; a configuração fica.
   - Prova que o `/update_ota` funciona com um binário conhecido antes de mandar código nosso.
1. **Base segura**
   - Firmware mínimo: WiFi + reconexão + ponto de acesso de socorro + OTA com senha + `/status` + tela de teste (cores e texto, para confirmar os pinos).
   - Gravado pelo `/update_ota` de fábrica.
   - **Critério de pronto:**
     - responde em `/status`;
     - aceita uma segunda gravação pela nossa OTA (a mesma base com versão +1);
     - a volta funciona antes de qualquer outra coisa.
   - Tela preta = ajustar pinos e regravar pela rede.
   - Durante a troca, o `smart-clock-status.service` fica parado, para não encher o log nem notificar.
2. **Uso**
   - Cartão, GIFs, rotação, hora + clima, brilho noturno, `clock_api.py` e daemon novos.
   - O GIF do Pokémon (`GameBoyPokemonGIF-ez.gif`, 24 KB) **se perde** na etapa 1: a API de fábrica não deixa baixar arquivos e não há cópia no PC. Se o dono achar o original ou outro parecido, ele vira o primeiro item da biblioteca.
   - O serviço volta a rodar ao fim.

### Volta ao de fábrica

Gravar a V1.0.6 de fábrica (a que roda hoje, já ensaiada na etapa 0) pela nossa OTA. O sistema de arquivos muda, então ele provavelmente volta sem configuração e abre o ponto de acesso de fábrica, que se configura pelo celular. A V1.1.8 (github JUZIPi-tech/SD_PRO) fica só como opção, porque nunca rodou neste aparelho. O último recurso, caso a nossa base trave antes do WiFi, é abrir o relógio e gravar com um adaptador USB-serial de 3,3 V (GPIO0 no GND ao ligar).

## Decisões minhas (o dono pode mudar)

- **Stack:** PlatformIO + Arduino, não ESPHome. ESPHome no ESP8266 pisca sem framebuffer e não lida bem com imagens que mudam o tempo todo.
- **Clima:** hora + clima desenhados pelo relógio como tela de descanso. Ele aceitou o clima e pediu GIFs e coisas futuras.
- **Validade do cartão:** 180 s, renovada a cada 60 s.
- **Prazos de rede:** socorro em 3 min e reinício após 10 min sem WiFi.
- **Reserva de flash** de 64 KB para o cartão.
- **Ferramentas novas:** PlatformIO via brew ou pipx. As bibliotecas são baixadas pelo PlatformIO.
- **Histórico:** git local em `smart-clock` (sem remoto, como os projetos pequenos). Commits só quando ele pedir.

## Para o construtor decidir

- Biblioteca de tela (TFT_eSPI ou Arduino_GFX): a que funcionar com ST7789 sem CS em SPI mode 3. Decodificador de GIF: AnimatedGIF (bitbank2).
- Desenho exato da tela de hora + clima (legível de longe; estilo limpo).
- Estrutura de pastas do `firmware/`, nomes internos e servidor de NTP de reserva.
