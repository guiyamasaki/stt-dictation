# 00 — Status do projeto

> Nossas 4 etapas: **documento → plano → código → produção**
> Regra: não se avança de etapa sem a anterior estar fechada e aprovada.

| # | Etapa | Estado | O que significa estar concluída |
|---|---|---|---|
| 1 | **Documento** | ✅ **concluído** | Está escrito o que o app é, o que faz, o que não faz, e as decisões com o porquê. Nome mantido: **STT Dictation** |
| 2 | **Plano** | ✅ **concluído e executado** | Estava escrito como se executa: arquitetura, etapas, riscos, testes e critérios de aceite. Executado até o fim |
| 3 | **Código** | ✅ **concluída** — E1 revertida · E2, E3, E4, E5, E7 e E8 concluídas | Implementado e testado no ambiente de desenvolvimento |
| 4 | **Produção** | ✅ **concluída** — versão **2.5.0** buildada e instalada no PC (04/12/2026) | `.exe`, instalador, pacote portátil, Releases e aviso sobre a v1. Falta só a E6: o teste no notebook |

## Por onde começar (quem pega o trabalho agora)

**Estado**: `main` = **2.5.0**, buildada e instalada no PC principal em 04/12/2026, e `origin/main` igual ao
local — não há nada pendente de commit.

**As três últimas mudanças** (cada uma com seção própria mais abaixo): a cota nova da Groq
(`transcribe.CotaEsgotada`), o contador de uso (`metricas.py` + aba Estatísticas) — as duas na 2.3.1 — e,
antes delas, o VAD contra crédito de legenda e a cadeia de microfones (2.3.0).

**Ordem de leitura para continuar:**

1. este arquivo, até a seção **Próximos passos** (no fim) — é lá que está a decisão em aberto;
2. `docs/notas-versao-2.5.0.md` (atalho, microfone e contador somado), `2.4.0` (botão de versão) e `2.3.2`;
3. `src/stt/transcribe.py`: `CotaEsgotada`, `_cota_esgotada()`, e o parâmetro `ao_enviar` do `transcrever()`;
4. `src/stt/metricas.py`: `registrar()`, `resumo()`, `texto()`;
5. `docs/02-plano.md` — arquitetura original, se precisar do desenho geral.

**Pendente, em ordem de prioridade:**

- **decisão do fallback** depois de ~3 dias de contador (regra na seção *Próximos passos*) — o contador
  está coletando desde 04/12;
- **E6**: o teste no notebook;
- **levas 2 e 3 do backlog** (`docs/04-backlog.md`) — estado compartilhado entre ditados, não perder o
  ditado (último texto + métodos de colagem), diagnóstico em um clique, CI e build reprodutível;
- ~~abrir o repositório (público)~~ — **feito em 04/12/2026**: histórico reescrito, `LICENSE` MIT,
  auditoria fechada e repositório público (seção *Revisão de segurança*);
- ~~botão de verificar a versão~~ — **feito na 2.4.0** (aba *Sistema*, `atualizacao.py`);
- ~~front-end bonito com IA~~ — **decidido em 04/12/2026: não mexer.** A pesquisa está em
  `docs/03-front-end-com-ia.md` (três caminhos com custo e risco) e fica como referência; o app continua
  com Tk + sv-ttk, que é o suficiente para uma janela de configuração.

**Feito em 04/12/2026**: a **aba Estatísticas foi conferida no Windows** (3 defeitos de texto corrigidos —
seção própria abaixo) e o **release v2.3.1 foi publicado** no GitHub com tag, `Setup` e SHA.

**Como verificar** (no PC, PowerShell):

```
.venv\Scripts\python.exe tools\selftest.py            # tem que terminar em TUDO OK
.venv\Scripts\python.exe tools\metricas.py --dias 7
.venv\Scripts\python.exe tools\checar_vazamentos.py   # tem que dizer "limpo"
.venv\Scripts\python.exe -m ruff check src tools
```

O autoteste inteiro **não roda fora do Windows** (usa DPAPI, `winreg` e PortAudio). Trecho isolado roda:
`teste_cota_groq` e `teste_metricas` são puros e passam injetando dublês em `sys.modules`
(`sounddevice`, `keyboard`, `pyperclip`, `pystray`, `winreg`).

**Regras do projeto que não mudam**: toda mudança visível ganha uma seção nova aqui **e** um
`docs/notas-versao-<versão>.md`; `src/stt/__init__.py::__version__` é a fonte única da versão (o
`build/build.ps1` lê dela); `main` é o que é publicado.

## Nota honesta sobre a ordem

O protótipo (etapa 3) foi construído antes do documento (etapa 1), porque nos primeiros pedidos
o objetivo era "instalar e já usar" e depois "melhorar". Isso não foi desperdício: o protótipo
é hoje a **referência de comportamento** — foi ele que revelou os problemas reais (o áudio ruim do
headset, o Whisper inventando texto no silêncio, o bipe estridente, o atalho que não soltava).

A partir daqui a ordem passa a ser respeitada: este documento define o alvo, o plano diz como
chegar, o código é ajustado ao plano, e só então vem a produção.

## O que já existe hoje (no PC principal)

**Desde 04/12/2026:** a versão **instalada 2.5.0** é a que roda — em
`%LOCALAPPDATA%\Programs\STTDictation`, com atalhos na Área de Trabalho e no menu Iniciar, e
autostart ligado apontando para o executável instalado. O projeto em `C:\Users\<usuario>\stt-dictation`
continua sendo o ambiente de **desenvolvimento** (é de lá que saem as próximas versões).

Legado mantido como rede de segurança: `C:\Users\<usuario>\STTDictation` (a v1, que ainda tem a chave
em texto puro) e `%APPDATA%\STTDictation-backup-20261017-1322`.

- App funcionando em `C:\Users\<usuario>\stt-dictation`, rodando na bandeja com a tecla F4.
- Chave da Groq cifrada no Cofre do Windows.
- 37 verificações automáticas (`tools/selftest.py`), todas passando.
- Autostart e atalho da Área de Trabalho apontando para o app.
- Config preservada: F4, bipe 500 Hz a 5%, sem Enter, microfone fecha na hora.
- Rollback disponível: `C:\Users\<usuario>\STTDictation` (a v1, bem antiga) e
  `%APPDATA%\STTDictation-backup-20261017-1322`.
- **Sobras da renomeação desfeita**, a apagar quando o autor autorizar:
  `C:\Users\<usuario>\dita` (cópia do projeto) e `%APPDATA%\Dita` (cópia dos dados).

## E1 — executada e revertida (decisão do usuário)

A renomeação do app para **Dita** chegou a ser feita e verificada por completo — e depois foi
**desfeita a pedido do autor**: o nome do produto volta a ser **STT Dictation**, por ser
descritivo e já conhecido.

| | |
|---|---|
| **O que a renomeação tocou** | pasta do projeto, pacote Python (`src/stt`), pasta de dados, nome do log, atalho, chave Run do autostart e nome do mutex de instância única |
| **Ida** | `stt-dictation` → `dita` e `%APPDATA%\STTDictation` → `%APPDATA%\Dita` |
| **Volta** | tudo novamente para `stt-dictation` / `%APPDATA%\STTDictation` — o projeto anterior à renomeação ficou intacto, então voltar foi só reapontar |

**O que fica de aprendizado (e vai ser usado de verdade):**
- **Trocar a pasta de dados não invalida a chave cifrada** — o Cofre do Windows amarra o segredo
  ao *usuário*, não ao caminho do arquivo. Verificado na prática: depois de mover a pasta, o
  diagnóstico leu a chave de volta. É exatamente o que o app vai fazer no notebook (importar a
  chave em texto puro da v1 para o Cofre).
- **Como renomear sem quebrar**: só com lista fechada de edições, nunca substituição cega — a v1
  no disco também se chama `STTDictation` e seria corrompida por uma troca ingênua de texto.

**Como ida e volta foram verificadas:** `tools/selftest.py` com **37/37 OK** nas duas pontas;
log do app mostrando os ajustes preservados (`F4`, bipe 500 Hz a 5%, sem Enter, microfone
fechando na hora); autostart sempre com **uma única** entrada; e o microfone liberando em menos
de 0,3 s depois de soltar a tecla.

## E2 — CONCLUÍDA (interface gráfica e assistente)

- **Janela de Configurações** em 4 abas (Ditado · Áudio · Chave da API · Sistema), ligada ao app pela
  thread principal do Tk, com a bandeja pedindo por fila. Trocar a tecla, testar o bipe, testar a
  chave e escolher o microfone funcionam de dentro dela.
- **Assistente de primeira execução** em 4 passos (boas-vindas → tecla → chave → teste no Bloco de
  Notas), que abre sozinho quando não há chave configurada — é o que o notebook vai usar.
- **Aparência virou opção**: automático (segue o Windows), escuro ou claro, com troca na hora; o
  cabeçalho da janela acompanha (API do DWM). Virou o parâmetro nº 19.
- **Estilo centralizado** em `ui/estilo.py`; a guia dos parâmetros saiu da aba e virou botão.
- Erros dentro da interface passam a ir para o log — com `pythonw` o `stderr` some.

## Defeito corrigido (privacidade)

O log gravava **o texto de cada ditado em texto puro** — foram encontradas 15 frases do usuário no
arquivo, contradizendo a decisão de manter o histórico desligado por privacidade. Agora o log
registra apenas o tamanho (`transcrito: 42 caracteres`) e o log antigo foi apagado.

## E7 — CONCLUÍDA (repositório privado)

- Repositório: **https://github.com/guiyamasaki/stt-dictation** — privado.
- Branch padrão `main`; **37 arquivos** no primeiro commit; **nenhum segredo versionado**.
- Identidade dos commits: `Guilherme Yamasaki <40041158+guiyamasaki@users.noreply.github.com>`
  (endereço nôno-reply do GitHub — não expõe e-mail pessoal).
- Autenticação pelo `gh` (código de dispositivo) e o `gh` configurado como auxiliar de credencial
  do git.
- `README.md`, `requirements.txt` e `requirements-dev.txt` entraram no primeiro commit.

## E4 — CONCLUÍDA (empacotamento automático)

- `build/stt.spec` (receita versionada) + `build/build.ps1` (compila, **testa o executável** e monta
  o portátil) + `build/versao_info.txt` (propriedades do .exe).
- As **6 DLLs do Anaconda** que o PyInstaller não encontra são resolvidas sozinhas pelo `.spec`,
  a partir do Python base do venv — o build funciona sem passo manual.
- Resultado medido: **80 MB** em pasta e **35 MB** no pacote portátil.
- O script se recusa a entregar um executável que falhe no autodiagnóstico.

## E5 — CONCLUÍDA (instalador)

- `build/instalador.iss` gerado por `tools/gerar_instalador.py` (com BOM UTF-8) e compilado com
  Inno Setup 6 (instalado por usuário, sem administrador).
- Instalação **por usuário** em `%LOCALAPPDATA%\Programs\STTDictation`, `AppId` fixo → rodar de
  novo é atualização, nunca duplica.
- Atalhos no menu Iniciar (app, configurações, desinstalar) e na Área de Trabalho.
- **Aviso sobre a v1**: procura os atalhos antigos, confirma que é mesmo a versão antiga (procura o
  `stt_bandeja.py` na pasta), e mostra numa tela o caminho — avisando se há `groq_key.txt` em texto
  puro. **Não apaga nada.**
- Desinstalador remove programa, atalhos e a chave Run; a pergunta sobre apagar os dados tem
  **"Não" como padrão** (uma desinstalação silenciosa não destrói a configuração do usuário).
- Instalador: **25,7 MB** (`dist\STT-Dictation-Setup-2.0.0.exe`).

## Modo portátil (implementado junto)

Se existir um arquivo `portatil.txt` ao lado do executável, configuração, chave e histórico passam
a ficar numa pasta `dados` ali dentro, sem tocar no `%APPDATA%`. **Verificado na prática**: o pacote
extraído em outra pasta gravou tudo em `<pasta>\dados`.

## Erros meus encontrados e corrigidos no instalador

Foram achados testando de verdade (instalando, e não só compilando):

1. Uma linha criava atalho na pasta de **Inicialização** — o app subiria sozinho mesmo com a opção
   desligada, com risco de **dois ganchos de F4**.
2. Os atalhos do menu Iniciar iam para uma pasta chamada `(Default)` em vez do grupo do app.
3. A pergunta do desinstalador sobre apagar os dados tinha **"Sim" como padrão** — numa
   desinstalação silenciosa isso apagaria a configuração e a chave.
4. O `.ps1` de build não rodava: um travessão (—) em CP1252 vira `0x94`, que o PowerShell lê como
   **aspas de abertura**, desbalanceando o script inteiro. Lição: `.ps1` só com ASCII puro.

## Versão 2.0.0 publicada

- Release: **https://github.com/guiyamasaki/stt-dictation/releases/tag/v2.0.0**
- Arquivos: instalador (25,7 MB) e pacote portátil (35,1 MB), com SHA256 nas notas da versão.
- Notas completas em `docs/notas-versao-2.0.0.md`.

## E3 — CONCLUÍDA (robustez)

- **Tela de alta resolução**: o app se declara "ciente do DPI por monitor (v2)" **antes** de criar
  qualquer janela e ajusta as fontes ao DPI real. Sem isso, no notebook a janela nasceria borrada,
  esticada pelo Windows. Verificado: a linha aparece no log a cada subida.
- **Falhas deixam de ser invisíveis**: erro de transcrição, chave recusada, sem internet, microfone
  desconectado e falha ao colar agora geram **notificação na bandeja** com uma frase que o usuário
  entende — antes, só o ícone mudava de cor.
- **Mensagens específicas**: `transcribe.explicar_erro()` percorre a **cadeia de causas** da exceção
  (o erro de rede quase nunca está na exceção de cima) e separa chave recusada (401/403), excesso de
  pedidos (429), falha de rede e erro genérico.
- **Versão visível** na aba Sistema.
- **Teste de microfone** na aba Áudio: grava 3 s, mostra barra de nível e dá veredito. Os limiares
  estão amarrados ao guard de silêncio da config, para o teste concordar com o que o app realmente
  aceita como fala.
- **Ruff limpo** (`All checks passed!`), com `pyproject.toml` ligando as regras e each exceção
  justificada por escrito. Nenhum dos 82 apontamentos anteriores era erro de verdade. De brinde,
  14 `log.error(..., e)` viraram `log.exception(...)`: o log passou a guardar o traceback.

### Dois defeitos achados testando (e não lendo o código)

1. `medir_pico` recebia a config do microfone (`""` = "padrão do Windows") e repassava a string
   vazia ao sounddevice, que responde `Multiple input devices found for ''` — o botão de testar o
   microfone **falharia em qualquer máquina** com a configuração padrão.
2. `tools/reiniciar.ps1` usava `$instalado` como variável — mesmo nome do parâmetro `-Instalado`.
   PowerShell não diferencia maiúsculas: tentava guardar texto dentro de um switch e quebrava.

## E8 — CONCLUÍDA (nomes próprios e jargões)

Problema real do usuário: "DigiAge" saía como "de Giaji"/"DGG" e "Jira" saía como "Gira".

**Teste antes de decidir** — áudio gerado com a voz do Windows (Microsoft Maria) e enviado de
verdade para a Groq, duas vezes:

| | o que voltou |
|---|---|
| falado | "...lancei as horas no **Jira** e o cliente **DigiAge** já aprovou... uma **issue** nova no Jira para o pessoal da **DigiAge**" |
| **sem** o campo de vocabulário | "...no **Dira** e o cliente **de Giaji** já aprovou... uma **Ixo** nova no **Dira** para o pessoal da **DGiaji**" |
| **com** o campo de vocabulário | "...no **Dira** e o cliente **DigiAge** já aprovou... uma **issue** nova no **Dira** para o pessoal da **DigiAge**" |

Conclusão **medida**: o vocabulário conserta nomes de empresa (DigiAge, 2 de 2) e jargão
(issue/sprint), mas **não** conserta "Jira → Dira" — o prompt é *tendência*, não regra. Por isso
ficaram **duas camadas**:

1. `context_prompt` (já existia, campo "Nomes próprios e jargões"): lista de palavras-chave enviada
   como `prompt` para o Whisper. Custa parte dos ~224 tokens de contexto do modelo.
2. `correcoes` (**novo**): regras `errado = certo`, uma por linha, aplicadas ao texto **depois** de
   transcrever e **antes** de colar. Determinístico.

Como o `correcoes` funciona: casa **palavra inteira** (`(?<!\w)…(?!\w)`), ignora maiúsculas, aplica
as regras **mais longas primeiro** (para `de Giaji` vencer `Giaji`), aceita `#` para comentário e usa
função no `subn` para o lado direito não passar por interpretação de escape. **Privacidade**: a lista
pode conter nome de cliente, então o log registra apenas a *quantidade* de correções, nunca o texto.

Verificado: 8 checagens novas no autoteste (incluindo "não estraga gira / girou") e um teste de
encanamento que roda o caminho real de processamento com transcrição simulada, provando que o texto
que chega para colar é o corrigido.

## 2.2.1 — CONCLUÍDA (o defeito do boot: microfone não abria)

**Sintoma relatado pelo usuário**: depois de reiniciar o PC, o app avisava "Não consegui abrir o
microfone" e não funcionava mais — só voltava reiniciando. O headset Bluetooth às vezes demora a
conectar no boot, e a impressão era de que o app "não reconhecia o Bluetooth".

**Causa**: o `sounddevice` guarda o dispositivo padrão numa **cache montada no momento do import**.
O app sobe pelo autostart **antes** de o áudio do Windows terminar de subir; a cache congelou com
`-1` — e `-1` quer dizer "nenhum dispositivo" para o PortAudio. A partir daí **todo** caminho que
usa o padrão falha, inclusive a consulta da lista de dispositivos. O log mostrava
`PortAudioError: Error querying device -1`.

**Por que passava despercebido**: um processo novo (como o teste de microfone ou o autoteste) já
pega o valor certo. Só o app *em execução* ficava quebrado, e só depois de um boot com o Bluetooth
atrasado — por isso não apareceu em nenhum teste anterior.

**Conserto** (três camadas):

1. `microfone_padrao()` consulta o valor **vivo** (`sd.default._default_device`) e **conserta a
   cache** quando ela está inválida, deixando isso no log.
2. `_abrir_stream()` resolve o dispositivo **a cada tentativa** (nunca confia em valor cacheado) e,
   ao falhar, **recarrega a lista do PortAudio** (`_terminate`/`_initialize`) e tenta de novo — é
   isso que faz o headset conectado **depois** do boot funcionar sem reiniciar o app.
3. `listar_dispositivos()` passou a usar o padrão vivo, então a marcação "(padrão do Windows)" no
   dropdown fica correta.

**Verificação**: um teste que **reproduz o defeito** (força a cache para `-1` e confirma que abrir
o stream falha) e prova o conserto (o Gravador abre e o teste de microfone mede o nível); 3
checagens novas no autoteste. Também corrigida uma checagem antiga que procurava a chave da v1 —
pasta que foi apagada de propósito na limpeza de segurança.

## 2.2.2 — CONCLUÍDA (diagnóstico do microfone mudo)

Relatado pelo usuário: depois de desligar e ligar o PC, o app voltou a falhar — mas era **outra
coisa**. Medição feita aqui mostrou que **todos** os microfones entregavam silêncio digital (zero
exato até no caminho direto de hardware), inclusive num processo independente do app: o headset
Bluetooth estava com o **microfone travado**, enquanto o áudio de saída continuava normal (são
caminhos separados: saída = A2DP, microfone = Hands-Free). Desligar e ligar o headset resolveu.

O que o usuário via era *"nada reconhecido"* — sem pista nenhuma de que o problema era o aparelho.
Então o app passou a separar os dois casos, com valores medidos nesta máquina:

| Situação | Pico medido |
|---|---|
| Sala quieta, microfone bom | ~0,0002 |
| Microfone travado (silêncio digital) | ~0,00003 |
| Fala normal | 0,05 a 0,5 |

- `audio.SILENCIO_DIGITAL = 0.0001` e `audio.microfone_esta_mudo(pico)` — a regra, com os dois casos
  cobertos pelo autoteste (48 checagens).
- Bandeja mostra "microfone mudo?" e notifica (no máximo 1× a cada 5 min) com a instrução certa:
  **desligar e ligar o headset** (a primeira versão da mensagem mandava conferir o botão de mudo —
  o headset do usuário não tem esse botão, e foi corrigido).
- O teste de microfone da janela dá o mesmo veredito.
- Documentado como limitação conhecida (README e documento do produto): nenhum software do lado do
  PC destrava isso, é o aparelho.

## Próximos passos — E6 (instalar no notebook)

O que a investigação do código apontou, em ordem de importância:

| # | Item | Por quê |
|---|---|---|
| 1 | Ajuste de DPI | no notebook (tela HiDPI) a janela sai borrada |
| 2 | Notificação na bandeja quando falha | hoje só o texitinho do ícone muda; "sem internet" e "chave recusada" ficam invisíveis |
| 3 | Mensagens de erro específicas | "falha ao transcrever" não distingue rede caindo de chave inválida |
| 4 | Versão do app visível (aba Sistema) | hoje só aparece no `--diagnostico` |
| 5 | **Modo portátil de verdade** | o `.zip` ainda gravaria em `%APPDATA%`; precisa de um marcador `portatil.txt` ao lado do executável |
| 6 | Botão de testar o microfone (medidor de nível) | resolve o suporte "não grava nada" para quem receber o app |
| 7 | `pyproject.toml` + limpar os 73 apontamentos do ruff | padronização — nenhum deles é erro real |

Depois da E3: **E4** (empacotamento automático) e **E5/E6** (instalador e teste no notebook).

## Pendências conhecidas (foram para o plano)

1. ~~**`--windowed` + Anaconda**~~ **RESOLVIDO e verificado.** Faltavam 6 DLLs que o PyInstaller
   não encontra sozinho dentro do Anaconda (`ffi.dll`, `ffi-8.dll`, `tcl86t.dll`, `tk86t.dll`,
   `libssl-3-x64.dll`, `libcrypto-3-x64.dll` — todas em `anaconda3\Library\bin`). Com elas o `.exe`
   congelado roda com **todas** as bibliotecas OK, inclusive a janela do Tk. Tamanho medido:
   **74 MB** (versão em pasta). Precisa virar rotina do script de build — ou trocar o Python de
   compilação, que é uma das decisões a tomar no plano.
2. ~~**Interface gráfica**~~ **FEITA na E2**.
3. ~~**Assistente de primeira execução**~~ **FEITO na E2**.
4. ~~**Instalador Inno Setup + portátil .zip**~~ **FEITO na E4/E5** (25,7 MB e 35,1 MB).
5. **Limpeza da v1** (PC principal e notebook): **PENDENTE**. A pasta `C:\Users\<usuario>\STTDictation` ainda
   existe, com a chave da API **em texto puro e em duas cópias** (`groq_key.txt` e
   `originais\groq_key.txt`). Já não sobe com o Windows e não interfere em nada. Ordem segura:
   gerar chave nova no console da Groq → colocar nos dois apps (a janela cifra) → conferir que dita →
   **só então** revogar a antiga e apagar a pasta velha.
6. ~~**Git privado**~~ **FEITO na E7** — repositório privado no ar com 37 arquivos.

## Cota da Groq — o limite novo de 14/12/2026 (2.3.1)

**O que a Groq anunciou** (email de 01/12/2026, "GroqCloud rate limit update effective December 14",
vale a partir de **14/12/2026**), para o plano gratuito:

| | antes | a partir de 14/12 |
|---|---|---|
| Pedidos por minuto | 20 (Whisper) | **10** |
| Pedidos por dia | 2.000 (Whisper) | **100** |
| Áudio por hora | 2 h | **30 min** |
| Áudio por dia | 8 h | **2 h** |

E vale **por organização**, não por chave: duas chaves na mesma conta somam o mesmo teto.

**O que isso significa na prática para este app** (1 pedido por ditado):

- **100 ditados por dia** é o teto que aperta — um dia de uso intenso chega perto; um dia normal, não.
- **2 h de áudio por dia** é folgado (seriam ~720 ditados de 10 s).
- **10 pedidos por minuto** não aperta: ditado é uma coisa de cada vez, com segundos de intervalo.

**Defeito corrigido** (não é o limite, é o que o app fazia com ele): qualquer 429 caía no mesmo
caminho — 4 tentativas com espera de 2 + 4 + 8 s e, no fim, a mensagem *"A Groq recusou por excesso de
pedidos. Tente de novo em alguns segundos."* Quando a cota é **do dia**, "alguns segundos" nunca
resolve: a cota só volta à meia-noite UTC. O usuário ficava sem ditado e sem saber por quê.

**O que foi feito** no `transcribe.py`:

1. `CotaEsgotada` — exceção própria para "não adianta repetir". `explicar_erro()` devolve a frase dela
   direto, com a **hora local** em que a cota volta.
2. `_cota_esgotada()` classifica o 429 em **dia** (RPD/ASD, `per day`, `daily`), **áudio por hora**
   (ASH) ou **passageiro** (RPM) — lendo o corpo do erro e os cabeçalhos
   `x-ratelimit-remaining-requests` / `x-ratelimit-reset-requests` (formato `2m59.56s`).
3. Cota do dia/hora levanta **na primeira tentativa**: não gasta as 4 nem os 14 s de espera.

**Verificado** com 10 checagens novas no `tools/selftest.py` (`teste_cota_groq`), incluindo o caminho
real de `transcrever()` com cliente falso: **1 tentativa, não 4**. Ruff limpo nos dois arquivos.

## Contador de uso e aba Estatísticas (2.3.1)

**Por quê**: com o teto novo (100 pedidos/dia), "estou perto da cota?" deixou de ser curiosidade e
virou operação. E não dava para responder: o app não guardava nada do uso — e nem podia guardar o que
foi falado, por privacidade.

**O que foi feito** (`src/stt/metricas.py`):

- Uma linha por ditado **que chegou a sair para a API** em `metricas.jsonl`, com
  `t`, `audio_s`, `envios`, `ms`, `modelo`, `resultado`. **Nenhum texto, nenhum áudio.**
  Áudio sem fala (guard de silêncio / VAD) não é enviado e por isso não é contado.
- `envios` conta **cada pedido de verdade**, inclusive as novas tentativas depois de 429/rede — é o
  número que consome a cota, e ele pode ser maior que o número de ditados (`ao_enviar` no `transcrever`).
- `resumo()` soma: hoje (ditados, pedidos, áudio, % da cota), última hora (contra 10 pedidos e 30 min),
  média por dia **com uso**, dia mais pesado, duração e latência médias, e o ritmo de hoje com a hora
  estimada em que o teto de 100 chegaria.
- Leitura tolerante: linha estragada é ignorada (só log de debug), arquivo acima de 2 MB é podado para
  os últimos 180 dias. Medir nunca pode atrapalhar ditar.
- Privacidade preservada: o padrão continua sem guardar texto; o contador é ligado por padrão
  (`salvar_metricas`) porque não guarda conteúdo — e pode ser desligado na aba.

**Na interface**: 5ª aba **Estatísticas** com o resumo, duas barras (pedidos e áudio de hoje contra o
teto), o botão "Atualizar", "Abrir métricas" e o interruptor do contador.

**No terminal** (sem abrir a janela): `python tools/metricas.py`, `--dias 30`, `--json` para planilha.

**Verificado**: 19 checagens novas em `tools/selftest.py` (`teste_metricas`), rodadas aqui com arquivo
sintético — soma do dia, nova tentativa virando 2 pedidos, janela de 7 dias, cota em %, pico, média por
dia com uso, 100 pedidos = 100%, linha estragada ignorada, e a garantia de que o registro tem **só** os
6 campos numéricos. `tools/metricas.py` rodado de verdade contra um arquivo de 267 ditados (saída
conferida). Ruff limpo nos arquivos tocados; `teste_config` continua passando (26 parâmetros, todos
documentados).

**Verificado no Windows em 04/12/2026** — a aba foi aberta de verdade, o desenho foi visto e três
defeitos de texto foram corrigidos: ver a seção *Conferência da aba Estatísticas no Windows* abaixo.

## Conferência da aba Estatísticas no Windows (2.3.1)

**Por quê**: a aba foi escrita num ambiente sem Tk. A lógica estava coberta pelo autoteste, mas o
desenho nunca tinha sido visto por ninguém — e texto errado não aparece em teste de soma.

**Como foi conferido** (no PC, não no container): um script instancia a `JanelaConfig` real, seleciona a
aba, mede cada widget e fotografa a janela em DPI real (`SetProcessDpiAwareness(2)`, senão a foto sai
com a direita cortada por causa da escala).

- Tela de 1920×1080 a **150%** (144 DPI): a janela mede **798×930 px físicos** e cabe na área útil
  (sobram ~15 px embaixo). Em DPI lógico o `_centralizar` chega a pedir `y = -2` quando a tela reporta
  720 px de altura, mas o Windows reposiciona o topo — nada fica cortado.
- Aba Estatísticas: **nada truncado**, as duas barras alinhadas com seus rótulos, o resumo completo e o
  texto de ajuda quebrando linha como esperado.

**Três defeitos de texto que só apareciam olhando** (corrigidos):

| antes | depois | onde |
|---|---|---|
| `Média (1 dias com uso)` | `Média (1 dia com uso)` | `metricas.texto()` — `_prazo()` |
| `2.0 ditados/dia · 0.7 min/dia · 0.7 s` | `2,0 ditados/dia · 0,7 min/dia · 0,7 s` | `metricas.texto()` — `_dec()` |
| `Áudio hoje: 1 de 120 min` (com 40 s) | `Áudio hoje: 40 s de 120 min` | aba Estatísticas |

- `metricas._minutos()` virou **`metricas.duracao()`** (pública) para a aba e o terminal escreverem a
  mesma duração; `_dec()` põe a vírgula decimal; `_prazo()` resolve singular/plural.
- **Verificado**: 3 checagens novas no autoteste (duração por extenso, vírgula decimal, "1 dia com uso"),
  **108 no total**, terminando em TUDO OK; `ruff check src tools` limpo.

**Ressalva honesta**: o desenho foi conferido numa tela e num tema. A sobra de espaço no fim da aba (a
altura da janela é ditada pela aba *Ditado*) e o contraste do texto de ajuda continuam como estavam —
não mexi em estilo para não abrir frente nova.

## Próximos passos — o que falta decidir sobre o fallback

Levantamento feito em 04/12/2026, com os preços e limites conferidos nas fontes de cada provedor:

| Caminho | Cota / custo | Observação |
|---|---|---|
| **Groq Developer** (cartão, sem gasto mínimo) | US$ 0,04/h de áudio no turbo → ~US$ 0,40/mês no uso medido | teto diário deixa de existir na prática; **zero mudança no app** |
| **Cloudflare Workers AI** | 10.000 neurons/dia = **~4 h de áudio/dia grátis**; US$ 0,0005/min depois | mesmo `whisper-large-v3-turbo` que já usamos; precisa de conta + account id + token |
| **Gemini `gemini-3.5-transcribe`** | grátis: 3 RPM / **~25 por dia** (treina nos dados) · pago: US$ 0,003/min ≈ US$ 0,18/h | pago cabe no **crédito de US$ 10/mês do AI Pro** (exige billing com US$ 5 de pré-pago) e não treina nos dados; tem vocabulário customizado e "smart dictation" |
| **Local (faster-whisper)** | sem cota, offline | +250 MB a 1,5 GB no instalador e 1-3 s de latência no CPU |
| ~~OpenCode Go~~ | — | **descartado**: o gateway só faz chat/responses (`/v1/audio/transcriptions` → 404; 37 modelos, nenhum de áudio) |
| ~~Segunda conta Groq~~ | — | limite é **por organização**; multiplicar contas fura ToS |

**Plano combinado**: buildar a 2.3.1 e usar com o contador por ~3 dias. Aí olhar os números:

- pico diário **abaixo de ~70 pedidos** → o Groq sozinho basta; só manter o aviso de cota.
- pico **entre 70 e 90** → Cloudflare como 2º provedor (grátis, mesmo modelo) no gatilho de cota esgotada.
- pico **acima de 90** com frequência → Groq Developer (US$ 0,40/mês) e o fallback vira só rede de segurança.

A cadeia de provedores (com a chave no Cofre e escolha automática quando a cota estoura) **não foi
implementada** — fica para depois dessa medição.

## Release v2.3.1 (04/12/2026)

Publicado no GitHub com tag `v2.3.1`, as notas desta versão (`docs/notas-versao-2.3.1.md`) e os
artefatos do build:

| artefato | tamanho | SHA256 |
|---|---|---|
| `STT-Dictation-Setup-2.3.1.exe` | 27,2 MB | `d3e01591a4964c4fb96f4bf880ac8ba900b393e2675d952a4e28b0c610f85054` |
| `STT-Dictation-portatil-2.3.1.zip` | 37,2 MB | `7614b0f38aad65421ce3eb0c9ff82c9177ebfec2bcb3b9e04472c810fdcea5ab` |
| `dist\STTDictation\STTDictation.exe` | 83 MB (pasta) | `670f9a36e3e6f6fff6fc900be7e172c7a9333a5e16eb351bebe142edd232f96b` |

O `.exe` não é gerado fora do Windows (PyInstaller não cross-compila): a build sai sempre desta
máquina. Depois da build o instalador local foi rodado **de novo**, então o que roda no PC é byte a
byte o que está no release.

## Release v2.3.2 (04/12/2026)

Versão de correção, saiu junto com a preparação para o repositório público.

| artefato | tamanho | SHA256 |
|---|---|---|
| `STT-Dictation-Setup-2.3.2.exe` | 27,2 MB | `16595735b307d0c6cc7e46a6e7d95726c6dd9a166bc8867ddd7563894dbf9911` |
| `STT-Dictation-portatil-2.3.2.zip` | 37,2 MB | `d3abbe7d7b37b4a609b5afee28c1238a8118bb6a2991cc79e49c7439f2470a5b` |
| `dist\STTDictation\STTDictation.exe` | 83 MB (pasta) | `69711b0ef73f86df421c43906964ea8856c136112e0335b87f9d11fca4bed640` |

O que mudou: `CHAVE_ANTIGA` deixou de ser um caminho fixo do autor e virou
`Path.home() / "STTDictation" / "groq_key.txt"` — a importação da chave da v1 passa a funcionar no
perfil de qualquer usuário, e o nome de usuário sai do código-fonte. Detalhes em
`docs/notas-versao-2.3.2.md`. Nada muda na interface.

Nesta mesma leva entraram: `LICENSE` (MIT), `.gitignore` reescrito, seção de segurança no README e o
histórico reescrito (uma identidade só, sem e-mail pessoal).

## Release v2.4.0 (04/12/2026)

| artefato | tamanho | SHA256 |
|---|---|---|
| `STT-Dictation-Setup-2.4.0.exe` | 27,2 MB | `1a8a86ba35127689ef33e3513423c60005275500d26a65b46b7e7295f256f472` |
| `STT-Dictation-portatil-2.4.0.zip` | 37,2 MB | `9bcfe7fcceecd7a2bd1339c12073a34a501114b1146e8b5312ed54f102459203` |
| `dist\STTDictation\STTDictation.exe` | 83 MB (pasta) | `6b96fc33b46dc9c9f7b4c51e0357c398fde0f44433077cefce360dfdbeb626d4` |

Mudança visível: botão **Verificar atualizações** na aba *Sistema* (detalhes em
`docs/notas-versao-2.4.0.md`). Instalado e conferido: o `.exe` que roda no PC é o mesmo do release.

## Release v2.5.0 (04/12/2026)

| artefato | tamanho | SHA256 |
|---|---|---|
| `STT-Dictation-Setup-2.5.0.exe` | 27,2 MB | `0f181f6105b95c36b3d2324e65af181542aaa97dfc8ab818e75cb7957eadfecd` |
| `STT-Dictation-portatil-2.5.0.zip` | 37,2 MB | `e5a93ea7491e16ca807e3d46fe7757ad9a2c218cc7f29a986cfd9e81c0f8067a` |
| `dist\STTDictation\STTDictation.exe` | 83 MB (pasta) | `4fd70a05b479719929b3444d477f8dd23df4d3d152356acde1cbaf0dc11dd4b3` |

Publicado com **SHA256SUMS.txt** como asset (o build já calculava os hashes e eles morriam no console —
agora dá para conferir o download). O `build.ps1` passou a regenerar `build/instalador.iss`, então um
bump de versão não deixa mais o instalador com nome antigo.

## Atalho, microfone e contador somado entre PCs (2.5.0)

Primeira leva do `docs/04-backlog.md`, toda de correção local (sem mexer na arquitetura):

- **Alt+F4 deixou de iniciar ditado** — `hotkeys.modificador_extra()` recusa qualquer modificador que
  não faça parte do atalho (antes, atalho sem modificador considerava "nenhum" como "tudo certo").
- **Trocar o microfone vale na hora** — `Gravador.definir_dispositivo()` fecha o stream e a próxima
  fala já usa o aparelho novo; se a troca chegar no meio de um ditado, ela espera o ditado terminar.
- **`keep_clipboard` fundido em `paste_mode`** — o campo fantasma (existia na config, mandava mais que a
  interface) migra sozinho para `copy_only`.
- **Assistente não liga mais o autostart sozinho**, e o resumo mostra o modo de entrega real.
- **Destino da API fixo** (`base_url` explícito): `GROQ_BASE_URL` no ambiente não redireciona mais áudio
  nem chave.
- **Contador somando PCs** (feature): aba *Estatísticas* → *Somar com outros PCs*, uma pasta comum
  (OneDrive serve). Cada PC grava `metricas-<maquina>.jsonl` e a leitura soma todos, com dedupe de linha
  repetida. Isso importa porque a cota é da **conta**, não da máquina — sem isso a decisão do fallback
  sairia de números pela metade.

**Verificado**: 23 checagens novas (**145 no total**, TUDO OK), `ruff` limpo e a aba conferida na janela
real (campo e botões dentro da largura, nada truncado).

## Revisão de segurança antes de abrir o repositório (04/12/2026)

Auditoria feita com o alvo "vai virar público", não "está funcionando".

**O que foi conferido e está limpo**

- **Segredos**: nenhum no worktree e nenhum nos 28 commits (`gsk_…`, `ghp_…`, `sk-…`,
  `BEGIN … PRIVATE KEY`, `AKIA…` → zero ocorrências). E os arquivos que guardariam segredo
  (`key.bin`, `groq_key.txt`, `config.json`, logs, `historico.txt`) **nunca** entraram no histórico:
  a lista de todo caminho já adicionado no git tem 63 nomes, todos de código/doc/asset.
- **Legado**: `legado/v1/` guarda a v1 com a chave trocada por `gsk_SUA_CHAVE_AQUI`.
- **Código**: sem `eval`, `exec`, `pickle`, `shell=True`, `verify=False`; o único `subprocess` abre o
  Bloco de Notas com caminho montado dentro do app. `config.json` é gravado de forma atômica
  (`mkstemp` no mesmo diretório). O ruff já roda com as regras `S` (bandit) ligadas — e passa.
- **Rede**: só `api.groq.com` por HTTPS, pelo SDK oficial. Sem telemetria, sem checagem automática de
  versão.
- **Logs**: não guardam o texto ditado (só `transcrito: N caracteres`). O relatório de diagnóstico
  mascara a chave (`gsk_abcd…wxyz`).
- **Tamanho**: `.git` de 646 KB, 63 arquivos rastreados, só texto e 5 imagens pequenas.

**Achados que precisam da sua decisão antes de publicar**

| # | achado | risco | opções |
|---|---|---|---|
| 1 | e-mail pessoal (o `@outlook.com` do autor) nos commits iniciais | ficaria público no GitHub para sempre | **feito**: histórico reescrito — 32 commits com uma única identidade (`40041158+guiyamasaki@users.noreply.github.com`); as tags foram recriadas e os dois branches antigos apagados (ainda carregavam o e-mail) |
| 2 | caminho do usuário e nome da máquina nos docs | revela usuário e máquina | **feito**: docs mascarados para `C:\Users\<usuario>` e "PC principal" |
| 3 | não existe `LICENSE` | sem licença, o padrão é "todos os direitos reservados" — ninguém pode usar legalmente | MIT (recomendado) ou outra |
| 4 | nome "Guilherme Yamasaki" no instalador e nos docs | identidade pública — é o autor, provavelmente desejado | manter / trocar por "o autor" |
| 5 | **código**: `app.py` e `selftest.py` apontavam para a pasta da v1 dentro do perfil do autor (caminho absoluto com o nome de usuário) | vazava o usuário **e** o caminho só funcionava na máquina do autor | **feito na 2.3.2**: `Path.home() / "STTDictation" / "groq_key.txt"` |
| 6 | mensagens de commit antigas citavam o caminho do autor e o nome da máquina | só sairia com rewrite | **feito**: mensagens filtradas no rewrite (o termo "DigiAge" ficou — é o exemplo real da feature de vocabulário e aparece em `config.py` e nas notas) |
| 7 | corpos dos releases v2.2.0 (cita "DigiAge") e v2.3.0 ("máquina do Guilherme") | repositório público publica o release também | `gh release edit` — não precisa de rewrite |

**O que já está limpo por construção**

- PNG/ICO sem metadado (nenhum `tEXt`/EXIF embutido — conferido com o Pillow).
- Nenhum e-mail pessoal no código; o único endereço é o `noreply` do GitHub.
- Nenhum IP, host interno, telefone ou CPF (o "telefone" que o scanner achou era a data de um backup:
  `STTDictation-backup-20261017-1322`).
- Nenhum segredo em 63 arquivos e em **todos** os objetos do `.git`; `key.bin`, `groq_key.txt`,
  `config.json`, logs e `historico.txt` nunca foram versionados.

**Feito agora (preparação para o repo público)**

- **`.gitignore` reescrito**: entrou `.ruff_cache/`, `.vscode/`, `.idea/`, `Thumbs.db`, `desktop.ini`,
  `*.lnk`, `build/_portatil/`, `*.exe` / `*.zip` / `*.7z`, `*.pem` / `*.pfx` / `*.p12`, `.env.*`,
  `dados/`, `metricas.jsonl`, `historico.txt`, `config.json`, `config-explicado.md`, `diagnostico.txt`.
  Conferido com `git check-ignore` nos 11 padrões novos — e `git ls-files -i -c --exclude-standard`
  vazio, ou seja, **nada que já estava versionado caiu no ignore**.
- **`.ruff_cache` só era ignorado pelo gitignore global desta máquina** — num clone limpo ele
  apareceria como não rastreado. Agora está no `.gitignore` do repositório.
- **README**: seção *Segurança e privacidade* (para onde vai o áudio, o que fica no disco, área de
  transferência, gancho de teclado, limite do DPAPI, falta de assinatura digital, relato privado);
  caminho do `venv` sem `C:\Users\<usuario>`; contagem de testes corrigida (41 → 108).

**Travas no GitHub (04/12/2026)**

- `main-sem-reescrita`: bloqueia **deletion** e **force-push** (o push normal continua liberado — o
  projeto tem um mantenedor só e exigir PR de si mesmo seria atrito sem ganho).
- `tags-de-release-imutaveis`: tag `v*` não pode ser **movida nem apagada** — é o que impede um token
  comprometido de reapontar um release já publicado.
- **Relato privado de vulnerabilidade** ligado (o README já mandava usar esse canal) e `SECURITY.md`
  no repositório.
- Conferido pela API: `rulesets` devolve os dois com `enforcement: active`; `private-vulnerability-reporting`
  devolve `{"enabled": true}`.

**Fiscal de vazamento (`tools/checar_vazamentos.py`)**

O repositório é público: "não entra nada que possa vazar" virou regra executável, não promessa. O fiscal
varre **os arquivos versionados** (`git ls-files`) atrás de chave de API, chave privada, e-mail pessoal,
caminho com nome de usuário do Windows e CPF. Sai com código 1 se achar algo, e **roda dentro do
autoteste** (`teste_vazamentos`), então uma distração no commit aparece como teste vermelho.

- As regras **não contêm** o nome desta máquina nem do usuário — se contivessem, o fiscal seria o
  vazamento. Ele procura qualquer usuário que não esteja na lista de genéricos (`<usuario>`, `Public`…).
- Exceções explícitas: `@users.noreply.github.com`, `example.com` e o placeholder `gsk_SUA_CHAVE_AQUI`.
- Estado em 04/12/2026: `limpo: 67 arquivos versionados, nada pessoal encontrado`.

**Decisão sobre este arquivo**: `00-STATUS.md` continua **público e versionado**. Tirar do rastreamento
agora não esconderia nada — o arquivo já está no histórico, e reescrever de novo custaria um segundo
`force-push` num repo já público. Em vez de esconder, a regra passou a ser verificável pelo fiscal acima.

**Publicação (04/12/2026)**

- Repositório **público**: https://github.com/guiyamasaki/stt-dictation
- `LICENSE` MIT já reconhecida pelo GitHub (a API devolve `license.spdx_id = MIT`).
- **Secret scanning** e **push protection** ligados; **alertas de vulnerabilidade** (Dependabot) ligados.
- Conferido por fora, **sem token**: `GET /repos/guiyamasaki/stt-dictation/releases/latest` responde
  **200** e devolve a `v2.3.2`. É exatamente o que o botão de verificar versão precisa.
- Ressalva honesta: depois de um `force-push` o GitHub pode manter commits antigos acessíveis por SHA
  por um tempo, até limpar os objetos órfãos. Como o repo era privado até agora, nada do histórico com
  o e-mail pessoal esteve exposto publicamente.

## Pendente — front-end bonito com IA (pedido em 04/12/2026)

**Pedido**: levantar o que está sendo recomendado para usar IA na construção/refino de front-end e
aplicar no app — **depois** de fechar o ponto do repositório público.

**Roteiro para não começar do zero**

- o app é Tk + sv-ttk; decidir se a pesquisa é sobre **melhorar o Tk** (tema, espaçamento, ícones,
  estados) ou sobre **trocar de stack** — e nesse caso pesar Electron/WebView contra consumo de RAM no
  notebook de 16 GB;
- ferramentas a comparar: geração de tela (v0, Lovable, Bolt), design tokens, e fluxo de "gerar 2-3
  variantes e comparar" antes de escolher;
- validação visual automatizada: screenshot + regras objetivas (contraste, truncamento, alinhamento,
  alvo de clique) antes de aceitar qualquer resultado — foi assim que os três textos errados da aba
  Estatísticas apareceram;
- critério de aceite: proposta com 2-3 caminhos, custo e risco, aprovada antes de mexer em qualquer tela.

## Botão de verificar a versão (2.4.0)

**O pedido (04/12/2026)**: um botão que diga se existe versão mais nova no GitHub, sem depender de
lembrar de abrir o site.

**O que travava**: o repositório era privado — a API de releases respondia 404 sem token, e embutir
token no `.exe` está fora de questão. Com o repo público, a API responde **200 sem autenticação**
(conferido), então a **opção A** foi a escolhida: sem repositório espelho, sem gist.

**O que existe agora** (`src/stt/atualizacao.py` + aba *Sistema*): botão **Verificar atualizações** ao
lado de `STT Dictation — versão X.Y.Z`, com três respostas — na mais nova (verde), existe nova (laranja
+ botão **Abrir página do release**) e não deu para checar (cinza, sem drama).

**Decisões**: `urllib` da stdlib (instalador não engorda); **nunca baixa nem instala** nada (só informa
e abre o release — atualização silenciosa num `.exe` sem assinatura seria a pior ideia); falha de rede
nunca aparece como erro no ditado; comparação **numérica** (2.10 > 2.9); tag com sufixo conta como a
versão base.

**O defeito que o teste na tela pegou**: a primeira versão chamava `self.after(0, …)` de dentro da
thread da rede — a janela ficava **presa em "Consultando o GitHub…"** com o resultado já na mão. Tk não
é thread-safe: agora a thread só guarda a resposta e a interface faz o poll (150 ms, teto de ~10 s).

**Verificado**: 14 checagens novas no autoteste (**122 no total**, TUDO OK) e `ruff` limpo; as duas
telas (na mais nova / versão nova) fotografadas com Tk de verdade no Windows.

