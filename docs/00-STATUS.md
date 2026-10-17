# 00 — Status do projeto

> Nossas 4 etapas: **documento → plano → código → produção**
> Regra: não se avança de etapa sem a anterior estar fechada e aprovada.

| # | Etapa | Estado | O que significa estar concluída |
|---|---|---|---|
| 1 | **Documento** | ✅ **concluído** | Está escrito o que o app é, o que faz, o que não faz, e as decisões com o porquê. Nome mantido: **STT Dictation** |
| 2 | **Plano** | 🟡 **em andamento** | Está escrito como se executa: arquitetura, etapas de trabalho, riscos, testes, critérios de aceite |
| 3 | **Código** | 🟡 **em andamento — E1 feita e revertida** | O plano implementado e testado no ambiente de desenvolvimento |
| 4 | **Produção** | ⚪ pendente | `.exe` empacotado, instalador, aviso sobre a v1 antiga, instruções de uso, publicado no git |

## Nota honesta sobre a ordem

O protótipo (etapa 3) foi construído antes do documento (etapa 1), porque nos primeiros pedidos
o objetivo era "instalar e já usar" e depois "melhorar". Isso não foi desperdício: o protótipo
é hoje a **referência de comportamento** — foi ele que revelou os problemas reais (o áudio ruim do
headset, o Whisper inventando texto no silêncio, o bipe estridente, o atalho que não soltava).

A partir daqui a ordem passa a ser respeitada: este documento define o alvo, o plano diz como
chegar, o código é ajustado ao plano, e só então vem a produção.

## O que já existe hoje (no PCGAMER)

- App funcionando em `C:\Users\gui_y\stt-dictation`, rodando na bandeja com a tecla F4.
- Chave da Groq cifrada no Cofre do Windows.
- 37 verificações automáticas (`tools/selftest.py`), todas passando.
- Autostart e atalho da Área de Trabalho apontando para o app.
- Config preservada: F4, bipe 500 Hz a 5%, sem Enter, microfone fecha na hora.
- Rollback disponível: `C:\Users\gui_y\STTDictation` (a v1, bem antiga) e
  `%APPDATA%\STTDictation-backup-20261017-1322`.
- **Sobras da renomeação desfeita**, a apagar quando o Guilherme autorizar:
  `C:\Users\gui_y\dita` (cópia do projeto) e `%APPDATA%\Dita` (cópia dos dados).

## E1 — executada e revertida (decisão do usuário)

A renomeação do app para **Dita** chegou a ser feita e verificada por completo — e depois foi
**desfeita a pedido do Guilherme**: o nome do produto volta a ser **STT Dictation**, por ser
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

## Pendências conhecidas (foram para o plano)

1. ~~**`--windowed` + Anaconda**~~ **RESOLVIDO e verificado.** Faltavam 6 DLLs que o PyInstaller
   não encontra sozinho dentro do Anaconda (`ffi.dll`, `ffi-8.dll`, `tcl86t.dll`, `tk86t.dll`,
   `libssl-3-x64.dll`, `libcrypto-3-x64.dll` — todas em `anaconda3\Library\bin`). Com elas o `.exe`
   congelado roda com **todas** as bibliotecas OK, inclusive a janela do Tk. Tamanho medido:
   **74 MB** (versão em pasta). Precisa virar rotina do script de build — ou trocar o Python de
   compilação, que é uma das decisões a tomar no plano.
2. **Interface gráfica**: escrita (protótipo da janela de Configurações), ainda não testada a fundo
   nem ligada ao assistente de primeira execução.
3. **Assistente de primeira execução** ilustrado: não existe ainda.
4. **Instalador Inno Setup + portátil .zip**: não existem ainda.
5. **Limpeza/migração da v1** no notebook: não existe ainda.
6. **Git privado**: repositório local pronto para o primeiro commit; falta a conta/autenticação.
