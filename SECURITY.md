# Segurança

O STT Dictation é um app **pessoal**, distribuído como executável não assinado. O modelo de ameaça que
levamos a sério é: alguém consegue fazer você rodar um arquivo adulterado, ou um problema local expõe o
que você ditou.

## Como relatar

**Não abra issue pública para problema de segurança.** Use
[Security → Report a vulnerability](https://github.com/guiyamasaki/stt-dictation/security/advisories/new)
(relato privado). Se demorar mais de 7 dias para responder, cobre na issue mais próxima sem detalhes.

## O que já é feito

- A chave da API fica **cifrada pelo DPAPI** da sua conta do Windows (`%APPDATA%\STTDictation\key.bin`).
- O áudio vai só para `api.groq.com` por HTTPS; o destino é fixo em código (`GROQ_BASE_URL` do ambiente
  é ignorado de propósito).
- Nenhum texto ditado vai para o log — só a contagem de caracteres.
- O contador de uso grava apenas números (data, duração, pedidos, tempo de resposta).
- Nenhum segredo no repositório, e o histórico foi auditado (uma identidade `noreply`, sem e-mail
  pessoal). `tools/checar_vazamentos.py` roda dentro do autoteste para isso não voltar.
- Todo release publica **SHA256SUMS** — confira antes de executar:

```powershell
Get-FileHash .\STT-Dictation-Setup-<versao>.exe -Algorithm SHA256
```

## O que você deve saber (limites honestos)

- **Sem assinatura de código**: o SmartScreen vai avisar. Sem assinatura, a única garantia de integridade
  é o hash publicado aqui no repositório.
- **O DPAPI protege contra outro usuário do PC, não contra malware rodando como você.**
- **O texto ditado passa pela área de transferência** para ser colado no cursor.
- **O gancho de teclado é global** (só escuta a tecla configurada, não registra nada), e alguns
  antivírus olham isso com desconfiança.
- **O histórico de ditados é opcional e fica em texto puro** se você ligar.

## Versões suportadas

Só a última versão publicada recebe correção.
