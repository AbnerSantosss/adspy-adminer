# AdSpy próprio (app)

Este é o seu espião de anúncios, que roda só no seu computador. A interface abre em
**http://127.0.0.1:8000**. Todos os comandos abaixo são para o PowerShell, dentro da pasta `app`.

## Instalar (só na primeira vez)

Você precisa do **Docker** e do **Node.js** (para montar a interface). Desde 18/10/2026 este PC
não usa mais o Docker Desktop (foi desinstalado para economizar memória): o Docker Engine roda
dentro do WSL (Ubuntu) e o comando `docker` do Windows é um encapsulador em
`%USERPROFILE%\.local\bin\docker.cmd` que chama `wsl.exe -d Ubuntu -- docker`. O limite de
memória da VM do WSL está em `%USERPROFILE%\.wslconfig` (8 GB).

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

O atalho **Minerus Ads** na área de trabalho roda `app\abrir.cmd`: liga o Docker dentro do WSL
se estiver desligado, sobe os cinco serviços (banco, API, coleta, worker geral e worker de
páginas de venda), cria/atualiza as tabelas, espera a API responder,
**pede uma varredura nova** (`POST /api/ops/collect-now`: toda palavra-chave ativa e página
acompanhada volta à fila, mesmo fora da janela 08:00-23:00; a análise segue sozinha depois de cada
coleta) e abre http://127.0.0.1:8000. A varredura respeita o orçamento diário de anúncios e a pausa
por bloqueio.
O ícone está em `app\icone\` (`minerus-ads.svg` é o desenho; o `.ico` é gerado a partir dele,
porque o Windows só aceita `.ico` em atalhos). Se o atalho sumir, crie outro apontando para
`abrir.cmd` e escolha o `.ico` como ícone.

## Instalador para outro computador: pasta com INSTALAR.bat (recomendado)

Desde 30/11/2026 o jeito recomendado é a pasta `MinerusAds-Instalador` (~3,1 GB), que já leva tudo e
não baixa nada: `INSTALAR.bat`, `instalador\instalar.ps1`, `app\` e `pacotes\` (imagens Docker prontas,
modelo de transcrição, instaladores oficiais do Docker Desktop e do WSL). O `INSTALAR.bat` confere cada
item e só instala o que falta; para cancelar, basta fechar a janela. Para montar ou atualizar a pasta:

```powershell
powershell -ExecutionPolicy Bypass -File .\installer\bat\montar.ps1                 # só app e scripts
powershell -ExecutionPolicy Bypass -File .\installer\bat\montar.ps1 -GerarPacotes   # também imagens e modelo
```

Sai em `Downloads\MinerusAds-Instalador`. Os instaladores do Docker Desktop e do WSL são baixados à mão
(versão e hash na wiki, página `instalador-executavel`).

## Instalador para outro computador (MinerusAds-Setup.exe, modo antigo)

O assistente abaixo baixa e monta tudo durante a instalação (~2 GB de pacotes); numa internet lenta
pode levar mais de uma hora e não tem como cancelar. Prefira a pasta com `INSTALAR.bat`, acima.

Desde 30/11/2026 o build (`.\installer\build.ps1`, precisa do Inno Setup 6.7.3) gera também
`installer\dist\MinerusAds-Setup.exe` (~13 MB): um assistente com arte própria que instala o
`MinerusAds.exe`, cria os atalhos (inclusive "Fechar o Minerus Ads") e mostra o andamento enquanto baixa
tudo: WSL 2, Docker Desktop, imagens, banco e o modelo de transcrição. É esse o arquivo a mandar.
O `MinerusAds.exe` sozinho, descrito abaixo, continua funcionando.

Para passar o app a outra pessoa, gere o executável com `.\installer\build.ps1` (dentro de `app`;
use `-PularFrontend` para reaproveitar o `frontend/dist`). Sai em `installer\dist\MinerusAds.exe`,
um arquivo só de ~7 MB com o app embutido. Quem recebe dá dois cliques: ele confere o Windows, a
virtualização, o WSL 2 e o Docker Desktop, instala o que faltar (pede administrador e, se precisar,
um reinício), copia o app para `C:\Users\<nome>\MinerusAds\app`, cria o `.env` com senha gerada,
sobe os contêineres, cria as tabelas e a carga inicial, cria o atalho e abre o navegador. Rodar de
novo só confere e abre. Registro em `instalacao.log`, na pasta de instalação. Detalhes na wiki, página
`instalador-executavel`.

Quem instalou quando o app se chamava Adminer Abner continua na pasta `C:\Users\<nome>\AdminerAbner`,
onde estão o `.env` (senha do banco) e os dados: o instalador novo reconhece essa pasta e segue usando-a.

## Iniciar junto com o Windows

**Desde 18/10/2026 o app não inicia com o Windows**, por decisão do usuário (economia de memória):
ele só sobe quando o atalho **Minerus Ads** é clicado, e a coleta automática (08:00 às 23:00) só
acontece enquanto ele estiver aberto. Para fechar e liberar a memória: atalho **Fechar Minerus
Ads**. Se um dia quiser o contrário, basta colocar um atalho para `abrir.cmd` na pasta
`shell:startup`.

**Cuidado com `docker-compactar`** (`%USERPROFILE%\.local\bin`): ele roda `docker system prune -a
--volumes`, que apaga imagens e volumes parados. Se o app estiver fechado, isso apaga o banco
(`adspy_pgdata`) e obriga a reconstruir as imagens (uns 10 minutos) na próxima abertura.

## Backup do banco

O banco guarda tudo (criativos, páginas, produtos, configurações). Todo dia às **03:30** o sistema
faz uma cópia sozinho e guarda as **14 mais novas**; as mais antigas são apagadas. Os arquivos ficam
em `app/data/backups/`, com nomes como `adspy-2026-10-04_0330.dump`. O horário e a quantidade
mudam em **Configurações**, grupo "Operação". Se o PC estiver desligado às 03:30, a cópia é feita
assim que ele ligar. **Desde 18/10/2026 o backup automático está desligado** neste computador
(decisão do usuário: nada guardado em disco além do que a esteira precisa): o campo "Horário do
backup" está vazio. Para religar, basta preencher um horário. O backup manual abaixo continua
funcionando.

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
docker compose stop api worker-geral worker-enrich worker-coleta
# 2. Leve o arquivo para dentro do contêiner do banco
docker compose cp data/backups/ARQUIVO.dump db:/tmp/restaurar.dump
# 3. Apague o banco atual e crie um vazio
docker compose exec db dropdb -U adspy adspy
docker compose exec db createdb -U adspy adspy
# 4. Restaure a cópia
docker compose exec db pg_restore -U adspy -d adspy --no-owner /tmp/restaurar.dump
# 5. Limpe o arquivo temporário e religue tudo
docker compose exec db rm /tmp/restaurar.dump
docker compose start api worker-geral worker-enrich worker-coleta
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
  `fichas/resumo-AAAA-MM-DD.html` (na raiz do projeto), que você abre no navegador.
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
- **Compatível com OpenAI**: qualquer serviço que siga o formato da OpenAI (endereço + chave).
- **Ollama (local)**: modelo rodando no próprio PC, sem chave e sem custo.

Cole a chave do fornecedor escolhido, clique em "Testar esta chave" (não gasta créditos; no muapi
mostra o saldo) e em "Salvar". Vale na hora, sem reiniciar; a chave fica no banco do app, só no seu
computador, e a tela nunca mostra a chave inteira. Cada fornecedor guarda a sua chave: trocar de
fornecedor não apaga a do outro. As linhas `DEEPSEEK_API_KEY=`, `MUAPI_API_KEY=`, `LLM_PROVIDER=`
e `MUAPI_MODEL=` do `.env` continuam funcionando como reserva: o que foi gravado na tela tem
prioridade. O teto de gasto por mês está no mesmo tópico; ao chegar nele, a IA para sozinha e a
aba Saúde mostra um aviso.

## Recomendados e nota de oportunidade

A aba **Recomendados** lista os produtos com nota de oportunidade (0 a 100), que junta escala dos
anúncios, prova de venda, preço, saturação e encaixe no Brasil. Cada produto mostra o veredito
(modelar, validar antes ou não recomendado), a conta de preço com o **CPA máximo** para sobrar o
lucro mínimo (padrão R$ 30) e se o dado é só sinal de anúncio ou venda comprovada. Os custos padrão
(gateway, imposto, frete, lucro mínimo) ficam em **Configurações → Precificação**. A nota sobe com o
tempo: crescimento e recorrência precisam de alguns dias de coleta, então no começo nenhum produto
passa de 70. Veredito, resumo e "Traduzir e adaptar" por IA só rodam quando você clica.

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
| Fichas exportadas e resumos | `fichas/` (na raiz do projeto, dentro do cofre do Obsidian) |
| Modelo de transcrição | `app/data/models/` |
| Capturas de tela e testes do coletor | `app/data/debug/` |
| Segredos (senha do banco, chaves, e-mail) | `app/.env` |

Tarefas antigas da fila são limpas sozinhas (concluídas depois de 30 dias, com falha depois de 90).
**Desde 18/10/2026 nenhum vídeo é baixado sozinho** (decisão do usuário, para não encher o disco):
o sistema guarda só a capa (miniatura) de cada anúncio, e o vídeo completo só é baixado quando você
clica em play/baixar na interface. Análise com IA, roteiro (storyboard) e transcrição dependem do
vídeo, então só acontecem depois desse clique. Para voltar ao modo antigo (baixar sozinho os
campeões e favoritos), ligue "Baixar vídeos sozinho" em Configurações → Mídia
(`media_policy.auto_download`). Vídeos antigos sem favorito são apagados pela limpeza de mídia
quando passam do limite de disco definido em Configurações.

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
