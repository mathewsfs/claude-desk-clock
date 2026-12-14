# Tela principal e modelos de relógio: desenho curto

Data: 14/12/2026. Aprovado pelo dono na conversa: "faça" para a proposta abaixo.

**Por quê:** às vezes ele quer deixar só o GIF na tela, sem o cartão do Claude. Também quer outros modelos para a tela de
hora.

**Abordagem:**
- A escolha fica no relógio, como ajuste salvo. Vale com o PC desligado e a página controla.
- O PC só informa se o cartão é urgente.
- Descartado: o PC decidir sozinho. Ele não vê a página e não funciona com o PC desligado.

**Tela principal (`card_mode`):** seletor no topo da aba Estado.
- `0`, **Claude por cima:** como hoje.
- `1`, **Claude só quando precisar de você:** o cartão só aparece se veio marcado como urgente. O PC marca urgente quando
  alguma sessão está esperando resposta (`waiting`).
- `2`, **Só GIF e relógio:** o cartão nunca aparece. O relógio continua aceitando e guardando o cartão, então voltar para o
  modo 0 é imediato.

Na API, `POST /card?ttl=S&urgent=1` (o urgente é opcional, 0 ou 1) e `/set?card_mode=0|1|2`.

**Modelos (`face`):** em Ajustes → Modelo, com miniatura de cada um; `/set?face=0..4`. A troca redesenha a tela na hora se ela
estiver mostrando a hora. Todos são desenhados pelo relógio, sem arquivo nem fonte extra.
- `0`, **Clássico:** o de hoje.
- `1`, **Gigante:**
  - hora e minuto enormes, um em cima do outro (fonte 8 da TFT_eSPI);
  - hora em branco, minuto em laranja;
  - data e temperatura pequenas embaixo.
- `2`, **Analógico:**
  - mostrador com marcas;
  - ponteiros de hora e minuto brancos, o dos segundos em laranja, redesenhados a cada segundo;
  - temperatura e data pequenas dentro do mostrador.
- `3`, **Retrô:**
  - LED de 7 segmentos desenhados à mão, em âmbar;
  - segmentos apagados visíveis de leve, dois-pontos piscando;
  - data e temperatura em dígitos menores.
- `4`, **Por extenso:** a hora escrita em português, como "são dez" / "e quinze" / "da manhã".
  - Os minutos são exatos.
  - Meio-dia e meia-noite têm nome próprio.
  - As fontes da TFT_eSPI só têm ASCII, então o relógio desenha à mão o acento de "três" e o til de "manhã".

**Estado na página:**
- `/status` ganha `temp` (ou `null`) e `weather_desc`, para a miniatura imitar o modelo escolhido.
- `/settings` ganha `card_mode` e `face`.

**Fica de fora:**
- modelo por item da rotação (por enquanto um modelo só para todo o relógio);
- fontes suaves com acento.
