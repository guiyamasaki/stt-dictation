# STT Dictation 2.2.0 — nomes próprios e jargões

Esta versão existe por um motivo específico: o app escrevia **"Dira"** quando você falava *Jira*, e
**"de Giaji"** quando falava *DigiAge*. Agora tem dois campos na aba **Ditado** para resolver isso, e
eles funcionam de formas diferentes — vale entender os dois.

## Campo 1 — "Nomes próprios e jargões" (vocabulário)

É uma lista de palavras-chave que vai junto com o áudio para o Whisper, como dica de contexto.

```
DigiAge, Jira, lançamento de horas, sprint, issue, backlog, deploy, reunião DigiAge
```

**O que esperar:** ele acerta bem nomes de empresa, produto e jargão (no teste que eu fiz, *DigiAge*
passou a sair certo nas duas vezes). Mas é uma **tendência**, não uma garantia: o *Jira* continuou
saindo *Dira* mesmo com a lista.

Limite: o modelo aceita ~224 tokens de contexto, então **lista de palavras-chave, não texto corrido**.
Lista curta funciona melhor que lista gigante.

## Campo 2 — "Correções" (novo, e é regra)

Aqui você escreve **regras**, uma por linha, no formato `errado = certo`:

```
# Linha com # na frente fica DESLIGADA (é anotação)
Dira = Jira
DGG = DigiAge
de Giaji = DigiAge
DGiaji = DigiAge
Digi Age = DigiAge
```

O que acontece com o texto depois de transcrever: ele passa por essas regras **antes** de ser colado.
Como é regra, o resultado é **sempre igual** — não depende do humor do modelo.

Detalhes que evitam surpresa:

- **Casa a palavra inteira.** Se você escrever `Gira = Jira`, ele **não** vai estragar "gira-gira",
  "girou" nem "a roda gira" — só a palavra exata.
- **Não liga para maiúsculas:** `DIRA`, `dira` e `Dira` viram `Jira`.
- **Aceita duas palavras juntas:** `de Giaji = DigiAge`.
- **Regras mais longas mandam primeiro**, para `de Giaji` vencer `Giaji` quando as duas existirem.
- **`#` no começo da linha** é comentário — e serve para deixar uma regra **desligada** sem apagar.
- Linha sem `=` é ignorada sem reclamar.

### ⚠️ O cuidado que vale a pena entender

Palavra inteira **não** é a mesma coisa que "sem risco". Uma regra como `Gira = Jira` tem um efeito
colateral real: *"a rodinha **gira** e o **gira-gira** girou"* vira *"a rodinha **Jira** e o
**Jira-Jira** girou"*. O app faz exatamente o que você mandou — ele não sabe distinguir a ferramenta
do verbo.

Foi o que aconteceu enquanto eu montava o seu exemplo: **eu tinha deixado `Gira = Jira` ligada por
engano** e o teste com fala normal pegou. Agora ela está no seu arquivo **comentada**, pronta para
ligar se o `Gira` da ferramenta aparecer mais que o verbo no seu dia a dia.

Regra prática: **só crie regra para palavra que não existe em português normal.** `Dira`, `DGiaji`,
`de Giaji` são seguros — nada mais no idioma se escreve assim. `Gira`, `gira` e `Dira`... bem, `Dira`
também é um verbo ("dira" = dirá, do verbo dizer, em certas conjugações) — mas é raro o bastante para
valer a pena.

**Privacidade:** essa lista pode ter nome de cliente. Ela fica na sua configuração e **nunca vai para
o log** — o log registra só "apliquei 2 correções", jamais o texto ou as palavras.

## O que eu medi antes de decidir (não é palpite)

Gerei um áudio com a voz do Windows dizendo *"...lancei as horas no Jira e o cliente DigiAge já
aprovou..."* e mandei para a Groq três vezes:

| | o que voltou |
|---|---|
| falado | "...lancei as horas no **Jira** e o cliente **DigiAge** já aprovou... uma **issue** nova no **Jira** para o pessoal da **DigiAge**" |
| **sem** vocabulário | "...no **Dira** e o cliente **de Giaji** já aprovou... uma **Ixo** nova no **Dira** para o pessoal da **DGiaji**" |
| **com** vocabulário | "...no **Dira** e o cliente **DigiAge** já aprovou... uma **issue** nova no **Dira** para o pessoal da **DigiAge**" |

Foi esse resultado que definiu o desenho: **vocabulário sozinho não bastava**. Daí as duas camadas —
o vocabulário melhora a chance, as correções garantem o resultado.

Se você tem uma versão anterior instalada, a sua configuração é preservada. Este instalador
**acrescenta** um exemplo de vocabulário e de correções voltado para DigiAge/Jira — ajuste e apague
o que não usar.

## Verificação

| Arquivo | SHA256 |
|---|---|
| `STT-Dictation-Setup-2.2.0.exe` | `d6a71e041a84eb8575ce03ed1199fa90b32387340ceae3c389dfa8d6cc0c87bf` |
| `STT-Dictation-portatil-2.2.0.zip` | `5573bd422cd3f6fcfc8d8a25c056f22fc93e3547f9362e82cdaf5b4d9a30bd2a` |

Testado nesta versão, com execução real:

- autoteste do projeto com **8 checagens novas** das correções, incluindo a que garante que
  "gira-gira"/"girou" **não** são tocados — resultado: `TUDO OK`;
- `ruff check src tools` → `All checks passed!`;
- **teste de encanamento**: o caminho real de processamento rodado com transcrição simulada,
  provando que o texto que chega para colar é o corrigido ("Dira" → "Jira", "de Giaji" → "DigiAge");
- instalador rodado **por cima da 2.1.0**: versão registrada 2.2.0 e uma só cópia do programa;
- app 2.2.0 subindo e lendo o vocabulário e as 6 regras da configuração.

## Limitações conhecidas

- O **anti-cheat** de alguns jogos pode bloquear o gancho global de teclado.
- Jogo em **tela cheia exclusiva** pode engolir o `Ctrl+V` — use o modo "só copiar".
- Programas abertos **como administrador** recusam texto vindo de um app não elevado.
- O aviso do **SmartScreen** na primeira execução (só sai com certificado de assinatura).
- Precisa de **internet** para transcrever.
