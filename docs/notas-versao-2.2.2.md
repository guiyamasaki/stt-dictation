# STT Dictation 2.2.2 — quando o microfone fica mudo (e não é o app)

Versão curtinha, feita a partir de um caso real: depois de desligar e ligar o PC, o app "parou de
funcionar" de novo — mas era **outra coisa**. Aqui está o que descobri, porque isso vai voltar a
acontecer com qualquer headset Bluetooth.

## O diagnóstico

Medi **todos** os microfones da máquina, um por um, inclusive num programa independente do app:

| Caminho | Resultado |
|---|---|
| Mapeador de som do Windows | 0,00003 — silêncio |
| Headset, via MME | 0,00003 — silêncio |
| Headset, via DirectSound | 0,00003 — silêncio |
| Headset, via WASAPI | 0,00003 — silêncio |
| Headset, via **WDM-KS** (caminho direto do hardware) | **0,00000** — zero exato |

Permissão de microfone do Windows: liberada. Serviço de gateway de áudio do Bluetooth: rodando. Os
aparelhos "Headset Hands-Free" existiam e estavam OK.

Mesmo no caminho direto de hardware chegava **zero exato**. Conclusão: o Windows perguntava, o
headset tinha que responder, e não respondia.

**A explicação:** no Bluetooth, a **saída de som** (A2DP) e o **microfone** (Hands-Free) são caminhos
separados. O microfone do headset travou sozinho — e você continua ouvindo música normalmente, o que
faz parecer que está tudo bem. **Desligar e ligar o headset resolve.**

O log confirmou a linha do tempo: às 10:01 daquele dia ele capturou normalmente (transcreveu 290
caracteres); às 13:04 já entregava silêncio digital, em três tentativas seguidas.

## O que mudou no app

Antes, quando isso acontecia, o app dizia *"nada reconhecido"* — sem nenhuma pista de que o problema
era o aparelho. Agora ele **separa os dois casos**, usando valores medidos nesta máquina:

| Situação | Pico medido |
|---|---|
| Sala quieta, microfone funcionando | ~0,0002 |
| Microfone travado (silêncio digital) | ~0,00003 |
| Fala normal | 0,05 a 0,5 |

Quando o microfone entrega silêncio digital, a notificação passa a ser direta ao ponto:

> **"O microfone está aberto mas não está entregando som nenhum. Desligue e ligue o headset — o áudio
> continua saindo, mas o microfone dele às vezes trava — ou desconecte e conecte o Bluetooth de novo."**

E a aba **Áudio → "Testar o microfone"** dá o mesmo veredito, então você descobre em 3 segundos se o
problema é o aparelho ou o app. (O aviso aparece no máximo uma vez a cada 5 minutos, para não
incomodar.)

Também documentei isso como **limitação conhecida** no README e no documento do produto: nenhum
software do lado do PC destrava esse estado — é o aparelho.

## Como reconhecer da próxima vez

1. Você fala e não sai texto → clique no ícone da bandeja → **"Testar o microfone (3 s)"**.
2. Se ele disser que não está entregando som: **desligue e ligue o headset**.
3. Se ele disser "Captou bem" e ainda assim não sair texto, aí sim é outra coisa — me chama.

## Verificação

| Arquivo | SHA256 |
|---|---|
| `STT-Dictation-Setup-2.2.2.exe` | `e4bee95a9c9186530d3445cb34c26c76e4c649c308e200035b4637bdcb4fef5a` |
| `STT-Dictation-portatil-2.2.2.zip` | `3744d39db61b0d7d2b07a666e4dc29481c1182887f86f0e870d5dde319890bee` |

- autoteste do projeto: **48 checagens**, todas passando (as novas cobrem os dois casos: micro travado
  e silêncio normal de sala);
- `ruff check src tools` → `All checks passed!`;
- microfone verificado voltando a captar depois de desligar e ligar o headset (pico 0,00134 contra
  0,00003 do estado travado);
- dicção de ponta a ponta conferida no app instalado.

## Limitações conhecidas

- **O microfone do headset Bluetooth pode travar sozinho** (o áudio continua saindo). Solução:
  desligar e ligar o headset.
- O **anti-cheat** de alguns jogos pode bloquear o gancho global de teclado.
- Jogo em **tela cheia exclusiva** pode engolir o `Ctrl+V` — use o modo "só copiar".
- Programas abertos **como administrador** recusam texto vindo de um app não elevado.
- O aviso do **SmartScreen** na primeira execução (só sai com certificado de assinatura).
- Precisa de **internet** para transcrever.
