# 04 — Backlog revisado (04/12/2026)

Revisão feita em quatro frentes paralelas (arquitetura, segurança, produto, testes/CI) e **conferida
no código por mim** antes de entrar aqui. `✔` = eu li o código e confirmei; `~` = reportado pela
revisão, plausível, ainda precisa de teste que reproduza.

Regra: só entra item que muda o uso, a segurança ou a chance de quebrar sem avisar. Ideia bonita sem
dor real fica na seção 5.

---

## 1. Bugs que quebram o uso (corrigir antes de qualquer feature)

| # | problema | onde | quem sente | esforço |
|---|---|---|---|---|
| 1.1 ✔ **feito 2.5.0** | **Trocar o microfone na janela não muda nada até reiniciar.** `aplicar_config` propaga tecla, bipe, aquecimento e autostart — menos o microfone, que é resolvido uma única vez no `__init__` | `app.py:492-509`, `audio.py` | os dois (headset x interno) | S |
| 1.2 ✔ **feito 2.5.0** | **Alt+F4 começa um ditado.** Com atalho sem modificador, `_mods_pressionados([])` devolve `True` e fecha janela vira "falar" (bipa, grava, responde "muito curto"). F4 puro também repete a última ação no Excel/Word | `hotkeys.py:118-121`, `:134-152` | os dois, todo dia | S |
| 1.3 ~ | **Estado compartilhado entre ditados.** Esc durante a transcrição + nova fala pode colar o texto cancelado e perder o ditado novo (o `finally` zera o estado por cima) | `app.py:86-115, 273-276` | autor (ditado picado) | M |
| 1.4 ✔ **feito 2.5.0** | **`keep_clipboard` fantasma.** Existe na config, tem prioridade sobre `paste_mode` em `app.py:259` e **não existe na janela**: um JSON antigo faz o app só copiar enquanto a aba mostra "Só colar o texto" | `config.py:160`, `app.py:259` | risco silencioso | S |
| 1.5 ✔ **feito 2.5.0** | **Assistente liga o autostart sozinho** (`com(start_with_windows=True)` fixo), logo depois de mostrar "Iniciar com o Windows: não" | `assistente.py:245-274` | esposa | S |

## 2. Segurança e higiene do repositório público

| # | problema | onde | risco | esforço |
|---|---|---|---|---|
| 2.1 ✔ | **`main` e as tags sem proteção** (`GET .../protection` → 404 "Branch not protected"). Force-push e retag entram sem revisão — e o app usa a tag para dizer "existe versão nova" | GitHub | alto: release forjado | S |
| 2.2 ✔ **feito 2.5.0** | **`GROQ_BASE_URL` do ambiente redireciona a API** (`groq/_client.py:89`); com `http://` o áudio e a chave iriam para outro host. `GROQ_API_KEY` também tem precedência sobre o cofre | `transcribe.py:36-38` | alto se houver vetor local | S |
| 2.3 ✔ | **Release sem SHA publicado**: o build calcula os hashes e eles morrem no console; o README manda ignorar o SmartScreen sem dar como conferir o arquivo | `build.ps1:70`, release | alto (integridade) | S |
| 2.4 ✔ | **Relato privado de vulnerabilidade desligado** (`{"enabled":false}`) e o README manda usar esse canal; sem `SECURITY.md` | GitHub, `README.md:199` | médio | S |
| 2.5 ~ | **Pasta de dados sem DACL própria** — herda `%APPDATA%`; nesta máquina um grupo não-admin tem leitura (histórico, guia com jargões, blob da chave) | `paths.py:22-29` | médio | M |
| 2.6 ~ | **Chave da v1 em texto puro continua no disco** depois de importada (não apaga nem avisa) | `app.py:52-69` | médio | S |
| 2.7 ~ | **Clipboard do sistema**: todo ditado entra no histórico do Win+V e no clipboard na nuvem; dá para marcar os formatos `CanIncludeInClipboardHistory=0` | `inject.py:67-71` | médio (conteúdo de cliente) | M |
| 2.8 ~ | **`app.py`/`inject.py` sem teste** — é a última milha: se a colagem falhar, o log diz "colado" e o texto some | `tools/selftest.py` | alto (silencioso) | S |

## 3. Robustez e UX que dá retorno (o que falta de verdade)

1. **Nunca perder o ditado** (`~`): guardar o último texto em memória + `Ctrl+Alt+V` "colar o último ditado" + quando a colagem falhar, manter no clipboard e avisar. O Handy tem isso como recurso nº 1.
2. **Método de colagem alternativo** (`~`): `shift+insert` automático em console (Windows Terminal/CMD engolem `Ctrl+V`) — o problema de suporte mais comum dos concorrentes.
3. **Diagnóstico do último ditado** (`~`): duração, pico, pedidos, ms, se colou — em um clique, sem gravar texto. Essencial para dar suporte à esposa.
4. **Aviso em 80% da cota** (`~`), não só no 429.
5. **Som de fim e de erro** (`~`): hoje só existe o bipe de início.
6. **Modo alternar** (apertar para começar, apertar para parar) — a estrutura já permite.
7. **Correções ignoram acento** (`~`): `Dira = Jira` não pega "Dirá" (a função `_sem_acento` já existe).

## 4. Processo (é o que evita repetir "instalado ≠ publicado")

| # | problema | onde | esforço |
|---|---|---|---|
| 4.1 ✔ | **`build.ps1` não regenera `build/instalador.iss`** — só o `versao_info`. Um bump de `__version__` gera exe 2.4.0 com instalador chamado 2.3.2. Foi por isso que o passo 3 do build (gerar_instalador) era manual | `build/build.ps1` | S |
| 4.2 ✔ | **Não existe CI**: nenhum workflow roda ruff nem os testes; `main` sem required check | `.github/` | M |
| 4.3 ~ | **Release 100% manual** (build → ISCC → `gh release create` com SHA copiado à mão). Três tags em 47 min em 04/12 provam o risco | processo | M |
| 4.4 ~ | **`--diagnostico` não exercita a UI**: um bundle sem `sv_ttk`/assets sobe só na bandeja e o build passa | `app.py:526-600` | M |
| 4.5 ~ | **Selftest depende de hardware** (exige o headset QCY H3, ≥1 microfone, chave real): dá falso vermelho e é o que impede CI | `selftest.py` | S |

## 5. Não vale a pena agora (e por quê)

- **Streaming ao vivo** (palavra por palavra): briga com clipboard e A2DP; com ~1 s de resposta o ganho é cosmético.
- **Modelo local (faster-whisper)**: +250 MB a 1,5 GB no instalador e 1-3 s de CPU por ditado.
- **Pausar música sozinho**: pausar a cada 20 s irrita mais do que ajuda.
- **Auto-update que baixa e instala**: `.exe` sem assinatura — no máximo avisar (já fazemos).
- **Front-end novo**: decidido em 04/12, Tk basta (ver `docs/03-front-end-com-ia.md`).
- **Regras por app com LLM** (estilo "Super Mode"): custo por ditado e mais um lugar para errar.

---

## Proposta de execução

**Leva 1 (correções S, sem mudar arquitetura):** 1.1, 1.2, 1.4, 1.5, 2.2 + 2.1, 2.3, 2.4 — o que é
código vira versão 2.4.1 com nota; o que é GitHub eu aplico direto (rulesets, vuln reporting,
SHA256SUMS). Ganho: o app para de errar o microfone, o atalho para de disparar em Alt+F4, o release
passa a ser verificável e o repo ganha trava.

**Leva 2:** 1.3 (geração por ditado), 3.1, 3.2, 3.3, 3.4, 3.5 — o bloco "não perder o ditado e saber
por quê".

**Leva 3:** 4.1, 4.2, 4.5 — CI + build reprodutível + selftest separado por hardware.

Cada leva: `ruff` + `selftest` verdes, nota de versão, release com SHA, e instalação local conferida.

## Feito depois da revisão

- **2.5.0** (04/12/2026): itens 1.1, 1.2, 1.4, 1.5 e 2.2 do backlog, mais a **contagem compartilhada
  entre PCs** (aba *Estatísticas*), que resolve a estatística furada de quem dita em duas máquinas.
- GitHub, no mesmo dia: dois **rulesets ativos** — `main-sem-reescrita` (bloqueia deletion e
  force-push, mas **deixa o push normal passar**: mantenedor solo não precisa abrir PR para si mesmo) e
  `tags-de-release-imutaveis` (tag `v*` não pode ser movida nem apagada). Também: **relato privado de
  vulnerabilidade** ligado, `SECURITY.md` publicado e **SHA256SUMS** como asset em todo release.
