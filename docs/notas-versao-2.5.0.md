# STT Dictation 2.5.0 — o atalho para de atrapalhar, o microfone obedece, e o contador soma os dois PCs

Quatro correções que apareceram na revisão de 04/12/2026 (backlog em `docs/04-backlog.md`) e uma
funcionalidade nova que resolve um furo real de medição.

---

## 1. Alt+F4 não começa mais um ditado

O atalho padrão é `f4` sem modificador. A checagem de modificadores considerava "nenhum configurado"
como "tudo certo", então **Alt+F4** (fechar janela), Ctrl+F4 (fechar aba no Excel/Word) e Shift+F4
também disparavam: o app bipava, gravava e respondia "muito curto" no meio de fechar uma janela.

Agora qualquer modificador que não faça parte do atalho cancela o disparo — e o atalho composto
(`ctrl+alt+space`) continua exigindo exatamente os dele.

## 2. Trocar o microfone vale na hora

O dispositivo era resolvido **uma única vez** na inicialização: escolher outro microfone na aba Áudio,
salvar e ver "configurações salvas" não mudava nada até reiniciar o app (o `aplicar_config` propagava
tecla, bipe, aquecimento e autostart — menos o microfone).

Agora `Gravador.definir_dispositivo()` fecha o stream e a próxima gravação já usa o novo aparelho. Se a
troca pedida durante uma fala, ela é aplicada quando o ditado termina — sem cortar o áudio no meio.

## 3. Contador somando os PCs (novo)

**O problema**: a cota de 100 pedidos/dia é da **conta Groq**, não da máquina. Ditando no notebook e no
PC, cada um contava só o próprio uso — nenhum dos dois mostrava o total, e a decisão do fallback (feita
com base nesses números) sairia errada.

**A solução** (aba **Estatísticas** → *Somar com outros PCs*): escolher uma pasta comum aos dois (uma do
OneDrive serve). Cada PC grava **o seu próprio arquivo** dentro dela (`metricas-<maquina>.jsonl`) e a
leitura soma todos. Ninguém escreve no arquivo do outro, então não há conflito de sincronização — o
problema clássico de dois clientes editando o mesmo arquivo.

- Linha repetida em dois arquivos (o mesmo ditado no local e no compartilhado) conta **uma vez**.
- Pasta que não existe agora (offline, pendrive fora) é ignorada — a contagem local continua.
- Vazio = comportamento antigo, só este PC.

## 4. Outras correções pequenas

- **`keep_clipboard` fantasma removido.** Ele existia na config, tinha prioridade sobre `paste_mode` e
  não existia na janela: um JSON antigo fazia o app só copiar enquanto a aba mostrava "Só colar o
  texto". Migração automática (`keep_clipboard: true` → `paste_mode: "copy_only"`).
- **Assistente não liga mais o autostart sozinho** — ele gravava `start_with_windows=True` na marra,
  logo depois de mostrar "Iniciar com o Windows: não". O resumo do passo final também passou a mostrar o
  modo de entrega real (antes imprimia o padrão de fábrica).
- **Destino da API fixo em código.** O SDK da Groq lê `GROQ_BASE_URL` do ambiente e usa o que estiver
  lá: um `setx` de terceiro mandaria todo o áudio (e a chave) para outro host, inclusive por `http://`.
  Agora `_cliente()` passa `base_url="https://api.groq.com"` explicitamente.

## Verificação

- **23 checagens novas** no autoteste (**145 no total**, TUDO OK): modificador extra nos 7 casos,
  migração da config, troca de microfone (imediata e pendente), soma de dois PCs com dedupe e nome por
  máquina, e o destino fixo da API com `GROQ_BASE_URL` apontando para o "atacante".
- `ruff check src tools` limpo.
- Aba Estatísticas conferida na janela real, com o campo da pasta compartilhada.

## O que ainda está pendente (documentado, não esquecido)

Do backlog: estado compartilhado entre ditados (1.3), "não perder o ditado" (3.1), métodos de colagem
(3.2), diagnóstico do último ditado (3.3), CI (4.2). Ver `docs/04-backlog.md`.
