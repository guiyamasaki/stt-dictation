# STT Dictation

Ditado por voz para Windows: **segure uma tecla, fale, solte** — e o texto aparece onde estiver o
cursor, em qualquer programa. Transcrição pelo Whisper, através da API da Groq, com a sua própria
chave.

Clone funcional do Wispr Flow / Handy, com duas diferenças deliberadas: usa a sua chave da Groq
(sem assinatura mensal) e **fecha o microfone no instante em que você solta a tecla** — em headset
Bluetooth, isso devolve o áudio bom na hora.

## Como funciona

1. Segure a tecla (padrão `F4`).
2. Espere o **bip** — ele avisa que o microfone começou a captar de verdade.
3. Fale.
4. Solte: o microfone fecha na hora e o texto é colado no cursor.

`Esc` cancela a fala · `Ctrl+Shift+Q` encerra o app · o ícone na bandeja mostra o estado.

## Como instalar (para usar)

1. Baixe o instalador mais recente em **Releases → `STT-Dictation-Setup-<versao>.exe`**.
2. O Windows vai avisar **"Windows protegeu seu PC"**. É esperado: o programa não tem assinatura
   digital. Clique em **Mais informações → Executar assim mesmo**.
3. Siga o instalador. Ele instala **só para o seu usuário**
   (`%LOCALAPPDATA%\Programs\STTDictation`) e **não pede senha de administrador**.
4. Na primeira execução o assistente abre e pede a sua chave da Groq — com o passo a passo na própria
   tela e um botão que já abre o site.

### O que a máquina precisa

| | |
|---|---|
| **Windows** | 10 ou 11, 64 bits |
| **Python** | **não precisa** — o app traz o próprio Python 3.13 e todas as bibliotecas dentro dele |
| **Administrador** | não precisa |
| **Internet** | só para transcrever (o áudio vai para a Groq no momento do ditado) |

O programa ocupa ~87 MB em 1075 arquivos, dentro da pasta do usuário.

### Atualizar

Rode o instalador da versão nova **por cima**: ele atualiza no lugar, sem duplicar nada e sem mexer na
sua configuração nem na sua chave.

Para saber se existe versão nova sem abrir o GitHub: aba **Sistema** → **Verificar atualizações**. Ele
consulta o último release e responde "você está na mais nova" ou aponta a versão nova com o link. Não
baixa nem instala nada sozinho.

### Versão portátil (sem instalar)

Baixe o `.zip` em vez do instalador, extraia numa pasta e rode o `STTDictation.exe`. Com o arquivo
`portatil.txt` junto, configuração, chave e histórico ficam numa pasta `dados` ao lado do executável —
nada é escrito no `%APPDATA%`. Apague o `portatil.txt` para ele voltar ao padrão do Windows.

### Usa em mais de um PC?

A cota de 100 ditados/dia é da **sua conta** na Groq, não da máquina. Se você usa o app no PC e no
notebook, abra **Configurações → Estatísticas → Somar com outros PCs** e escolha uma pasta comum aos
dois (uma do OneDrive serve). Cada PC grava o próprio arquivo dentro dela e o resumo soma todos.

### Desinstalar

Menu Iniciar → **Desinstalar o STT Dictation**. Ele remove o programa e os atalhos, e pergunta se você
quer apagar também a configuração, a chave e o histórico — a resposta padrão é **Não**.

## Nomes próprios e jargões

O Whisper não conhece o nome da sua empresa. A aba **Ditado** tem dois campos que resolvem isso, e
eles funcionam de formas diferentes:

- **Nomes próprios e jargões** — lista de palavras-chave que vai junto com o áudio, como dica. Melhora
  a chance, mas **não garante**.
- **Correções** — regras `errado = certo`, uma por linha, aplicadas ao texto depois de transcrever
  (ex: `Dira = Jira`). Como é regra, o resultado é sempre igual.

Detalhes e o cuidado com palavras que também existem em português normal: veja as
[notas da versão](docs/notas-versao-2.2.0.md).

## Desenvolvimento

```powershell
# ambiente (sem admin)
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# testes automaticos (145 checagens, sem microfone)
.venv\Scripts\python.exe tools\selftest.py
# confere se nao entrou dado pessoal no que vai para o repo publico
.venv\Scripts\python.exe tools\checar_vazamentos.py
# com teste de transcricao real:
.venv\Scripts\python.exe tools\selftest.py --wav amostra.wav

# rodar o app
.venv\Scripts\python.exe run.py
.venv\Scripts\python.exe run.py --config       # abre as configuracoes
.venv\Scripts\python.exe run.py --assistente   # assistente de primeira execucao
.venv\Scripts\python.exe run.py --diagnostico  # relatorio do ambiente, sem registrar teclas

# reiniciar durante o desenvolvimento
powershell -ExecutionPolicy Bypass -File tools\reiniciar.ps1 -AbrirConfig
```

## Onde ficam os dados

| | |
|---|---|
| Configuração | `%APPDATA%\STTDictation\config.json` |
| Chave da Groq | `%APPDATA%\STTDictation\key.bin` — **cifrada pelo Windows (DPAPI)**, nunca em texto puro |
| Log | `%APPDATA%\STTDictation\stt.log` (rotativo). **Não guarda o que você dita** |
| Histórico | `%APPDATA%\STTDictation\historico.txt` — só existe se você ligar a opção |
| Métricas de uso | `%APPDATA%\STTDictation\metricas.jsonl` — **só números**: data, duração, pedidos, tempo de resposta |

A chave é amarrada ao seu usuário do Windows: nem outro usuário da mesma máquina consegue lê-la.

## Estrutura

```
src/stt/
  app.py            orquestra tudo (bandeja + teclas + audio + transcricao + interface)
  config.py         25 parametros, cada um com a propria documentacao
  secrets_store.py  chave cifrada no Cofre do Windows (DPAPI via ctypes)
  audio.py          microfone, stream "quente", pre-roll, bipe proprio, cadeia de reserva
  vad.py            detecta fala e corta o silencio das pontas (evita alucinacao)
  transcribe.py     Groq/Whisper com repeticao, backoff e cancelamento
  metricas.py       contador de uso (pedidos, audio, tempo) para a aba Estatisticas
  inject.py         colar / colar+Enter / so copiar
  hotkeys.py        gancho global de teclado (com pausa e troca de tecla)
  tray.py           icone da bandeja, estados e menu
  autostart.py      iniciar com o Windows (chave Run, sem admin)
  single_instance.py impede duas copias (senao o texto sai dobrado)
  history.py        historico opcional
  config_doc.py     gera o guia dos parametros
  logging_setup.py  log rotativo
  paths.py          onde cada coisa mora
  ui/
    janela_config.py  janela de configuracoes (4 abas)
    assistente.py     assistente de primeira execucao (4 passos)
    estilo.py         tema, cores e cabecalho escuro
tools/              selftest, gerador de icone, guia, atalhos, reiniciar
build/              empacotamento: PyInstaller, instalador Inno e montagem do portatil
legado/v1/          o codigo da versao original (1), sem nenhum segredo — so memoria
docs/               documento do produto, plano e acompanhamento (00-STATUS.md)
```

## Decisões de projeto (e o porquê)

- **Tecla não é suprimida**: continua chegando nos jogos e programas.
- **Bipe próprio**, não o do Windows: o do sistema não tem controle de volume e é estridente.
- **`warm_seconds = 0`**: microfone fecha na hora; headset Bluetooth volta ao áudio de música.
- **Enter desligado** por padrão: o texto fica para você revisar antes de enviar.
- **Guard de silêncio**: áudio sem fala não é enviado — evita o Whisper inventar frases.
- **VAD antes de enviar**: o silêncio das pontas é cortado, com folga de 200 ms para não comer o
  ataque da primeira palavra. É o que impede o Whisper de inventar crédito de legenda no fim de um
  ditado longo (ver `docs/notas-versao-2.3.0.md`).
- **Cadeia de microfones**: se o microfone escolhido não existir mais (headset desligado), o app cai
  para o padrão do Windows e, em último caso, para o microfone interno — avisando qual está em uso.

## Limitações conhecidas

- **Anti-cheat** de alguns jogos pode bloquear o gancho global de teclado.
- **Tela cheia exclusiva** pode engolir o `Ctrl+V` — use o modo "só copiar".
- Programas rodando como **administrador** recusam texto vindo de um app não elevado.
- O Windows mostrará **"Windows protegeu seu PC"** na primeira execução (sem assinatura digital).
- Precisa de **internet** para transcrever.
- **Plano gratuito da Groq** (desde 14/12/2026): **100 ditados por dia** e **2 horas de áudio por dia**
  (antes eram 2.000 pedidos e 8 horas). Os limites são por **conta**, não por chave — uma segunda chave
  na mesma conta não aumenta nada. Quando a cota do dia acaba, o app avisa a hora em que ela volta.
- **O microfone do headset Bluetooth pode travar sozinho** e você continua ouvindo áudio
  normalmente: a saída de som (A2DP) e o microfone (Hands-Free) são caminhos separados. O sintoma é o
  app abrir o microfone e receber silêncio absoluto. **Solução: desligar e ligar o headset.** O app
  detecta esse caso e avisa (e a aba Áudio → "Testar o microfone" mostra o mesmo veredito).
- **O Whisper ainda pode inventar frase em trecho sem fala** (ex: "Legenda Adriana Zanotto",
  "Obrigado."). É característica do modelo, não do app: a discussão `openai/whisper#1606` mostra o
  mesmo comportamento em áudio mudo, inclusive em legendas do Zoom. O app reduz isso por dois
  caminhos (VAD + filtro de crédito de legenda) e as duas defesas podem ser desligadas nas
  configurações (`vad`, `filtrar_artefatos`).

## Segurança e privacidade

**Conferir o arquivo baixado**: todo release publica um `SHA256SUMS` como asset. Antes de executar:

```powershell
Get-FileHash .\STT-Dictation-Setup-<versao>.exe -Algorithm SHA256
```

O valor tem que ser igual ao do arquivo e ao do corpo do release. Sem assinatura de código, esse hash é
a única forma de saber que o `.exe` é o que o build gerou. Para relatar um problema de segurança, use o
relato privado (veja [SECURITY.md](SECURITY.md)).

**O que sai da máquina**: só o áudio do ditado, para `api.groq.com`, por HTTPS, com a sua chave; e uma
consulta a `api.github.com` **quando você aperta "Verificar atualizações"** (nada automático). Sem
telemetria, sem contador de usuários.

**O que fica no disco**: só configuração, a chave cifrada, o log, o contador de uso (números) e, se você
ligar, o histórico em texto puro. O áudio nunca é gravado em arquivo: ele é montado em memória, enviado
e descartado.

**A área de transferência**: o texto ditado passa por ela para ser colado no cursor, e o conteúdo que
estava lá antes é devolvido logo depois da colagem.

**O gancho de teclado**: a tecla de falar é capturada por um gancho global (`keyboard`). Ele não precisa
de administrador e não registra teclas — só a tecla configurada —, mas alguns antivírus olham ganchos
globais com desconfiança, e o `.exe` não tem assinatura digital (daí o aviso do SmartScreen).

**Sobre a chave**: ela é cifrada pelo DPAPI da sua conta. Isso protege contra outro usuário do PC e
contra o disco ser lido em outro computador; não protege contra um programa malicioso rodando **como
você**. A alternativa seria pedir uma senha a cada ditado, e o app é feito para ser rápido demais para
isso.

**No repositório** não entra segredo nenhum: o `.gitignore` bloqueia `key.bin`, `groq_key.txt`, `.env`
e as pastas de dados do modo portátil, e a chave que você usa vive cifrada no Cofre do Windows, fora da
pasta do projeto.

Se você achar um problema de segurança, abra um relato **privado** (Security → Report a vulnerability)
em vez de uma issue pública.
