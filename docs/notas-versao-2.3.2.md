# STT Dictation 2.3.2 — o caminho da chave antiga deixa de ser o do autor

Versão pequena e chata de propósito: existe para corrigir um caminho fixo que sobrava no código desde a
v1 e que, além de vazar o nome de usuário do autor no código-fonte, **só funcionava na máquina dele**.

---

## O defeito

`app.py` tinha a linha:

```python
CHAVE_ANTIGA = Path(r"C:\Users\<usuario>\STTDictation\groq_key.txt")
```

Ela serve para uma coisa só: se o Cofre do Windows estiver vazio e existir a pasta da v1, o app importa a
chave em texto puro daquela pasta e a guarda cifrada. Duas consequências do caminho estar na mão:

1. **Privacidade** — o nome do usuário do Windows do autor ficava escrito no código-fonte, que passa a
   ser público.
2. **Funcional** — em qualquer outro PC (o notebook, a máquina de outra pessoa) a importação da v1
   simplesmente não acontecia, porque a pasta procurada era a do autor.

## O conserto

```python
CHAVE_ANTIGA = Path.home() / "STTDictation" / "groq_key.txt"
```

Agora o caminho é o do usuário que está rodando o app. `tools/selftest.py` tinha o mesmo caminho em dois
lugares e foi corrigido junto.

---

## Verificação

- `python tools/selftest.py` — **TUDO OK**, 108 checagens (a de "chave que já está na máquina" continua
  valendo: o Cofre tem a chave).
- `python -m ruff check src tools` — limpo.
- Build + instalador + release: o `.exe` publicado é o mesmo que ficou instalado (SHA no `00-STATUS.md`).

## O que muda para quem usa

Nada visível: mesma janela, mesma tecla, mesmo comportamento. Só o caminho de importação da v1 e uma
linha de comentário.

## Licença

O projeto passou a ter **LICENSE MIT**: qualquer pessoa pode usar, copiar, modificar e distribuir,
mantendo o aviso de copyright. Sem licença, o padrão legal era "todos os direitos reservados".
