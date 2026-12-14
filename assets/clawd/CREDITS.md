# Mascot GIFs (not included)

The status card can show the Claude Code mascot next to the session list. The GIFs are **not in this
repository**: the character belongs to Anthropic, and the animations come from the unofficial community
project **Mascot Studio** (https://github.com/Harriszed/mascot-studio, release v1.7.2, `mascot-gifs.zip`),
based on reference animation by Ayotomiwa Wale-Durojaye. That project states that no license for
redistributing the artwork was found, so this repository does not redistribute it either.

Without the GIFs everything works; the card just has no mascot.

To add them on your own machine, download `mascot-gifs.zip` from that release and copy these animations here
(transparent 480x440 GIFs), renamed:

| File here | Animation in the pack |
|---|---|
| `working.gif` | running-commands |
| `waiting.gif` | waiting-for-you-fluid |
| `done.gif` | done-fluid |
| `idle.gif` | asleep-fluid |
| `limit.gif` | context-nearly-full-fluid |

Then restart the service (`systemctl --user restart smart-clock-status`). `*.gif` in this folder is ignored by git.

---

**Português:** os GIFs do mascote não vêm no repositório (o personagem é da Anthropic e o pacote comunitário não
tem licença de redistribuição). Baixe o `mascot-gifs.zip` do Mascot Studio v1.7.2 e copie as animações acima para
esta pasta com os nomes da tabela. Sem eles tudo funciona, só sem o mascote.
