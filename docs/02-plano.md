# 02 — Plano: como chegar lá

> Etapa **2 de 4** (documento → plano → código → produção) · versão 0.1 · 17/10/2026
> Depende de: `01-documentacao.md` (**concluído**, nome definido: **STT Dictation**)
> Estado: **para revisão do autor**. Nada de código antes do aval.

---

## 1. Resumo

O protótipo já funciona e está em uso. O plano não é "construir do zero": é
**renomear, completar o que falta, empacotar e distribuir** — na ordem certa e com
critério de aceite em cada passo.

São **7 entregas** (E1 a E7). Cada uma é pequena, testável e reversível.

---

## 2. Decisões que este plano assume

Confirmadas pelo Guilherme:

| | Decisão |
|---|---|
| Q1 | Nome do produto: **STT Dictation** |
| Q2 | Interface **só em português** |
| Q3 | Aceitar o aviso do SmartScreen (sem certificado por enquanto) |
| Q5 | O instalador **só avisa** sobre a pasta antiga da v1; quem apaga é o Guilherme |

Recomendações técnicas que eu assumo salvo objeção (marque se discordar):

| | Recomendação | Por quê |
|---|---|---|
| Q4 | Modelo padrão **turbo**, com large-v3 disponível na interface | 0,8 s de resposta medido × mais barato; o large-v3 é melhor só em áudio difícil |
| Q6 | Instalar em `%LOCALAPPDATA%\Programs\STT Dictation` | **sem senha de administrador** — instalação mais simples e menos atrito para quem recebe |
| Q7 | Sim, atalho `Ctrl+Alt+D` para abrir as Configurações | barato de fazer, evita caçar o ícone na bandeja |
| Q8 | Sem modo demonstração | pouco uso; o assistente já explica como obter a chave |

---

## 3. Arquitetura final

### 3.1 Onde cada coisa passa a morar

| | Hoje | Depois do plano |
|---|---|---|
| Projeto | `C:\Users\<usuario>\stt-dictation` | **igual** (a renomeação foi desfeita — ver E1) |
| Pacote Python | `src/stt/` | **igual** |
| Dados do usuário | `%APPDATA%\STTDictation\` | **igual** |
| Instalação (release) | — | `%LOCALAPPDATA%\Programs\STTDictation\` |
| Iniciar com o Windows | chave Run `STTDictation` | **igual** |
| Trava de instância única | `STTDictation_instancia_unica` | **igual** |
| Atalho | `STT Dictation.lnk` | **igual** |
| Instalador | — | `STTDictation-Setup-2.0.0.exe` |
| Portátil | — | `STTDictation-portatil-2.0.0.zip` |
| Repositório | pasta local sem git configurado | repo privado `stt-dictation` no GitHub |
| v1 (antiga) | `C:\Users\<usuario>\STTDictation` | **intocada** — só será apagada quando o Guilherme mandar |

### 3.2 Módulos (o que já existe e o que falta)

| Módulo | Estado | Responsabilidade |
|---|---|---|
| `paths.py` | ✅ existe | onde ficam config, chave, log, histórico |
| `config.py` | ✅ existe | parâmetros com documentação embutida |
| `config_doc.py` | ✅ existe | gera o guia dos parâmetros (agora também dentro da interface) |
| `secrets_store.py` | ✅ existe | chave cifrada no Cofre do Windows (DPAPI) |
| `logging_setup.py` | ✅ existe | log rotativo com milissegundos |
| `audio.py` | ✅ existe | microfone, stream quente, pre-roll, bipe próprio |
| `transcribe.py` | ✅ existe | Groq/Whisper com repetição e cancelamento |
| `inject.py` | ✅ existe | colar/copiar/colar+Enter |
| `hotkeys.py` | ✅ existe | gancho global, pausa, troca de tecla |
| `tray.py` | ✅ existe | ícone, estados e menu |
| `single_instance.py` | ✅ existe | mutex |
| `autostart.py` | ✅ existe | chave Run sincronizada com a config |
| `history.py` | ✅ existe | histórico opcional |
| `app.py` | 🟡 parcial | orquestração e diagnóstico; **falta** virar a thread principal do Tk |
| `ui/janela_config.py` | 🟡 protótipo | janela de configurações — precisa ser **testada a fundo** |
| `ui/assistente.py` | ❌ falta | assistente de primeira execução (3 passos, ilustrado) |
| `ui/estilo.py` | ❌ falta | tema, cores, fontes, textos de ajuda num lugar só |
| `build/dita.spec` | ❌ falta | receita do PyInstaller (com as 6 DLLs do Anaconda) |
| `build/build.ps1` | ❌ falta | compila o `.exe` e monta o portátil |
| `build/instalador.iss` | ❌ falta | receita do Inno Setup |
| `docs/` | 🟡 em andamento | este documento e os anteriores |
| `tests/` | 🟡 parcial | `tools/selftest.py` (37 checagens) — vira `tests/` de verdade |

### 3.3 Desenho de threads (importante e não óbvio)

O tkinter só aceita ser tocado **na thread principal**. A bandeja roda em outra.
O desenho final:

```
thread principal  → mainloop do Tk (janela escondida) + leitura de uma fila
thread da bandeja → ícone e menu; pede coisas colocando na fila
thread de áudio   → dona do stream do microfone
thread de trabalho→ transcrição e colagem (uma por ditado)
gancho de teclado → callback do próprio driver (thread da lib)
```

Regra: **nunca** abrir janela direto do menu da bandeja — sempre enfileirar.
Isso já está implementado no protótipo; entra na entrega E2 para ser testado.

---

## 4. E1 — Renomeação: executada e revertida (encerrada, nada a fazer)

Esta entrega existia para renomear o app para **Dita**. A renomeação foi feita e verificada por
completo, e depois **desfeita a pedido do autor** — o nome do produto continua
**STT Dictation**. A entrega está **encerrada e não entra na ordem de execução**.

O que ela deixou de bom, e que o resto do plano vai usar:

- **A migração de dados funciona e a chave cifrada sobrevive à troca de pasta.** O Cofre do
  Windows amarra o segredo ao *usuário*, não ao caminho do arquivo. Verificado na prática.
  É exatamente o mecanismo que a **E5/E6** vai usar para importar a chave em texto puro da v1
  no notebook para o Cofre.
- **O jeito seguro de mexer em nomes e caminhos**: lista fechada de edições, nunca substituição
  cega de texto — a v1 no disco também se chama `STTDictation` e seria corrompida por um
  `sed` ingênuo.
- Ida e volta verificadas com `tools/selftest.py` dando **37/37 OK** nas duas pontas.

---

## 5. E2 — Interface completa

**Entregável:** a janela de Configurações funcionando de ponta a ponta + o assistente de
primeira execução.

| Item | Detalhe |
|---|---|
| Ligar a janela ao app | bandeja pede pela fila; Tk na thread principal (já esboçado) |
| Testar os 4 cantos | STT Dictationdo · Áudio · Chave da API · Sistema — cada campo salvando e refletindo na config |
| Trocar tecla de verdade | botão desliga os atalhos, captura a tecla apertada, liga de volta |
| Testar bipe e testar chave | feedback na própria janela |
| Trocar a chave | janela com campo mascarado, salva no Cofre e testa na hora |
| Assistente de 1ª execução | 3 telas: boas-vindas → colar a chave (com link e o passo a passo) → escolher a tecla e testar. Abre sozinho quando não há chave |
| Guia dentro do app | aba Sistema já mostra os parâmetros; o arquivo `.md` deixa de ser necessário |
| Textos de ajuda | revisar tudo em português claro, sem jargão |

**Critério de aceite:** percorrer o assistente numa conta nova, sem chave, e terminar ditando —
sem abrir nenhum arquivo manualmente.

---

## 6. E3 — Robustez e ajustes que a documentação apontou

- **Testar em jogo com anti-cheat** (o PC principal tem Roblox; Kingdom Come não usa anti-cheat
  agressivo) e registrar o resultado como limitação ou como funcionando.
- **Testar em tela cheia** e garantir que o modo "só copiar" seja a saída documentada.
- **Mensagens de erro amigáveis**: sem microfone, sem internet, chave recusada, limite de
  requisições — cada caso com uma frase clara em português no lugar de exceção no log.
- **Tolerância a microfone ausente**: abrir o app sem headset não pode travar o app.
- **Fila de ditados**: hoje um ditado por vez; garantir que apertar a tecla no meio de uma
  transcrição não embaralhe nada (ignora e avisa no ícone).
- **Reduzir o tamanho do pacote** se possível (excluir o que não é usado; meta: abaixo de 60 MB).

---

## 7. E4 — Empacotamento

**Entregável:** `build/build.ps1` que gera o `.exe` sempre igual, sem passo manual.

Receita já validada no protótipo:

```
PyInstaller --windowed --name STT Dictation --icon assets/icone.ico --paths src
            --add-data "assets;assets" --collect-data sv_ttk
            --add-binary "<anaconda>\Library\bin\ffi.dll;."
            --add-binary "<anaconda>\Library\bin\ffi-8.dll;."
            --add-binary "<anaconda>\Library\bin\tcl86t.dll;."
            --add-binary "<anaconda>\Library\bin\tk86t.dll;."
            --add-binary "<anaconda>\Library\bin\libssl-3-x64.dll;."
            --add-binary "<anaconda>\Library\bin\libcrypto-3-x64.dll;."
            run.py
```

- **Tamanho medido: 74 MB** (versão em pasta). Com as exclusões do E3, meta de 60 MB.
- Saídas: `STT Dictation\` (pasta, para o instalador) e `STTDictation-portatil-2.0.0.zip`.
- **Alternativa em estudo:** compilar com um Python do python.org em vez do Anaconda
  (elimina a lista de DLLs, mas exige instalar outro Python). *Decidir com o resultado do E3.*
- Depois de cada build: rodar `STT Dictation.exe --diagnostico` e conferir que tudo está OK.

**Critério de aceite:** build limpo em máquina que nunca compilou o projeto, `.exe` rodando
com `--diagnostico` todo verde.

---

## 8. E5 — Instalador

**Entregável:** `STTDictation-Setup-2.0.0.exe` (Inno Setup 6 ou 7, disponível no winget).

| Item | Decisão |
|---|---|
| Instalação | por usuário: `%LOCALAPPDATA%\Programs\STT Dictation`, **sem pedir senha de administrador** |
| Identidade | `AppId` fixo → rodar o instalador de novo é **atualização**, nunca duplica |
| Atalhos | Área de Trabalho (opcional) e menu Iniciar |
| Iniciar com o Windows | fica a cargo do app (chave Run), não do instalador |
| Desinstalador | remove programa, atalhos e a chave Run; pergunta sobre os dados |
| **Aviso sobre a v1** | procura atalhos antigos ("STT Dictation") na Área de Trabalho e na Inicialização, descobre a pasta antiga e **mostra numa tela** o caminho e o aviso da chave em texto puro — **sem apagar nada** (decisão Q5) |
| Ao terminar | oferece abrir o STT Dictation |

**Critério de aceite:** instalar numa máquina limpa, usar, desinstalar e não sobrar nada solto;
rodar o instalador duas vezes e continuar uma única instalação.

---

## 9. E6 — Teste em máquina limpa (o notebook)

É a prova de fogo: é lá que está a v1 antiga.

1. Rodar `STT Dictation.exe --diagnostico` antes de tudo e **me mandar a saída** (vejo o que tem lá).
2. Instalar o `STTDictation-Setup`. Conferir a tela de aviso sobre a v1.
3. Configurar a chave pelo assistente (a mesma conta da Groq pode ser usada).
4. Testar: ditado, cancelar com Esc, trocar a tecla, trocar o microfone, modo "só copiar".
5. Remover os atalhos antigos e apagar a pasta antiga à mão.
6. Reiniciar o Windows e confirmar que sobe só o STT Dictation.

**Critério de aceite:** o notebook fica funcionando, com **uma única** instalação, e o
`Ctrl+Shift+Q` encerra.

---

## 10. E7 — Repositório privado (git)

1. Configurar identidade do git nesta máquina (nome e e-mail — **você me diz quais**).
2. `git init` no projeto, com `.gitignore` (já pronto) que **nunca** versiona chave nem config.
3. Primeiro commit com: código, docs, testes, receitas de build.
4. Publicar no teu GitHub privado (precisa da tua conta: autenticação pelo `gh` ou token).
5. `README.md` com: o que é, como compilar, como rodar os testes, onde ficam os dados.
6. Versionamento: `2.0.0` na primeira publicação; `CHANGELOG.md` a partir daí.
7. Opcional depois: compilar automaticamente a cada envio de código.

**Critério de aceite:** repositório privado no ar, clonável, sem nenhum segredo no histórico.

---

## 11. Riscos e como cada um é tratado

| Risco | Impacto | Tratamento |
|---|---|---|
| Anti-cheat bloquear o gancho de teclado | alto no uso em jogo | testar no E3 e **documentar como limitação**; o modo "só copiar" é a saída |
| Tela cheia exclusiva engolir o `Ctrl+V` | médio | documentado + modo "só copiar" |
| Perder a config/chave na renomeação | alto | backup automático antes de migrar (E1) |
| Build quebrar em outra máquina | médio | `build.ps1` com as 6 DLLs fixas (já provado); alternativa: Python do python.org |
| 74 MB parecer pesado | baixo | exclusões no E3; o portátil é `.zip` |
| SmartScreen assustar quem instala | médio | instrução com print no LEIA-ME |
| Whiper errar nomes próprios | baixo | campo de contexto (já provado que melhora) |
| Chave da v1 em texto puro no notebook | **alto (segurança)** | o instalador **avisa e mostra o caminho**; a chave é importada pro Cofre no primeiro uso; o Guilherme apaga e, de preferência, **rotaciona a chave** na Groq |
| Custo da API surpreender | baixo | modelo turbo por padrão; o nível grátis é generoso |

---

## 12. Testes

**Automáticos** (`tools/selftest.py`, hoje 37 checagens):
config · documentação dos parâmetros · cofre/DPAPI · chave viva · microfones · teclas ·
histórico · instância única entre processos · geração do guia · transcrição real

**Manuais** (checklist de 12 itens, repetido a cada entrega):
1. F4 dita e cola · 2. sem Enter por padrão · 3. Esc cancela · 4. áudio volta bom ao soltar ·
5. bipe na medida · 6. trocar a tecla pela interface · 7. mic fechado no tempo (log) ·
8. sem internet → aviso claro · 9. chave inválida → aviso claro · 10. modo "só copiar" ·
11. iniciar com o Windows · 12. instância única (abrir duas vezes)

**De máquina limpa:** no notebook, no E6.

---

## 13. Ordem de execução e tamanho de cada entrega

| # | Entrega | Tamanho | Depende de |
|---|---|---|---|
| ~~E1~~ | ~~Renomeação + migração~~ | — | **encerrada** (feita e revertida) |
| E2 | Interface completa + assistente | grande | — |
| E3 | Robustez + redução de tamanho | médio | E2 |
| E4 | Empacotamento automático | médio | E1 |
| E5 | Instalador | médio | E4 |
| E6 | Teste em máquina limpa | pequeno | E5 |
| E7 | Repositório privado | pequeno | E1 (pode ser feito a qualquer momento) |

Sugestão de ordem: **E2 → E3 → E4 → E5 → E6**, com o **E7** encaixado cedo
(ter o repositório cedo ajuda a não perder histórico de mudanças).

---

## 14. O que NÃO entra nesta versão

Modo "tocar para ligar/desligar" · tradução · atualização automática · assinatura digital ·
macOS/Linux · perfis múltiplos · inserir texto sem área de transferência · inglês na interface.

---

## 15. Definição de pronto (do projeto inteiro)

- Instalador e portátil publicados, com versão.
- Assistente de primeira execução funcionando numa conta sem nada configurado.
- 37 checagens automáticas passando + os 12 itens manuais conferidos.
- Notebook rodando só o STT Dictation, sem vestígio da v1.
- Repositório privado com código, docs e receitas de build.
- Limitações conhecidas escritas no LEIA-ME, sem promessa quebrada.

---

## Próximo passo

Plano aprovado e em execução. **E1 está encerrada** (renomeação feita e revertida — o nome
continua STT Dictation). A próxima entrega é a **E2 — interface completa e assistente de primeira
execução**.
