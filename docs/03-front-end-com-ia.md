# Front-end bonito com IA — o que está sendo recomendado (04/12/2026)

> **Decisão (04/12/2026): não aplicar agora.** O app ficou como está (Tk + sv-ttk). O levantamento
> abaixo fica guardado como referência: se a janela virar parte central do uso, ou se um dia a UI
> incomodar de verdade, é por aqui que se começa — sem refazer a pesquisa.

**Pedido**: levantar o que está sendo recomendado para usar IA na construção/refino de front-end e
aplicar no STT Dictation — depois de fechar o ponto do repositório público (fechado).

**Antes da pesquisa, a pergunta que ordena tudo**: este app é um **utilitário de bandeja**. A janela de
configurações abre raramente; o que o usuário vê 99% do tempo é o **bip**, o ícone e o texto colado no
cursor. Investir semanas numa UI deslumbrante que aparece de vez em quando tem retorno baixo — o que
tem retorno é **não ter atrito**: nada truncado, nada ambíguo, estados claros, contraste decente. O
plano abaixo respeita isso.

---

## 1. O que a pesquisa diz (fontes de 2026)

**Consenso: não se pede "uma tela bonita" — pede-se um sistema primeiro.** O fluxo que aparece em todas
as fontes é o mesmo:

1. **Design system antes das telas**: tokens nomeados (cor, tipografia, espaçamento, raio, elevação) e
   uma regra de "telas futuras usam só estes tokens". Sem tokens, o modelo **improvisa valores novos a
   cada tela** — é o que faz a UI parecer "gerada por IA".
2. **Screenshot/referência como entrada**: mandar imagem (ou mood board) muda o resultado mais do que
   adjetivo no prompt ("moderno", "clean"). O modelo infere ritmo, escala e espaçamento da imagem.
3. **Contrato de componentes**: dizer explicitamente qual primitivo usar ("use o `Botao` que já existe,
   não crie outro") — sem isso nasce um botão paralelo em cada tela.
4. **Estados, não telas**: carregando, vazio, erro, sucesso, desabilitado, texto 5× maior, largura
   estreita. Interface sem estado é protótipo.
5. **Acessibilidade em uma linha**: foco visível, contraste WCAG AA (4,5:1 texto), rótulo associado,
   operável por teclado. Modelos fazem certo **quando se pede**.
6. **Verificar, não confiar**: "uma interface gerada pode ser visualmente convincente e estar errada".
   A revisão tem que ser medida — screenshot + regras objetivas.

Fontes:
- OpenAI — *Frontend prompt instructions* e *Designing delightful frontends* (design tokens, constraints, "2-3 motions", evitar excesso de cartões/pílulas): https://developers.openai.com/api/docs/guides/frontend-prompt
- MUI Recipes — *AI-assisted frontend workflows* (contrato de componentes, estados, "generated output não é production-ready por padrão"): https://recipes.mui.com/blog/guide-to-ai-assisted-frontend-workflows
- Web Developer — *Prompting for UI Code* (tokens primeiro; tabela v0 x agentes de IDE; a11y com axe): https://webdeveloper.com/learn/guides/prompting-ui-code
- Figma/Compile7 — *AI design-to-code* (o servidor não conhece seu design system a menos que você conecte): https://compile7.org/decompile/ai-design-to-code-for-frontend-teams
- Fluxo "design system → tokens → telas": https://www.ai.joaoqueiros.com/blog/ai-ui-design-workflow-design-systems-tokens

**O que NÃO serve para nós**: quase tudo isso é React/Tailwind. O app é Tk + `sv-ttk`. As técnicas
(tokens, contrato, estados, verificação por screenshot) valem; as ferramentas (v0, Lovable, Bolt) são
para web e resolveriam pouco aqui.

## 2. Três caminhos, com custo e risco

| | **A. Refinar o Tk atual** | **B. pywebview + HTML/CSS** | **C. Electron/Tauri** |
|---|---|---|---|
| O que muda | tokens em `estilo.py`, escala de espaçamento, ícones, estados, revisão tela a tela | janela de configurações reescrita em HTML/CSS, backend Python via bridge | app inteiro em Node/Rust + Python |
| Visual possível | bom (tema Fluent já existe), teto médio | **alto** — CSS de verdade, animação, grid | alto |
| Peso no PC | 0 (já está) | +~30 MB no exe e **~240-300 MB de RAM** com a janela aberta (motor de browser) | pior ainda |
| Risco | baixo — muda só aparência | médio/alto — empacotamento e IPC costumam doer; dois lugares para manter | alto e sem retorno |
| Prazo | 1-2 dias por tela | 1-2 semanas para a janela inteira | não recomendado |

Referências de peso: Tkinter ~20 MB e PySide6 ~54 MB ociosos contra 238-302 MB para qualquer coisa que
desenhe uma página web (Flet, Electron, pywebview) — https://reposquare.com/python-electron-alternative.
E o relato clássico de que pywebview é ótimo até a hora de empacotar/distribuir (mesmo link, comentários
de quem usou).

**Recomendação: A agora, B só se a janela virar o produto.** Hoje o que o usuário faz é segurar F4 e
falar; gastar 250 MB de RAM e uma reescrita para embelezar uma tela de configuração é trocar o bom pelo
"bonito".

## 3. Como aplicar o A (o plano que eu executaria)

1. **Tokens em `estilo.py`** (o "design system" do app): `COR_FUNDO`, `COR_SUPERFICIE`,
   `COR_TEXTO`, `COR_TEXTO_FRACO`, `COR_ACENTO`, `COR_ALERTA`, `COR_OK`, e uma escala única de
   espaçamento (4/8/12/16/24). Hoje há números soltos (`pady=(16, 0)`, `largura=22`).
2. **Uma tela por vez**, na ordem de uso: *Ditado* → *Estatísticas* → *Sistema* → *Áudio* → *Chave*.
   Para cada uma: screenshot do estado atual, lista de defeitos **objetivos** (truncamento, contraste,
   alinhamento, alvo de clique < 32 px) e só então o ajuste.
3. **Estados em tudo**: microfone sem permissão, chave inválida, cota esgotada, carregando, erro de
   rede — cada um com texto e cor próprios (o app já tem `VERMELHO`/`LARANJA`/`VERDE` sem uso consistente).
4. **Verificação medida** (é o que já fazemos): abrir a janela real no Windows, medir widgets e
   fotografar em DPI real a 100% e 150%; a regra de aceite é "nada truncado, contraste ≥ 4,5:1 no texto
   principal, todos os estados alcançáveis".
5. **Critério de parada**: quando não houver mais defeito objetivo na lista — não "quando estiver bonito".

## 4. O que eu NÃO faria

- Trocar de toolkit por estética (B/C) sem a janela virar parte central do uso.
- Deixar a IA "redesenhar o app" sem design system: vira uma UI diferente a cada tela.
- Aceitar tela por screenshot de longe: os três erros de texto da aba Estatísticas só apareceram
  abrindo a janela e medindo.

## 5. Próximo passo (precisa do seu ok)

Fazer a **etapa 1+2 em uma tela só** (*Sistema*, a menor e a que você viu por último): tokens +
espaçamento + estados, com antes/depois fotografado. Se aprovar o resultado, sigo para *Ditado* e
*Estatísticas* com o mesmo padrão. Nada de reescrever a janela inteira de uma vez.
