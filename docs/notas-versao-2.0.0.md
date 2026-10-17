# STT Dictation 2.0.0

Ditado por voz no Windows: **segure a tecla, fale, solte** — e o texto aparece onde estiver o
cursor, em qualquer programa. Transcrição pelo Whisper através da API da Groq, com a sua própria
chave.

## Como instalar (o jeito recomendado)

1. Baixe o **STT-Dictation-Setup-2.0.0.exe** aqui embaixo.
2. O Windows vai mostrar **"Windows protegeu seu PC"**. É esperado: o programa não tem assinatura
   digital. Clique em **Mais informações → Executar assim mesmo**.
3. Siga o instalador. Ele instala **por usuário**, na sua pasta, e **não pede senha de
   administrador**.
4. Na primeira execução o **assistente** abre sozinho e pede a sua chave da Groq — com o passo a
   passo na própria tela e um botão que abre o site.

## Instalação portátil (sem instalar)

Baixe o **STT-Dictation-portatil-2.0.0.zip**, extraia numa pasta qualquer e rode o
`STTDictation.exe`. Como o arquivo `portatil.txt` vai junto, configuração, chave e histórico ficam
numa pasta `dados` **ao lado do executável**, sem tocar no `%APPDATA%`. Apague o `portatil.txt` se
quiser que ele passe a usar a pasta padrão do Windows.

## O que tem nesta versão

- Bandeja do sistema com estados e menu; tecla configurável (padrão `F4`).
- **Microfone liberado no instante em que você solta a tecla** — em headset Bluetooth isso devolve
  o áudio bom na hora.
- **Bipe próprio** (não o do Windows), discreto e ajustável em volume, tom e duração. O bipe é o
  sinal de "pode falar".
- **Guard de silêncio**: áudio sem fala não é enviado — evita o Whisper inventar frases do nada.
- **Chave da API cifrada no Cofre do Windows** (DPAPI). Nunca em arquivo de texto; nem outro
  usuário da mesma máquina consegue ler.
- **Janela de configurações** com 4 abas (Ditado · Áudio · Chave da API · Sistema), troca de tecla
  por captura, teste de bipe, teste de chave e escolha do microfone.
- **Assistente de primeira execução** em 4 passos, pensado para quem nunca viu o programa.
- **Aparência** automática (acompanha o Windows), escura ou clara — com troca imediata.
- 19 parâmetros documentados; guia técnico gerado do próprio código.
- Autostart pela chave do usuário (sem admin), instância única e log rotativo.
- **O log não guarda o que você dita** — só o tamanho do texto. O conteúdo só vai para o histórico
  se você ligar a opção.

## Verificação

| Arquivo | SHA256 |
|---|---|
| `STT-Dictation-Setup-2.0.0.exe` | `7608e17fa1b9de8b196ef6df6b308f5d9b0dd2d5411e425c9eccaf15bb4a60d0` |
| `STT-Dictation-portatil-2.0.0.zip` | `feeaa94d1ecfed51609831ea646718c7159afa72daa44c38bf8221556505e5b5` |

Testado nesta versão, com execução real:

- instalação e desinstalação pelo instalador;
- app **instalado** ditando (gravou, barrou o silêncio e liberou o microfone);
- pacote **portátil** rodando de outra pasta e gravando os dados na própria pasta `dados`;
- 37 checagens automáticas do projeto (`tools/selftest.py`).

## Limitações conhecidas

- O **anti-cheat** de alguns jogos pode bloquear o gancho global de teclado.
- Jogo em **tela cheia exclusiva** pode engolir o `Ctrl+V` — use o modo "só copiar".
- Programas abertos **como administrador** recusam texto vindo de um app não elevado.
- O aviso do **SmartScreen** na primeira execução (resolvido só com certificado de assinatura).
- Precisa de **internet** para transcrever.

## Se você tem a versão antiga (a do .zip original)

O instalador **procura a instalação antiga e avisa** onde ela está — inclusive se houver um
`groq_key.txt` com a chave em texto puro ali dentro. Ele **não apaga nada**: quem decide é você.

Depois de confirmar que a versão nova está funcionando, apague a pasta antiga. E, de preferência,
**gere uma chave nova no console da Groq e invalide a antiga** — a chave nova vai para o Cofre do
Windows, cifrada.
