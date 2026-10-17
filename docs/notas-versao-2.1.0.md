# STT Dictation 2.1.0

Segure a tecla, fale, solte — e o texto aparece onde estiver o cursor, em qualquer programa.
Transcrição pelo Whisper através da API da Groq, com a sua própria chave.

Esta versão é sobre **confiabilidade**: o app ficava calado quando alguma coisa dava errado, e a
interface ficaria borrada no notebook. Nada mudou no jeito de usar.

## Como instalar

1. Baixe o **STT-Dictation-Setup-2.1.0.exe** aqui embaixo.
2. O Windows vai mostrar **"Windows protegeu seu PC"** — é esperado: o programa não tem assinatura
   digital. Clique em **Mais informações → Executar assim mesmo**.
3. Siga o instalador. Ele instala **por usuário** e **não pede senha de administrador**.
4. Se o assistente de primeira execução aparecer, ele pede a sua chave da Groq com o passo a passo
   na própria tela.

**Já tem uma versão instalada?** É só rodar por cima: o instalador atualiza no lugar, sem duplicar
nada e sem mexer na sua configuração nem na sua chave.

## O que mudou nesta versão

### Falhas deixam de ser invisíveis
Antes, quando algo dava errado, só o ícone da bandeja mudava de cor — e quem não estava olhando
perdia o aviso. Agora os problemas aparecem em **notificação**, com frase pronta:

- "A chave da Groq foi recusada. Confira a chave nas configurações."
- "Parece que a internet caiu ou a Groq não respondeu."
- "Não consegui abrir o microfone. Confira se o headset está conectado..."
- "Não consegui colar o texto (o programa em foco pode estar como administrador)."
- "A Groq recusou por excesso de pedidos. Tente de novo em alguns segundos."

Para acertar isso, o app passou a olhar a **cadeia de causas** do erro: a falha de rede quase nunca
está na exceção de cima, vem embrulhada em outra.

### Teste de microfone, sem precisar ditar
A aba Áudio ganhou **"Testar o microfone (3 s)"**: grava, mostra uma barra de nível e diz o que
achou — "Captou bem", "Captou, mas baixinho" ou "Não captou nada". Os limiares são os mesmos que o
app usa para aceitar fala, então o teste concorda com o comportamento real.

### Interface correta em tela de alta resolução
O app agora se declara **ciente do DPI por monitor (v2)** antes de abrir qualquer janela e ajusta as
fontes ao DPI real da tela. Sem isso, no notebook (125% ou 150%) o Windows esticaria a janela e tudo
ficaria borrado.

### Versão na tela
A aba Sistema mostra qual versão está rodando — acabou o "será que atualizei?".

### Qualidade interna
- **Ruff limpo** (`All checks passed!`), com as regras ligadas e cada exceção justificada por escrito
  num `pyproject.toml`. Nenhum dos 82 apontamentos anteriores era erro de verdade.
- 14 ocorrências de `log.error(..., e)` viraram `log.exception(...)`: o log agora guarda o
  **traceback** inteiro, o que torna qualquer diagnóstico futuro muito mais rápido.
- Dois defeitos corrigidos que só apareceram testando de verdade: o botão de testar microfone
  falharia em qualquer máquina com a configuração padrão (string vazia repassada ao sounddevice), e o
  script de reinício do projeto quebrava por colisão de nome de variável no PowerShell.

## Verificação

| Arquivo | SHA256 |
|---|---|
| `STT-Dictation-Setup-2.1.0.exe` | `a51ae8f3058c2bea8d5cab3b54d10a3786fab58070ea5592f9a13fd830dbf259` |
| `STT-Dictation-portatil-2.1.0.zip` | `621e1bf660b7809e1873cc491763187736cb7e9b9024b009459c1f698dd3cf56` |

Testado nesta versão, com execução real:

- 37 checagens automáticas do projeto (`tools/selftest.py` → `TUDO OK`);
- `ruff check src tools` → `All checks passed!`;
- executável congelado passando no autodiagnóstico;
- janela de configurações construída de verdade, com o rótulo da versão lido da árvore de widgets;
- botão de testar microfone acionado de verdade, com 3 s de gravação e veredito na tela;
- instalação **por cima da 2.0.0** na mesma máquina: versão registrada 2.1.0 e uma só cópia do programa;
- app instalado subindo, registrando as teclas e liberando o microfone;
- `grep gsk_` no log: **zero** ocorrências — a chave continua fora do log.

## Limitações conhecidas

- O **anti-cheat** de alguns jogos pode bloquear o gancho global de teclado.
- Jogo em **tela cheia exclusiva** pode engolir o `Ctrl+V` — use o modo "só copiar".
- Programas abertos **como administrador** recusam texto vindo de um app não elevado.
- O aviso do **SmartScreen** na primeira execução (só sai com certificado de assinatura).
- Precisa de **internet** para transcrever.
