# Modos da tela, GIF fixo e redutor de GIF na página (desenho curto)

Data: 14/12/2026. Aprovado na conversa ("sim, pode seguir"), com dois pedidos a mais do dono: escolher entre
alternar os GIFs ou deixar um fixo, e reduzir na página os GIFs de 480x480.

## Por quê

A tela principal tinha dois controles separados: o Claude (por cima / só quando precisar / nunca) na aba Estado,
e GIFs + relógio na aba Rotação. O dono não achava o que queria ("só quando o Claude precisa de mim + GIF").
Ele quer escolher o que fica na tela numa lista só. E a maioria dos GIFs que ele acha é 480x480, que a página
recusava.

## O que muda

**Cinco modos** (ajuste `mode` no relógio, no lugar de `card_mode`):

| `mode` | Nome | Sem cartão | Cartão do Claude |
|---|---|---|---|
| 0 | Só relógio | modelo de relógio | nunca |
| 1 | Só GIF | GIFs | nunca |
| 2 | Só Claude | relógio (só quando não há cartão: PC desligado) | sempre que houver |
| 3 | GIF + Claude quando chamar | GIFs | só urgente (alguma sessão espera resposta) |
| 4 | Relógio + Claude quando chamar | modelo de relógio | só urgente |

- Padrão de instalação nova: 2 (o mais perto do comportamento antigo).
- Nos modos de GIF:
  - **alternando**: passa a lista da aba Rotação, cada GIF pelo tempo dele;
  - **fixo**: o ajuste `gif_fixed` com o nome de um GIF; se ele sumir, volta a alternar;
  - sem nenhum GIF mostrável, aparece o relógio (a tela nunca fica preta).
- O item "relógio" sai da lista da rotação: os modos já dizem quando o relógio aparece. O relógio ignora itens de
  relógio que ainda estejam numa lista salva antes.
- Escolher modo ou GIF fixo tira do modo seguro, como salvar a rotação já tirava (é uma ação do dono).

**Daemon do PC** lê o `mode` no `/status` a cada 30 s:
- modo 2: nunca tira o cartão por inatividade (hoje sai depois de 30 min parado);
- modos 0 e 1: não envia cartão (o relógio não mostraria; poupa gravações na flash) e tira o que estiver lá;
- modos 3 e 4: só envia enquanto alguma sessão espera resposta; quando ninguém espera, tira o cartão.

**Página:**
- Estado: seletor com os 5 modos e uma linha explicando o escolhido.
- Rotação: "Alternar a lista" ou "Um fixo" (com a escolha do GIF); a lista só vale ao alternar.
- GIFs: GIF maior que 240x240 é reduzido no navegador antes do envio, mantendo proporção, quadros e tempos.
  Mesmo método do `clock_api.py gif add`: paleta única tirada de vários quadros, sem pontilhado, e cada quadro
  grava só a área que mudou. A página lê o GIF com código próprio (o `ImageDecoder` do navegador só existe em
  HTTPS, e a página do relógio é HTTP), então funciona em qualquer navegador. GIF enviado pela página entra na
  lista; GIF apagado pela página sai dela.

## Abordagens

- **A. Modo no firmware (escolhida).** Um ajuste só, que o relógio e o daemon leem. Guarda a lista de GIFs intacta
  ao trocar de modo.
- B. Só na página, como atalhos que regravam `card_mode` e a rotação. Descartada: "Só Claude" precisa que o daemon
  pare de tirar o cartão, e "Só relógio" apagaria a lista de GIFs.
- Redutor: no navegador (escolhido), porque o ESP8266 não tem memória para decodificar e recodificar; no PC já
  existe (`clock_api.py gif add`), mas o dono quer pela página.

## Decisões do construtor (o dono pode mudar)

- O daemon descobre o modo a cada 30 s: trocar para "Só Claude" leva até 30 s para o cartão aparecer.
- Sem migração de `card_mode`: o relógio do dono é ajustado à mão para o modo 3 depois da gravação.
- Página continua um HTML único, sem nada da internet, até 64 KB.
