# STT Dictation 2.2.1 — o microfone não abria depois de reiniciar o PC

Esta é uma versão de **conserto**, feita a partir de um problema real: depois de reiniciar o PC, o
app avisava *"Não consegui abrir o microfone"* e não funcionava mais — só voltava reiniciando o app.
O headset Bluetooth às vezes demora a conectar no boot, e a impressão era de que o app "não
reconhecia o Bluetooth". **Era o app, não o headset.**

## O que estava acontecendo

A biblioteca de áudio (`sounddevice`) guarda qual é o dispositivo padrão numa **cache que ela monta
no momento em que o programa começa**. O app sobe junto com o Windows, pelo autostart — e se o áudio
do sistema ainda não terminou de subir (acontece justamente quando o Bluetooth está conectando),
essa cache fica gravada com o valor **`-1`**.

Só que `-1`, para o motor de áudio, quer dizer **"nenhum dispositivo"**. A partir daí, tudo que
depende do padrão falha:

```
sounddevice.PortAudioError: Error querying device -1
```

— abrir o microfone, o teste de microfone e até a consulta da lista de aparelhos.

**O detalhe cruel:** um programa novo já pega o valor certo. Então só o app *em execução* ficava
quebrado, e só depois de um boot com o Bluetooth atrasado. É por isso que isso não apareceu em
nenhum teste antes desta versão.

## O conserto, em três camadas

1. **A cache é consultada ao vivo.** Se estiver inválida, o app pergunta direto ao motor de áudio,
   **conserta a cache** e registra isso no log.
2. **O dispositivo é resolvido na hora de cada ditado** — nunca mais confia em valor guardado. E, se
   a primeira tentativa falhar, o app **recarrega a lista de dispositivos do sistema e tenta de
   novo**: é isso que faz o headset conectado *depois* do boot passar a funcionar **sem reiniciar o
   app**. Basta apertar a tecla de novo.
3. **A lista de microfones da janela** também passou a usar o padrão vivo, então a marcação
   "(padrão do Windows)" aparece no aparelho certo.

## Como testei

Reproduzi o defeito de propósito: forcei a cache para `-1` (o estado exato do boot problemático) e
confirmei que abrir o microfone falha. Depois, com o mesmo estado quebrado, verifiquei que:

- a cache inválida é detectada e corrigida;
- o app **abre o microfone mesmo assim**;
- o teste de microfone mede o nível normalmente;
- e o microfone padrão aponta para um aparelho de entrada de verdade.

Virou checagem automática no autoteste do projeto (que agora tem 44 verificaçãoões — todas passando).

## Se você já está com a versão anterior

Se o app estiver aberto e com o microfone travado, **fechar e abrir o app resolve na hora** (é o
mesmo remédio de antes). Esta versão existe para você **nunca mais precisar disso**.

Atualize rodando este instalador por cima: ele não duplica nada e não mexe na sua configuração nem
na sua chave.

## Verificação

| Arquivo | SHA256 |
|---|---|
| `STT-Dictation-Setup-2.2.1.exe` | `4727268727e88bf934e059eba5f622e70581077180afdb495fb41350c65a7c57` |
| `STT-Dictation-portatil-2.2.1.zip` | `ed2cebf1d65f9fca002d7d8e70ccab2fb704aa2d24c1763c4ebfa49839aa2a80` |

## Limitações conhecidas

- O **anti-cheat** de alguns jogos pode bloquear o gancho global de teclado.
- Jogo em **tela cheia exclusiva** pode engolir o `Ctrl+V` — use o modo "só copiar".
- Programas abertos **como administrador** recusam texto vindo de um app não elevado.
- O aviso do **SmartScreen** na primeira execução (só sai com certificado de assinatura).
- Precisa de **internet** para transcrever.
