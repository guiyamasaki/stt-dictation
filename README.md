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

### Versão portátil (sem instalar)

Baixe o `.zip` em vez do instalador, extraia numa pasta e rode o `STTDictation.exe`. Com o arquivo
`portatil.txt` junto, configuração, chave e histórico ficam numa pasta `dados` ao lado do executável —
nada é escrito no `%APPDATA%`. Apague o `portatil.txt` para ele voltar ao padrão do Windows.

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
# ambiente (usa o Python do Anaconda como base; sem admin)
C:\Users\gui_y\anaconda3\python.exe -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

# testes automaticos (41 checagens, sem microfone)
.venv\Scripts\python.exe tools\selftest.py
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

A chave é amarrada ao seu usuário do Windows: nem outro usuário da mesma máquina consegue lê-la.

## Estrutura

```
src/stt/
  app.py            orquestra tudo (bandeja + teclas + audio + transcricao + interface)
  config.py         20 parametros, cada um com a propria documentacao
  secrets_store.py  chave cifrada no Cofre do Windows (DPAPI via ctypes)
  audio.py          microfone, stream "quente", pre-roll, bipe proprio
  transcribe.py     Groq/Whisper com repeticao, backoff e cancelamento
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

## Limitações conhecidas

- **Anti-cheat** de alguns jogos pode bloquear o gancho global de teclado.
- **Tela cheia exclusiva** pode engolir o `Ctrl+V` — use o modo "só copiar".
- Programas rodando como **administrador** recusam texto vindo de um app não elevado.
- O Windows mostrará **"Windows protegeu seu PC"** na primeira execução (sem assinatura digital).
- Precisa de **internet** para transcrever.
- **O microfone do headset Bluetooth pode travar sozinho** e você continua ouvindo áudio
  normalmente: a saída de som (A2DP) e o microfone (Hands-Free) são caminhos separados. O sintoma é o
  app abrir o microfone e receber silêncio absoluto. **Solução: desligar e ligar o headset.** O app
  detecta esse caso e avisa (e a aba Áudio → "Testar o microfone" mostra o mesmo veredito).

## Cuidados com segredos

Nada de chave entra no repositório: o `.gitignore` bloqueia `key.bin`, `groq_key.txt` e afins, e a
chave do usuário vive cifrada no Cofre do Windows, fora da pasta do projeto.
