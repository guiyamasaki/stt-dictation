# STT Dictation 2.4.0 — agora o app sabe que existe versão nova

Até aqui, descobrir que saiu versão nova dependia de lembrar de abrir o GitHub. O repositório era
privado, então nem dava para o app perguntar: a API de releases responde 404 para quem não tem token, e
embutir token no `.exe` está fora de questão — qualquer um extrai. Com o repositório público (mesma
leva), a consulta passou a ser possível: **200 sem autenticação**.

---

## Onde fica

Aba **Sistema**, embaixo do botão do guia técnico: `STT Dictation — versão 2.4.0` e, ao lado,
**Verificar atualizações**.

- versão mais nova existe → aviso em laranja (`Existe versão mais nova: v2.5.0 — a sua é 2.4.0.`) e um
  botão **Abrir página do release**;
- já está na mais nova → texto verde (`Você está na versão mais nova (2.4.0).`);
- sem internet → `Não consegui verificar agora (sem internet?). O ditado não depende disso.`

## Decisões (e o porquê)

- **`urllib` da biblioteca padrão**, não `requests`: o app é um `.exe` congelado e cada biblioteca a
  mais engorda o instalador. Uma chamada GET não justifica dependência nova.
- **Não baixa nem instala nada sozinho.** Só informa e abre a página do release. Atualização silenciosa
  num `.exe` sem assinatura digital seria a pior ideia possível.
- **Falha é silenciosa.** `TimeoutError`, `URLError`, JSON quebrado, resposta sem `tag_name` → `None` →
  mensagem amigável. Checar versão nunca pode atrapalhar o ditado.
- **Comparação numérica, não de texto.** `2.10.0` é mais nova que `2.9.0` — comparar strings diria o
  contrário. Tag com sufixo (`v2.4.0-beta.1`) conta como a versão base.
- **Thread + poll, não callback de thread.** A primeira versão chamava `self.after(0, ...)` de dentro da
  thread da rede; a janela ficava **para sempre** em "Consultando o GitHub…". O teste no Windows pegou
  isso na hora (o resultado chegava, a tela não mudava). Agora a thread **não toca em widget nenhum**:
  ela só guarda a resposta, e a thread da interface faz o poll a cada 150 ms, com teto de ~10 s.

## Verificação

- **14 checagens novas** no autoteste (`teste_atualizacao`), **122 no total**, terminando em TUDO OK:
  comparação de versão (2.3.2 > 2.3.1, igual não atualiza, 2.10 > 2.9, sufixo, versão ilegível, tag
  vazia), leitura do JSON do GitHub com resposta falsa, sem tag, corpo quebrado e falha de rede.
- `ruff check src tools` limpo (um `# noqa: S310` com motivo escrito: a URL é fixa neste arquivo).
- **Duas telas fotografadas** com Tk de verdade no Windows: "você está na mais nova" e "existe versão
  mais nova" (com o botão do release).
