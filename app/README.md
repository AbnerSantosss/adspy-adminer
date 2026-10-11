# AdSpy próprio (app)

Este é o seu espião de anúncios, que roda só no seu computador. A interface abre em
**http://127.0.0.1:8000**. Todos os comandos abaixo são para o PowerShell, dentro da pasta `app`.

## Instalar (só na primeira vez)

Você precisa do **Docker Desktop** instalado e aberto e do **Node.js** (para montar a interface).

1. Copie o arquivo de exemplo: `Copy-Item .env.example .env`
2. Abra o `.env` no Bloco de Notas e preencha só a linha `POSTGRES_PASSWORD=` com uma senha
   qualquer (uma frase longa serve). Anote em lugar seguro: o `.env` guarda todos os seus
   segredos e **nunca deve ser enviado a ninguém**.
3. Monte a interface: `.\tasks.ps1 build-front`
4. Ligue tudo: `.\tasks.ps1 up` (na primeira vez demora, porque baixa e monta as imagens)
5. Crie as tabelas e a carga inicial: `.\tasks.ps1 migrate` e depois `.\tasks.ps1 seed`
6. Abra **http://127.0.0.1:8000** no navegador.

## Ligar, desligar e atualizar

- **Ligar:** `.\tasks.ps1 up`
- **Desligar:** `.\tasks.ps1 down`. Os dados ficam guardados; nada é apagado.
- **Ver o que está acontecendo:** `.\tasks.ps1 logs` (ou `.\tasks.ps1 logs worker-coleta` para um
  serviço só). Para sair, aperte Ctrl+C.
- **Atualizar** depois que o código mudar: `.\tasks.ps1 build-front` (se a interface mudou),
  `.\tasks.ps1 up` e `.\tasks.ps1 migrate`.
- **Ver se está tudo bem:** abra a aba **Saúde** da interface. Ela mostra o estado da coleta, as
  tarefas com falha (com "tentar de novo"), o orçamento do dia, o espaço em disco e o último backup.

## Atalho na área de trabalho

O atalho **Adminer Abner** na área de trabalho roda `app\abrir.cmd`: liga o Docker Desktop se
estiver desligado, sobe os quatro serviços, espera a API responder e abre http://127.0.0.1:8000.
O ícone está em `app\icone\` (`adminer-abner.svg` é o desenho; o `.ico` é gerado a partir dele,
porque o Windows só aceita `.ico` em atalhos). Se o atalho sumir, crie outro apontando para
`abrir.cmd` e escolha o `.ico` como ícone.

## Iniciar junto com o Windows

Os quatro serviços (banco, API, worker geral e worker de coleta) já estão configurados com
`restart: unless-stopped`: quando o Docker sobe, eles sobem sozinhos, a menos que você os tenha
desligado de propósito com `.\tasks.ps1 down`. Falta só o Docker abrir junto com o Windows:

1. Abra o **Docker Desktop**, clique na engrenagem (Settings), aba **General**.
2. Marque **Start Docker Desktop when you sign in to your computer** e clique em **Apply**.
3. Teste: reinicie o computador, entre no Windows, espere uns 2 minutos e abra
   http://127.0.0.1:8000. Se a aba Saúde abrir, está pronto.

Observações: o computador precisa estar ligado, com você logado e sem dormir (em Configurações do
Windows, Sistema, Energia, deixe "Suspender" em Nunca se quiser coleta de madrugada). Se o PC
ficar desligado, nada se perde: ao ligar, o agendador recupera as tarefas do dia.

## Backup do banco

O banco guarda tudo (criativos, páginas, produtos, configurações). Todo dia às **03:30** o sistema
faz uma cópia sozinho e guarda as **14 mais novas**; as mais antigas são apagadas. Os arquivos ficam
em `app/data/backups/`, com nomes como `adspy-2026-10-04_0330.dump`. O horário e a quantidade
mudam em **Configurações**, grupo "Operação". Se o PC estiver desligado às 03:30, a cópia é feita
assim que ele ligar.

Para fazer um backup agora:

```powershell
curl.exe -s -X POST http://127.0.0.1:8000/api/ops/backup
```

Para ver as cópias que existem: `curl.exe -s http://127.0.0.1:8000/api/ops/backups`.

**Dica:** copie de vez em quando a pasta `app/data/backups/` para um pen drive ou para a nuvem. Se
o disco do computador morrer, as cópias que estão nele morrem junto.

### Restaurar um backup

Isso **substitui todo o banco atual** pelo conteúdo da cópia. Troque `ARQUIVO.dump` pelo nome do
arquivo escolhido (veja a pasta `app/data/backups/`). Estes comandos foram testados de verdade: a
restauração em um banco vazio trouxe exatamente as mesmas quantidades de criativos, páginas e
produtos do original.

```powershell
cd app
# 1. Pare quem usa o banco (o banco em si continua ligado)
docker compose stop api worker-geral worker-coleta
# 2. Leve o arquivo para dentro do contêiner do banco
docker compose cp data/backups/ARQUIVO.dump db:/tmp/restaurar.dump
# 3. Apague o banco atual e crie um vazio
docker compose exec db dropdb -U adspy adspy
docker compose exec db createdb -U adspy adspy
# 4. Restaure a cópia
docker compose exec db pg_restore -U adspy -d adspy --no-owner /tmp/restaurar.dump
# 5. Limpe o arquivo temporário e religue tudo
docker compose exec db rm /tmp/restaurar.dump
docker compose start api worker-geral worker-coleta
```

Se o seu terminal for o Git Bash, comece cada comando com `MSYS_NO_PATHCONV=1` (veja a observação
do coletor mais abaixo). Se o passo 3 reclamar que o banco está em uso, espere alguns segundos e
repita (algum serviço ainda estava desligando).

Para só **testar** uma cópia sem mexer no banco real, use outro nome de banco:

```powershell
docker compose exec db createdb -U adspy adspy_teste
docker compose cp data/backups/ARQUIVO.dump db:/tmp/restaurar.dump
docker compose exec db pg_restore -U adspy -d adspy_teste --no-owner /tmp/restaurar.dump
docker compose exec db psql -U adspy -d adspy_teste -c "select count(*) from creatives"
docker compose exec db dropdb -U adspy adspy_teste
docker compose exec db rm /tmp/restaurar.dump
```

## Resumo diário por e-mail

Todo dia às **08:00** o sistema monta um resumo: novos campeões, criativos em ascensão, novidades
dos concorrentes, os 10 produtos mais quentes e os avisos de saúde. O horário muda em
**Configurações**, grupo "Operação".

- **Sem e-mail configurado** (o padrão), o resumo não é enviado. O teste grava um arquivo HTML em
  `app/data/export/resumo-AAAA-MM-DD.html`, que você abre no navegador.
- **Para receber por e-mail**, preencha no `.env` as linhas `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`,
  `SMTP_PASSWORD` e `DIGEST_TO` (o seu endereço). Exemplo com Gmail: `SMTP_HOST=smtp.gmail.com`,
  `SMTP_PORT=587`, `SMTP_USER=seuemail@gmail.com`, `SMTP_PASSWORD=` uma **senha de app** (crie em
  Conta Google, Segurança, Senhas de app; a senha normal não funciona) e
  `DIGEST_TO=seuemail@gmail.com`. Depois rode `docker compose up -d` para os serviços lerem o `.env`
  de novo.
- **Testar agora:** `curl.exe -s -X POST http://127.0.0.1:8000/api/ops/digest/test`. O teste não
  conta como o envio do dia.
- Se o envio falhar (senha errada, sem internet), o resumo é gravado em arquivo e o motivo aparece
  no log do worker geral (`.\tasks.ps1 logs worker-geral`).

## Chave da IA

A IA (análises e roteiros) fica desligada até você colar uma chave em **Configurações →
Inteligência artificial**. Lá você escolhe o **fornecedor**:

- **muapi.ai** (o que está em uso): modelos DeepSeek V4 (`deepseek-v4-flash`, mais barato e
  rápido, ou `deepseek-v4-pro`). A chave fica em muapi.ai → Access keys (64 letras e números).
- **DeepSeek (direto)**: chave de platform.deepseek.com (começa com `sk-`).

Cole a chave do fornecedor escolhido, clique em "Testar esta chave" (não gasta créditos; no muapi
mostra o saldo) e em "Salvar". Vale na hora, sem reiniciar; a chave fica no banco do app, só no seu
computador, e a tela nunca mostra a chave inteira. Cada fornecedor guarda a sua chave: trocar de
fornecedor não apaga a do outro. As linhas `DEEPSEEK_API_KEY=`, `MUAPI_API_KEY=`, `LLM_PROVIDER=`
e `MUAPI_MODEL=` do `.env` continuam funcionando como reserva: o que foi gravado na tela tem
prioridade. O teto de gasto por mês está no mesmo tópico; ao chegar nele, a IA para sozinha e a
aba Saúde mostra um aviso.

## O que fazer se a coleta for bloqueada

Quando a Meta bloqueia, a coleta **para sozinha** e fica pausada por algumas horas. A aba **Saúde**
mostra o aviso "Coleta pausada por bloqueio até ...". Não adianta insistir: tentar de novo logo
depois só piora.

1. Espere a pausa terminar. É o mais seguro.
2. Se passaram várias horas e você quer liberar antes, rode
   `curl.exe -s -X POST http://127.0.0.1:8000/api/ops/resume-collect` (apaga a pausa).
3. Se o bloqueio se repetir, reduza o orçamento diário de anúncios e a janela de coleta em
   **Configurações**, grupo "Coleta". A captura de tela do bloqueio fica em `app/data/debug/`.
4. O aviso "Coleta falhou N vezes seguidas" aparece a partir de 3 falhas. A aba **Execuções**
   mostra o motivo de cada uma.

Tarefas que deram erro (por exemplo, uma página que não abriu) aparecem na aba **Saúde**, com
"tentar de novo" para uma ou para todas. O sistema também tenta sozinho até 3 vezes.

## Onde ficam os dados

| O quê | Onde |
|---|---|
| Banco de dados (tudo) | volume do Docker `adspy_pgdata` (não é uma pasta que você abre) |
| Cópias de segurança | `app/data/backups/` |
| Vídeos e imagens baixados | `app/data/media/` |
| Resumos e exportações | `app/data/export/` |
| Modelo de transcrição | `app/data/models/` |
| Capturas de tela e testes do coletor | `app/data/debug/` |
| Segredos (senha do banco, chaves, e-mail) | `app/.env` |

Tarefas antigas da fila são limpas sozinhas (concluídas depois de 30 dias, com falha depois de 90).
Vídeos antigos sem favorito são apagados pela limpeza de mídia quando passam do limite de disco
definido em Configurações.

## Coletor real (Biblioteca de Anúncios da Meta)

Código: `backend/adspy/collector/meta_browser.py`. Usa Chromium headless pelo Playwright, **sem login,
sem cookies e sem proxy**. Os testes automáticos nunca acessam a Meta (usam o coletor de fixtures).

### Coleta de teste dentro do contêiner

```powershell
cd app
docker compose run --rm -T worker-coleta python -m adspy.collector.meta_browser `
  --term "pagamento na entrega" --country BR --max-ads 100 --out /data/debug/h1.jsonl
```

- `--page-id <id>` troca a busca por termo pela busca por página do anunciante.
- `--save-raw <arquivo>` guarda a primeira resposta GraphQL bruta (e o bloco do HTML inicial) para inspeção.
- A saída mostra quantos anúncios vieram, se a lista chegou ao fim (`complete`), se houve bloqueio
  (`blocked`) e os `page_info` vistos. Saída em `app/data/debug/` (no contêiner, `/data/debug/`).
- Se rodar pelo Git Bash no Windows, comece o comando com `MSYS_NO_PATHCONV=1`; senão o Git Bash troca
  `/data/debug/...` por um caminho do Windows.
- Se houver bloqueio, a captura de tela fica em `app/data/debug/block-<data-hora>.png`, a coleta
  para na hora e **não deve ser repetida** antes de algumas horas (plano-backend §6.3).

### Plano B: rodar o worker de coleta direto no Windows

Só use se o contêiner falhar onde o Windows funciona (o spike da fase 0 rodou no Windows).

1. Python 3.12 do Windows, em um ambiente virtual dentro de `app/backend` (não instale nada global):
   `python -m venv .venv`, depois `.venv\Scripts\activate` e `pip install -e .[dev]` seguido de
   `playwright install chromium`.
2. Aponte o banco do contêiner para a porta local **5455** (não 5432), em `app/backend/.env` ou nas
   variáveis de ambiente da sessão:

   ```powershell
   $env:DATABASE_URL = "postgresql+psycopg://adspy:<SENHA>@127.0.0.1:5455/adspy"
   $env:COLLECTOR = "meta_browser"
   ```

   A senha é a `POSTGRES_PASSWORD` do `app/.env`.
3. Mantenha o banco de pé (`docker compose up -d db`) e pare o `worker-coleta` do Docker, para não
   haver dois coletores ao mesmo tempo: `docker compose stop worker-coleta`.
4. Rode o worker: `python -m adspy.jobs.worker --queues collect`.

Para voltar ao normal: feche o worker do Windows e `docker compose up -d worker-coleta`.
