# 01 — Documento: o que é o produto

> Etapa **1 de 4** (documento → plano → código → produção) · versão 0.1 · 17/10/2026
> Estado: **para revisão do Guilherme**. Nada aqui vira código antes da tua aprovação.

---

## 1. Em uma frase

Um ditado por voz para Windows: você **segura uma tecla, fala, solta** — e o texto aparece
onde o cursor estiver, em qualquer programa.

## 2. Por que ele existe (e o que ele copia)

É um clone funcional do **Wispr Flow** / **Handy**, com duas diferenças deliberadas:

| | Wispr Flow / Handy | Este app |
|---|---|---|
| Custo | assinatura mensal / modelo local pesado | API da Groq com **sua própria chave** (centavos por hora de fala, com nível grátis) |
| Microfone | costuma manter aberto | **fecha na hora** que você solta a tecla |
| Chave | do serviço | **sua**, cifrada no Cofre do Windows |

## 3. Para quem

- **Primário:** Guilherme — PCGAMER (headset Bluetooth QCY H3) e notebook.
- **Secundário:** pessoas leigas, que vão receber um `.exe` e precisar de um passo a passo.
  Isso cria o requisito de **assistente de primeira execução ilustrado**.

## 4. Como o usuário usa (fluxo real, passo a passo)

1. Aperta e **segura** a tecla (padrão: `F4`).
2. Ouve um **bipe discreto** — significa "o microfone está captando, pode falar".
3. Fala.
4. **Solta** a tecla.
5. O microfone fecha **na hora**, o áudio do PC volta ao normal, e cerca de 1 s depois o texto aparece no cursor.

Atalhos de apoio: `Esc` durante a fala cancela e descarta; `Ctrl+Shift+Q` encerra o app.
O ícone na bandeja mostra o estado (pronto / gravando / transcrevendo / erro).

**Por que o bipe existe:** headset Bluetooth leva de 0,3 a 1 s para abrir o microfone (o fone sai
do modo "música" e entra no modo "telefone"). Sem o bipe, você começaria a falar antes de o
microfone estar pronto e perderia as primeiras palavras.

**Por que o microfone fecha na hora:** enquanto o microfone está aberto, **todo** o áudio do PC
sai em qualidade de chamada. Fechando imediatamente, o áudio bom volta na hora. O custo é que
cada ditado novo paga a abertura de novo — e é justamente aí que o bipe resolve.

## 5. Requisitos funcionais

| ID | Requisito | Como sabemos que funciona |
|---|---|---|
| RF-01 | Tecla configurável (qualquer tecla ou combinação), trocada pela interface | apertar a tecla nova na janela e ela aparecer salva |
| RF-02 | Bipe discreto e ajustável (volume, tom, duração), podendo ser desligado | botão "Testar bipe" e valor salvo na config |
| RF-03 | Microfone liberado em menos de 0,3 s depois de soltar a tecla | medição no log |
| RF-04 | Transcrição via Groq/Whisper, com repetição automática em falha de rede e respeito ao limite de requisições | teste automatizado de transcrição |
| RF-05 | Colar o texto onde está o cursor, em 3 modos: só colar · colar e enviar · só copiar | teste real em um editor |
| RF-06 | **Não** apertar Enter por padrão | decisão tomada pelo usuário |
| RF-07 | `Esc` durante a fala cancela e descarta | log "cancelado" |
| RF-08 | Instância única (duas cópias = texto duplicado) | teste automatizado entre processos |
| RF-09 | Chave por pessoa, guardada **cifrada** (Cofre/DPAPI), nunca em texto puro | arquivo no disco não contém a chave legível |
| RF-10 | Janela de Configurações com **todos** os parâmetros | guia gerado do próprio código |
| RF-11 | Assistente de primeira execução (bem-vindo → chave com link e teste → tecla) | percurso completo numa máquina limpa |
| RF-12 | Botões de testar a chave e de testar o bipe | clicar e ver resposta |
| RF-13 | Escolher o microfone numa lista | lista preenchida com os dispositivos do Windows |
| RF-14 | Campo de contexto para nomes próprios e jargões | comparar transcrição com e sem o campo |
| RF-15 | Histórico dos ditados, **desligado** por padrão | arquivo só existe após ligar |
| RF-16 | Iniciar com o Windows, ligável pela interface | chave Run criada/removida e sincronizada no boot |
| RF-17 | Diagnóstico do ambiente (bibliotecas, microfones, chave) | relatório em arquivo |
| RF-18 | Log rotativo, acessível pelo menu | arquivo girando em 1 MB × 3 |
| RF-19 | Migração da v1: importar a chave em texto puro e limpar os vestígios | rodar numa máquina com a v1 instalada |

## 6. Requisitos não funcionais

| ID | Requisito |
|---|---|
| RNF-01 | **Sem administrador**: instalação por usuário, sem UAC |
| RNF-02 | **Privacidade**: o áudio só sai da máquina no momento do ditado; nada é guardado por padrão; a chave nunca fica legível em disco |
| RNF-03 | **Rapidez**: uma frase típica vira texto em até ~2 s |
| RNF-04 | **Não atrapalhar jogos**: a tecla continua chegando no jogo (não é bloqueada/suprimida) |
| RNF-05 | **Funcionar em headset Bluetooth**, mesmo com a troca de perfil |
| RNF-06 | **Instalação simples**: um instalador `.exe` e uma versão portátil `.zip` |
| RNF-07 | **Robustez**: queda de rede não derruba o app; config inválida volta ao padrão em vez de quebrar |
| RNF-08 | **Tudo em português** (ver pergunta Q2) |
| RNF-09 | **Falha visível**: erro de transcrição, chave recusada, queda de rede ou microfone ausente vira **notificação na bandeja**, com frase pronta — não só a cor do ícone |
| RNF-10 | **Legível em tela de alta resolução**: o app se declara ciente do DPI por monitor **antes** de abrir qualquer janela, e ajusta as fontes ao DPI real (senão o notebook mostra tudo borrado) |
| RNF-11 | **Diagnóstico à mão**: o usuário consegue testar o microfone dentro da janela, vendo o nível de captação, sem precisar ditar para descobrir que o microfone está errado |

## 7. Restrições e limitações que precisam ficar registradas

Ser honesto aqui evita promessa quebrada depois:

1. **Anti-cheat em jogos** (Vanguard, Easy Anti-Cheat e afins) pode bloquear os ganchos globais de
   teclado. Nesses jogos o app pode simplesmente não capturar a tecla. *A testar.*
2. **Jogo em tela cheia exclusiva** pode engolir o `Ctrl+V`: o texto pode não aparecer onde você
   queria. Saída: usar o modo "só copiar".
3. **Sem certificado de assinatura digital**, o Windows mostra "Windows protegeu seu PC" na
   primeira execução. Isso **não tem como eliminar** sem certificado (ver Q3).
4. **Headset Bluetooth**: a troca de perfil é física; o app fecha na hora, mas quem devolve o áudio
   bom é o Windows/Bluetooth, e isso leva alguns instantes.
5. **Programas elevados** (rodando como administrador) costumam recusar o `Ctrl+V` sintético de um
   app que não está elevado. Solução: o modo "só copiar".
6. **Precisa de internet** para transcrever. Não existe modo offline sem baixar um modelo pesado —
   fora do escopo.
7. **O microfone de headset Bluetooth pode travar sozinho, sem afetar o áudio de saída.** São
   caminhos separados no Bluetooth (saída = A2DP, microfone = Hands-Free): o headset continua
   tocando música normalmente e, ao mesmo tempo, entrega silêncio absoluto no microfone. O app
   detecta (silêncio digital, muito abaixo do ruído natural da sala) e avisa o que fazer:
   desligar e ligar o headset. Nenhum software do lado do PC destrava isso — é o aparelho.

## 8. Decisões já tomadas (e o porquê)

| Decisão | Porquê |
|---|---|
| Segurar a tecla para falar | é o gesto do Wispr Flow; evita gravação acidental |
| Enter **desligado** por padrão | o usuário quer revisar o texto antes de enviar |
| Microfone fecha na hora (`warm_seconds = 0`) | headset Bluetooth cai para áudio ruim com o mic aberto |
| Bipe próprio em vez do bipe do Windows | o do sistema não tem controle de volume e é estridente |
| Chave no Cofre do Windows (DPAPI) | cifra por usuário/máquina, sem senha extra, sem pywin32 |
| Cada pessoa usa a própria chave | a conta e o custo são de cada um |
| Instalador Inno Setup **e** portátil `.zip` | instalador para leigos; portátil para quem não quer instalar |
| Todos os parâmetros em `config.json` com documentação no código | um lugar só, impossível ficar desatualizado |
| Interface gráfica com tudo dentro (até o guia) | nada de arquivos soltos para o usuário se perder |
| Verificação automática (37 checagens) | mudar uma coisa sem quebrar outra |

## 9. Fora de escopo (por agora)

STT Dictationdo em dois idiomas ao mesmo tempo · tradução automática · modo "tocar para ligar/desligar"
(a estrutura já permite adicionar) · atualização automática · assinatura digital ·
macOS/Linux · múltiplos perfis de configuração · inserir texto sem área de transferência.

## 10. Decisões que faltam (perguntas abertas)

| ID | Pergunta | Situação |
|---|---|---|
| Q1 | **Nome do produto** | ✅ **decidido: "STT Dictation"** — chegou a ser renomeado para "Dita" e a decisão foi desfeita: o nome descritivo ficou melhor. Vale para a pasta do projeto, o atalho, o instalador, o repositório, o título da janela e a pasta de dados |
| Q2 | Idioma da interface | ✅ **decidido: só português** (para o Guilherme e pessoas próximas) |
| Q3 | Assinatura digital | ✅ **decidido: aceitar o aviso do SmartScreen** por enquanto; revisitar se um dia for distribuir de verdade |
| Q4 | Modelo **turbo** como padrão, com opção de trocar para o large-v3 | 🟡 recomendação técnica: **sim** (mais rápido e mais barato); confirmar no plano |
| Q5 | O que o instalador faz com a pasta antiga da v1 | ✅ **decidido: só avisa e mostra o caminho** — o Guilherme apaga na mão (nada de apagar arquivo dele sem pedir) |
| Q6 | Onde instalar | 🟡 recomendação técnica: `%LOCALAPPDATA%\Programs` (por usuário, **sem senha de administrador**); confirmar no plano |
| Q7 | Atalho de teclado só para abrir as Configurações | ⚪ pendente — conveniência, decide-se no plano |
| Q8 | Modo demonstração para quem não tem chave da Groq | 🟡 recomendação técnica: **não** (esforço extra, pouco uso); confirmar no plano |

## 11. Glossário rápido

- **Whisper** — o modelo de transcrição da OpenAI; aqui rodamos ele através do serviço da Groq.
- **Groq** — serviço que serve o Whisper muito rápido; exige uma chave pessoal (começa com `gsk_`).
- **Cofre do Windows / DPAPI** — proteção do próprio Windows que cifra um dado com a tua conta.
  Só quem está logado como você (naquela máquina) consegue decifrar.
- **A2DP / HFP** — os dois modos de um fone Bluetooth: `A2DP` = música, qualidade boa;
  `HFP` = telefone, qualidade ruim, e é o que permite usar o microfone.
- **Gancho global de teclado** — o app é avisado de toda tecla do sistema, em qualquer programa.
- **PyInstaller** — transforma o projeto Python em `.exe`.
- **Inno Setup** — cria o instalador `.exe` (com atalhos, desinstalador e tudo).
- **SmartScreen** — o aviso do Windows para programas sem assinatura digital.

---

## Próximo passo (etapa 2 — plano)

Depois da tua revisão deste documento, escrevo o **plano**: arquitetura final, ordem de execução,
o que é reaproveitado do protótipo, riscos, testes e critérios de aceite de cada entrega.
Só depois disso voltamos a mexer em código.
