# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

O próprio relógio serve a página. Ela é um arquivo HTML único, com CSS e JS embutidos e sem nenhuma dependência externa, gravado na flash do ESP8266 e limitado a 64 KB.

## Users

O dono, na mesa dele, com a rede de casa. Uso principal no PC (confirmado em 14/12/2026); o celular também precisa funcionar.

## Product Purpose

O relógio é a telinha da mesa (JUZIPi SD Pro, tela de 240x240) e roda firmware próprio. Ele mostra o cartão do Claude por cima de tudo enquanto há atividade e, no resto do tempo, uma rotação de GIFs e a tela de hora e clima.

A página existe para cuidar disso sem linha de comando:
- trocar os GIFs guardados;
- montar a rotação;
- ajustar brilho, horário noturno, cidade do clima e gama da tela;
- ver o estado do aparelho.

Sucesso é configurar tudo pelo navegador, inclusive com o PC desligado (pelo celular).

## Operating Context

- Rede local, sem login (confirmado); só o envio da própria página e do firmware pede senha.
- Precisa funcionar sem internet (confirmado).
- A API do relógio está no README do projeto.
- O relógio tem pouca memória: um pedido por vez é o seguro.

## Capabilities and Constraints

- **GIFs:** até 240x240. Nome com letras, números, `.`, `_` e `-`, até 31 caracteres.
- **Biblioteca:** cerca de 2 MB de flash, com 64 KB de reserva.
- **Rotação:** até 16 itens, de 1 a 3600 s cada. Rotação vazia mostra só hora e clima.
- **Ajustes:**
  - brilho e brilho noturno de 0 a 100;
  - noturno de 0 a 23 h, podendo virar a meia-noite;
  - cidade com até 32 caracteres;
  - gama 1, 2, 4 ou 8.
- **Cartão do Claude:** quem manda é o PC. A página só mostra que ele está na tela.

## Product Principles

- O relógio é a verdade: a página relê o estado dele depois de cada mudança, em vez de supor que deu certo.
- Erro do relógio aparece com o texto que ele mandou.
- Nada na página depende da internet.
