# STT Dictation 2.3.0 — a "Legenda Adriana Zanotto" e o microfone que não caía para o do notebook

Duas correções que saíram de dois incômodos reais do dia a dia. A primeira parecia bug do app e não
era; a segunda era bug do app mesmo.

---

## 1. A legenda que aparecia no fim do ditado

**O sintoma:** depois de um ditado longo, vinha um pedaço de texto inventado colado no fim —
"Legenda Adriana Zanotto", "Legenda por Sônia Ruberti", "Obrigado.", "E aí". Às vezes sozinho, sem
nada do que foi falado.

**Não é bug do app.** É característica do Whisper: o modelo foi treinado com legendas de vídeo e,
quando recebe trecho **sem fala**, ele "lembra" dos créditos de legenda em vez de devolver vazio. A
discussão [openai/whisper#1606](https://github.com/openai/whisper/discussions/1606) tem exatamente
esse caso — e um usuário relata a mesma frase nas legendas do Zoom.

### Como eu reproduzi (com áudio sintético, sem depender do microfone)

Fala sintetizada em pt-BR (voz Maria do Windows) + silêncio digital, enviada para a API com o **mesmo
modelo e parâmetros do app** (`whisper-large-v3-turbo`, `language=pt`):

| Áudio enviado | O que voltou |
|---|---|
| 12 s de silêncio puro | **"E aí"** |
| 41,6 s de fala + 10 s de silêncio puro | fala + **"Legenda por Sônia Ruberti"** |
| 41,6 s de fala + 25 s de silêncio puro | fala + **"Legenda Adriana Zanotto"** |
| 41,6 s de fala + 25 s de ruído de fundo (piso real do QCY H3) | fala + **"E aí"** |
| 41,6 s de fala + 25 s de silêncio, **cortado pelo VAD** | fala, limpa |

O gatilho é **janela de 30 s sem fala**: o Whisper processa em blocos de 30 s e, quando um bloco é
silêncio, sai uma frase inventada. É por isso que o problema aparecia em **ditado longo** — a cauda
de silêncio (o tempo entre você terminar de falar e soltar a tecla) vira o fim de um bloco.

### Por que a guarda antiga não pegava

A guarda da 2.2.2 olha o **pico do trecho inteiro** (`pico < silence_threshold` → não envia). Num
ditado longo com fala no começo, o pico continua alto — a guarda nunca disparou no uso real:

| Medição na máquina do Guilherme (21/10 a 22/10) | Valor |
|---|---|
| Clipes enviados | 53 |
| Vezes que a guarda disparou | **0** |
| Menor pico enviado | 0,095 (limite é 0,008) |

Também testei a alternativa que a própria discussão sugere (filtrar por `no_speech_prob`): **não
serve aqui** — no segmento alucinado o `no_speech_prob` voltou **0** em todas as reproduções.

### O que mudou

1. **VAD antes de enviar** (`src/stt/vad.py`): mede RMS por quadro de 20 ms, estima o piso de ruído da
   própria gravação e corta o silêncio das pontas, com folga de 200 ms para não comer o ataque da
   primeira palavra nem a última sílaba. Sem fala (ou só um clique de 50 ms), nem chama a API.
   De quebra, o áudio enviado fica menor.
2. **Filtro de crédito de legenda** (`transcribe.limpar_artefatos`): rede de segurança para o que
   escapar. Remove a **frase** inventada e mantém o seu texto — se sobrar vazio, o app trata como
   "nada reconhecido" em vez de colar a invenção. Casa o começo da frase, então uma frase legítima
   que só mencione a palavra "legenda" no meio continua passando.
3. As duas defesas são desligáveis: `vad` e `filtrar_artefatos` na config (padrão ligado), mais
   `vad_folga_ms`, `vad_piso_min` e `artefatos` (padrões extras, um por linha).

**Antes e depois no mesmo áudio** (teste de ponta a ponta com os módulos do app):

```
ANTES  (2.2.2, áudio cru):      ... quando existe silencio no final do AD ou gravado. E aí
DEPOIS (2.3.0, com VAD):        ... quando existe silencio no final do AD ou gravado.
VAD: fala 37,28 s, piso 0,00039, cortou 25,59 s — de 66,7 s para 41,1 s enviados
```

---

## 2. Headset desligado: o microfone do notebook agora entra sozinho

**O sintoma:** com o QCY H3 desligado, o app avisava "Não consegui abrir o microfone" e ficava
parado — mesmo com o microfone do notebook disponível.

**A causa** (estava em `audio.py`, dois defeitos somados):

1. `microfone_padrao()` devolvia o índice **em cache** do sounddevice sempre que ele fosse ≥ 0. Com o
   headset desligado, a cache continuava dizendo "1" (o QCY H3) — e o conserto automático da cache só
   acontecia quando ela estava em `-1`.
2. `_abrir_stream()` tentava o mesmo aparelho duas vezes (recarregando a lista, mas sem trocar de
   aparelho) e desistia.

Confirmado na máquina: o padrão do Windows era `Headset (QCY H3)` (índice 1) e o microfone do
notebook estava lá o tempo todo — `Grupo de microfones (Tecnologia Intel Smart Sound)` (índice 2).
Os outros headsets pareados (HAYLOU, Tronsmart, MeloBuds) não aparecem na lista de áudio, então
quando o QCY desliga o índice 1 realmente desaparece.

**O que mudou:**

- `microfone_padrao()` agora **valida** o índice contra a lista viva de aparelhos; se ele não existe
  mais, consulta o PortAudio na hora e valida de novo.
- **Cadeia de reserva** (`audio.cadeia_de_dispositivos`): (1) o microfone escolhido na config, se
  ainda existir → (2) o padrão do Windows validado → (3) microfones internos (MME primeiro) →
  (4) qualquer entrada válida. Mapeador de som, mixagem estéreo e loopback ficam de fora.
- Quando cai no reserva, o app **avisa qual microfone está usando** (no máximo uma vez a cada 5 min)
  em vez de dizer que não conseguiu abrir. Quando o headset volta, ele é usado de novo.
- O caminho normal não mudou: com tudo funcionando, o primeiro candidato é o mesmo de antes.

### Um detalhe que só apareceu no teste real

No primeiro teste com o headset desligado, o app captou pelo microfone do notebook — mas **por
sorte**, não pela cadeia nova: o Windows renumera a lista quando um aparelho sai, então o índice 1
(que era o headset) passou a apontar para o microfone interno, e a cache do padrão continuou dizendo
"1". Abrir o índice 1 deu certo e captou o aparelho certo por coincidência.

Corrigido: `microfone_padrao()` agora pergunta ao PortAudio **ao vivo** primeiro e só usa a cache como
reserva (antes era o contrário). E o log passou a registrar o **nome** do microfone aberto, não só o
número — `microfone aberto: 'Grupo de microfones (Tecnologia Intel Smart Sound)' (dispositivo=1)`.

---

## Verificação

- autoteste do projeto: **75 checagens, todas passando** (as novas cobrem: silêncio puro, cauda de
  silêncio, clique de 50 ms, chiado de fundo, crédito de legenda sozinho, crédito colado no fim do
  texto, frase legítima com a palavra "legenda", padrão extra da config, cadeia de microfones);
- `ruff check src tools` → `All checks passed!`;
- reprodução da alucinação na API real (tabela acima) e **antes/depois no mesmo áudio** com os
  módulos do app;
- `python tools/selftest.py` roda sem microfone e sem clicar em nada.

## Limitações conhecidas

- O Whisper **ainda pode** inventar frase em trecho sem fala; o VAD reduz muito, não zera. Se
  acontecer de novo, o log registra `artefato de silencio removido` (e o texto não é colado).
- O VAD corta **as pontas**, não o silêncio do meio. Uma pausa de 30 s no meio de um ditado ainda
  pode virar bloco silencioso — o filtro de crédito de legenda cobre esse caso.
- `no_speech_prob` da API **não serve** para isso (voltou 0 nos trechos alucinados).
- Segue valendo o que a 2.2.2 documentou: o microfone do headset Bluetooth pode travar sozinho;
  desligar e ligar o headset resolve.
