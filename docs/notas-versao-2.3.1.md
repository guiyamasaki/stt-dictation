# STT Dictation 2.3.1 — a cota da Groq diminuiu, e agora você consegue ver o quanto usa

Duas coisas que vêm do mesmo problema: em 01/12/2026 a Groq avisou que o **plano gratuito** encolhe a
partir de **14/12/2026**. O app não podia continuar tratando "acabou a cota do dia" como se fosse
"espere alguns segundos" — e não dava para saber se o uso estava perto do teto, porque nada era medido.

---

## 1. O limite novo da Groq

**O que mudou** (email "GroqCloud rate limit update effective December 14", por organização, não por chave):

| | antes | desde 14/12/2026 |
|---|---|---|
| Pedidos por minuto | 20 (Whisper) | **10** |
| Pedidos por dia | 2.000 (Whisper) | **100** |
| Áudio por hora | 2 h | **30 min** |
| Áudio por dia | 8 h | **2 h** |

Como o app manda **um pedido por ditado**, quem aperta é o **número de ditados**: 100 por dia. O áudio
(2 h) só seria atingido com média de 72 s por ditado, e os 10/min não incomodam um ditado de cada vez.

### O defeito que isso revelou

Todo `429` caía no mesmo caminho: 4 tentativas com espera de 2 + 4 + 8 s e, no fim, a mensagem
*"A Groq recusou por excesso de pedidos. Tente de novo em alguns segundos."* Quando a cota é **do dia**,
"alguns segundos" nunca resolve — ela só volta à meia-noite UTC (21h em Brasília).

### O que mudou no app

- **`CotaEsgotada`** (`transcribe.py`): exceção própria para "não adianta repetir". Levanta **na primeira
  tentativa** — não gasta as 4 nem os 14 s de espera.
- **Classificação do 429**: cota **do dia** (RPD/ASD, `per day`), **áudio por hora** (ASH) ou
  **passageiro** (RPM). Lê o corpo do erro e os cabeçalhos `x-ratelimit-remaining-requests` e
  `x-ratelimit-reset-requests` (formato `2m59.56s`, também `try again in 1h2m`).
- **Aviso com hora local**: *"A cota da Groq acabou por hoje: o plano gratuito dá 100 ditados e 2 horas
  de áudio por dia. Ela volta por volta das 17:07."* O limite por minuto continua sendo esperado e
  repetido como antes.

---

## 2. Contador de uso e aba Estatísticas

**Por quê**: com teto de 100, "estou perto da cota?" passa a ser operação, não curiosidade. E o app não
guardava nada — nem podia guardar o que foi falado, por privacidade.

**O que é gravado** (`%APPDATA%\STTDictation\metricas.jsonl`, uma linha por ditado **que saiu para a
API**):

```json
{"t":"2026-12-04T14:03:12","audio_s":12.4,"envios":1,"ms":1830,"modelo":"whisper-large-v3-turbo","resultado":"ok"}
```

- **Nenhum texto, nenhum áudio.** Só números: quando, quantos segundos, quantos pedidos, quanto demorou.
- `envios` conta **cada pedido de verdade** — uma nova tentativa depois de 429 ou queda de rede também
  gasta cota, então ela aparece na conta.
- Áudio sem fala (guard de silêncio / VAD) não é enviado e por isso não é contado.
- Linha estragada é ignorada; arquivo acima de 2 MB é podado para os últimos 180 dias. Medir nunca
  atrapalha ditar.

**Onde ver:**

1. **Aba Estatísticas** (nova, na janela de configurações) — resumo, duas barras (pedidos e áudio de
   hoje contra o teto), "Atualizar", "Abrir métricas" e o interruptor do contador.
2. **`python tools/metricas.py`** — no terminal, sem abrir a janela. `--dias 30` muda a janela,
   `--json` cospe os números para planilha.

Saída de exemplo:

```
Hoje (04/12): 34 ditados · 6 min 26 s de áudio · 34 de 100 pedidos (34% da cota)
Última hora: 1 de 10 pedidos · 17 s de 30 min de áudio
Média (7 dias com uso): 33,0 ditados/dia · 6,9 min/dia · 12,5 s por ditado
Dia mais pesado: 01/12 com 55 pedidos (55% da cota) e 11 min 10 s
Tempo médio de resposta: 1,7 s
Ritmo de hoje: ~2,0 pedidos por hora — nesse ritmo o teto de 100 chega às 23:40
```

---

## Verificação

- autoteste: **29 checagens novas** (10 da cota, 19 do contador), incluindo o caminho real de
  `transcrever()` com cliente falso — **1 tentativa, não 4** — e um arquivo sintético provando as somas
  do dia, da última hora, da janela de 7 dias, do dia mais pesado e dos 100 pedidos = 100%.
- o registro é conferido para ter **exatamente** os 6 campos numéricos (nada de texto).
- `tools/metricas.py` rodado de verdade contra 267 ditados sintéticos (saída conferida).
- `ruff check src tools` sem nenhum apontamento novo (o repo carrega 32 antigos, todos anteriores).
- `python tools/selftest.py` continua rodando no Windows sem microfone.

## O que ainda não existe

- **Fallback quando a cota acaba**: hoje o app avisa e espera a cota voltar. As opções medidas estão em
  `docs/00-STATUS.md` (Gemini Transcribe, Cloudflare Workers AI, plano Developer da Groq). A decisão
  fica para depois de alguns dias de contador na mão.

---

## Conferência no Windows e os três textos errados (04/12/2026)

A aba foi escrita num ambiente sem Tk: a lógica estava testada, o desenho nunca tinha sido visto. Ao
abrir a janela de verdade no PC (1920×1080 a 150%), o desenho estava certo — nada truncado, barras
alinhadas — mas três textos estavam errados, e nenhum teste de soma pegaria isso:

| antes | depois |
|---|---|
| `Média (1 dias com uso)` | `Média (1 dia com uso)` |
| `2.0 ditados/dia · 0.7 min/dia · 0.7 s` | `2,0 ditados/dia · 0,7 min/dia · 0,7 s` |
| `Áudio hoje: 1 de 120 min` (com 40 s) | `Áudio hoje: 40 s de 120 min` |

- `metricas._minutos()` virou **`metricas.duracao()`** (pública), para a aba e o terminal escreverem a
  mesma duração; `_dec()` põe a vírgula decimal; `_prazo()` resolve singular/plural.
- 3 checagens novas no autoteste (**108 no total**, TUDO OK) e `ruff check src tools` limpo.
- O release **v2.3.1** saiu depois dessa correção: o `Setup` publicado é o mesmo `.exe` que ficou
  instalado no PC (SHAs na seção *Release v2.3.1* do `00-STATUS.md`).
