# Página de configuração no relógio — desenho curto

Data: 14/12/2026. Aprovado pelo dono na conversa ("sim, faz a página dentro do relógio").

**Por quê:** hoje só dá para configurar pela linha de comando (`clock_api.py`). Ele quer configurar pelo celular ou pelo
PC, sem depender do PC ligado.

**Abordagens:**
- **A. Página servida pelo próprio relógio (escolhida).** Funciona sem PC e é configuração do aparelho.
- **B. Página no PC.** Descartada como página principal: só funciona com o PC ligado. O ganho dela (redimensionar GIF)
  vai para o `clock_api.py gif add`.

**O que a página tem** (`http://<ip-do-relógio>/`):
- **Estado:** versão, sinal, tela atual, validade do cartão e modo seguro.
- **Rotação:** itens em ordem, com mover para cima e para baixo, segundos (1–3600), remover, adicionar GIF da biblioteca ou o
  clima, e salvar.
- **GIFs:** miniaturas, tamanho, apagar e enviar. O navegador confere se é GIF de até 240x240 antes de enviar; o relógio
  confere de novo.
- **Ajustes:** brilho, brilho noturno, início e fim do noturno, cidade e gama.

**Como:**
- **Página:**
  - arquivo único `firmware/www/index.html` (HTML, CSS e JS sem dependência externa);
  - guardado no LittleFS do relógio como `/www/index.html` e servido em `/`;
  - sem esse arquivo, ou com a rede de socorro ativa, vale a página mínima embutida (formulário de WiFi).
- **Envio da página:** `POST /www/upload`, protegido pela mesma senha da OTA. Pelo PC, `clock_api.py www firmware/www/index.html`.
  Trocar o visual não exige regravar o firmware.
- **Rotas novas para a página:**
  - `GET /settings` (ajustes atuais, sem segredos);
  - `GET /gif/file?name=` (o GIF, para a miniatura).
- **Redimensionamento:** `clock_api.py gif add` redimensiona com Pillow todo GIF maior que 240x240, mantendo a proporção,
  os quadros e os tempos.
- **Firmware:** 0.3.0, gravado pela rede, com imagem ≤ 480 KB.
- **Visual:** limpo, estilo dos widgets dele (macOS) e escuro.

**Fica de fora:**
- converter vídeo;
- recortar;
- senha para a página (a API já é aberta na LAN; só a OTA e o envio da página pedem senha).
