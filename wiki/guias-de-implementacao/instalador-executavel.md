---
tipo: guia
criado: 2026-10-16
atualizado: 2026-11-30
tags: [app, instalador, executavel, distribuicao, docker, windows, pyinstaller, inno-setup, bat, offline]
---

# Instalador executável (MinerusAds.exe)

> Um único arquivo `.exe` para passar a um amigo. Ele confere o que a máquina precisa, instala o que
> faltar (WSL 2 e Docker Desktop), copia o app embutido, cria o `.env`, sobe os contêineres, cria o
> atalho e abre o navegador. Rodar de novo é seguro: vira o "abridor" do dia a dia.
> Código em `app/installer/`. Como o app funciona por dentro: [[app-construido-guia-e-arquitetura]].
>
> **20/11/2026:** o instalador passou a se chamar `MinerusAds.exe`, junto com o novo nome do app
> ([[identidade-visual-minerus]]). Quem instalou antes, com o `AdminerAbner.exe`, continua na pasta antiga
> (veja "Quem já tinha instalado", abaixo).

>
> **30/11/2026:** o arquivo a mandar agora é o **assistente `MinerusAds-Setup.exe`** (Inno Setup, ~13 MB),
> com arte e ícone gerados na Avello. Veja "Assistente de instalação", abaixo. O `MinerusAds.exe` continua
> existindo: o assistente o instala e o usa como motor e como abridor do dia a dia.

---

## Pasta com INSTALAR.bat, tudo incluso (recomendado) — 30/11/2026

**Por quê.** O assistente `MinerusAds-Setup.exe` montava as imagens na hora (`docker compose build`, ~2 GB de
pacotes pip a ~600 kB/s): ficava mais de uma hora em "instalando" e não tinha como cancelar. O usuário pediu
algo que já leve os arquivos e só instale o que falta, e depois propôs um `.bat`.

**O que é.** A pasta `Downloads\MinerusAds-Instalador` (3,28 GB), para copiar num pendrive ou HD externo:

| Item | Tamanho | O que é |
|---|---|---|
| `INSTALAR.bat` | — | dois cliques; chama `instalador\instalar.ps1` |
| `instalador\instalar.ps1` | — | o instalador (PowerShell 5.1, gravado com BOM UTF-8) |
| `app\` | ~2 MB | mesma lista do `empacotar.py` + `VERSAO.txt` (sem `.env`, `data`, `abrir/fechar.cmd`) |
| `pacotes\imagens.tar.gz` | 1,96 GB | `docker save` de `adspy-api`, `adspy-worker-geral`, `adspy-worker-coleta`, `postgres:16` |
| `pacotes\modelo-whisper-small.tar` | 464 MB | `models/models--Systran--faster-whisper-small` (refs + snapshots, sem symlinks) |
| `pacotes\DockerDesktopInstaller.exe` | 576 MB | Docker Desktop **4.101.0, build 247714**, assinado Docker Inc; SHA-256 `A0B3689E…B930A492` |
| `pacotes\wsl.x64.msi` | 351 MB | WSL **3.0.5** (release oficial `microsoft/WSL`), assinado Microsoft; SHA-256 `2313EFC5…1A525EAA`, igual ao do GitHub |
| `LEIA-ME.txt` | — | instruções para quem recebe |

URLs com versão fixa: `https://desktop.docker.com/win/main/amd64/247714/Docker%20Desktop%20Installer.exe` e
`https://github.com/microsoft/WSL/releases/download/3.0.5/wsl.3.0.5.0.x64.msi`.

**Passos do `instalar.ps1`** (cada um confere antes e pula se já estiver pronto; no fim lista "já estava pronto" e
"instalado agora"; registro em `<pasta>\instalacao.log`):

1. Requisitos: 64 bits, build ≥ 19045, virtualização (BIOS), RAM (aviso < 8 GB), disco (para < 15 GB livres).
2. WSL 2 (`wsl --version` + hipervisor) e 3. Docker Desktop: o que faltar é instalado numa janela de
   administrador (UAC), a partir do `pacotes\` (`dism` VirtualMachinePlatform + WSL, `msiexec /qn`,
   `install --quiet --accept-license --backend=wsl-2`, grupo `docker-users`). Se precisar reiniciar, grava a
   continuação no `RunOnce` (`MinerusAdsInstalar`) e pergunta "Reiniciar agora?".
4. Liga o Docker Desktop e espera até 6 min.
5. Copia `app\` para `%USERPROFILE%\MinerusAds\app` (ou `AdminerAbner`, se for a instalação antiga) só se a
   versão mudou (robocopy sem `data` e `.env`); cria o `.env` com senha gerada; grava `Abrir/Fechar Minerus Ads.bat`.
6. Imagens: `docker image inspect` em cada uma; se faltar, `docker load` do `imagens.tar.gz` com porcentagem.
   Sem o pacote, cai no `compose build` pela internet.
7. Modelo: se faltar o `model.bin`, extrai o tar com o `tar.exe` do Windows.
8. Sobe com `compose up -d --no-build`, alembic, seeds, espera `/api/health`, pede uma coleta, cria os atalhos
   (área de trabalho e Menu Iniciar, com "Fechar o Minerus Ads") e abre o navegador.

**Proteções.** Se o projeto `adspy` já roda de outra pasta (`docker compose ls`, ex.: a pasta de desenvolvimento
deste PC), não mexe nele: só abre o app. Se existe o volume `adspy_pgdata` de outra instalação e o `.env` acabou
de ser criado, para (a senha não bateria). O modo Fechar também não derruba um `adspy` de outra pasta.

**Kit pequeno pela internet (`MinerusAds-Kit.zip`, 3,5 MB) — 30/11/2026.** Para mandar por WhatsApp ou Drive a quem
não tem o pendrive (primeiro uso: a irmã do usuário, que já tinha rodado o `.exe` antigo). É a mesma pasta sem
`pacotes\`: o `instalar.ps1`, quando falta um instalador na pasta `pacotes`, baixa-o (`Obter-Pacote`) com
`curl.exe -L --fail --retry 3 -C -` (retoma se cair) para `<raiz>\downloads\`, confere o SHA-256 fixo no script
(arquivo diferente é apagado e a instalação para) e passa o caminho à parte de administrador (`-MsiWsl`,
`-InstDocker`). Só baixa o que falta. As imagens, sem pacote, são montadas online (`compose build`, saída visível
na tela, 10 a 40 min) e o modelo whisper é baixado no primeiro vídeo transcrito. Montar: `montar.ps1 -Kit`
(gera a pasta `Downloads\MinerusAds-Kit` e o `.zip`; o LEIA-ME vem de `LEIA-ME-KIT.txt`). Testado: download,
"já baixado" e hash errado com arquivo pequeno; kit extraído do zip numa pasta temporária (`-SemSubir`), código 0;
os dois links oficiais respondem 200 com o tamanho dos arquivos conferidos. Não testado: PC sem WSL/Docker.

**Travamento no passo do WSL (corrigido em 30/11/2026).** No PC da irmã do usuário (Windows 11 build 26200,
sem WSL), o `MinerusAds-Setup.exe` parou depois de "Virtualização ativa (hipervisor presente)" e não saiu mais.
Causa: o `C:\Windows\System32\wsl.exe` existe mesmo sem o WSL; é um atalho que, sem o WSL, mostra "pressione
qualquer tecla para instalar" e espera. O instalador rodava esse atalho com a saída escondida e a entrada aberta,
e o Python, ao estourar o tempo no Windows, ainda espera a saída fechar (`communicate()` sem limite) — ficava
parado para sempre, sem mensagem. Correção nos dois instaladores: só se roda o `wsl.exe` da instalação real
(`%ProgramFiles%\WSL\wsl.exe`); se ele não existe, o WSL é dado como ausente sem rodar nada. A chamada vai com a
entrada fechada, limite de 30 s e `taskkill /T` nos filhos. No `instalar.ps1`, o `Rodar-Limite` ganhou entrada
fechada, `taskkill /T` e espera de no máximo 5 s pela saída.

**Não reinstala o que já existe** (pedido do usuário, 30/11/2026). Além das conferências dos passos, a parte de
administrador confere de novo antes de cada instalação: recurso do Windows já ligado (`Get-WindowsOptionalFeature`)
é pulado, o msi do WSL só roda se não houver `%ProgramFiles%\WSL\wsl.exe`, e o instalador do Docker Desktop só
roda se o `Docker Desktop.exe` não existir.

**Cancelar:** fechar a janela ou Ctrl+C; rodar de novo continua de onde parou.

**Montar ou atualizar a pasta:** `app\installer\bat\montar.ps1` (só app e scripts) ou `montar.ps1 -GerarPacotes`
(também `docker save` + modelo, pelo Docker do WSL "Ubuntu"). Fontes em `app/installer/bat/`
(`instalar.ps1`, `INSTALAR.bat`, `LEIA-ME.txt`, `montar.ps1`).

**Testado aqui (30/11/2026):** sintaxe no PowerShell 5.1; caminho normal (achou o `adspy` da pasta de
desenvolvimento e parou sem mexer, código 0); `-SemSubir` numa pasta de teste (copiou o app, criou o `.env`,
imagens já presentes, extraiu o modelo); segunda rodada (tudo "já pronto"); atualização de versão (copiou o app,
manteve o `.env`). **Não testado:** PC limpo (instalação do WSL/Docker, `docker load` e reinício).

## Próximo passo: .bat que baixa do GitHub (proposta, 30/11/2026, aguardando decisão)

**Pedido do usuário:** "não é melhor ela baixar no pc do meu github? e eu criar um .bat para verificar apenas o
que falta no pc abrir o programa?"

**Resposta dada:** sim, na maioria dos casos. Ganhos: atualizar é rodar o `.bat` de novo (baixa só o que mudou),
manda-se um arquivo pequeno em vez de 3 GB, e só se baixa o que falta.

**Como seria:**

| Item | De onde viria |
|---|---|
| Código do app | repositório `AbnerSantosss/adspy-adminer` (zip de uma tag ou release) |
| Imagens Docker (~2 GB) | GitHub Container Registry (`ghcr.io`); `docker pull` baixa só as camadas que faltam. O repositório não aceita arquivos acima de 100 MB |
| Docker Desktop | site oficial da Docker, versão fixa (build 247714) e hash conferido |
| WSL | release oficial `microsoft/WSL` 3.0.5, hash conferido |
| Modelo whisper small | Hugging Face (oficial) ou asset da release |

**Ponto em aberto (decisão do usuário):** o repositório é **privado**, então o outro PC precisa de permissão:

- (a) chave (token) só de leitura dentro do `.bat`: simples, mas quem tiver o `.bat` lê o código e vê a chave;
- (b) repositório público só com o programa, sem a wiki: simples, mas qualquer pessoa baixa;
- (c) conta GitHub da pessoa como colaboradora: o mais seguro, com mais passos para ela.

O `.env` e `data/` já estão no `.gitignore`, então senhas e chaves não vão em nenhum caso.

**Internet:** cerca de 3 GB na primeira vez. É mais rápido que o assistente antigo, porque as imagens vêm prontas
em vez de montadas na hora, mas a 600 kB/s, 2 GB levam perto de 1 hora.

**Recomendação:** `.bat` pequeno que confere cada item e baixa só o que falta (GitHub + fontes oficiais) e depois
serve de abridor; a pasta `MinerusAds-Instalador` do pendrive fica como plano B para PC sem internet boa.

## Assistente de instalação (MinerusAds-Setup.exe) — 30/11/2026

**O que o amigo faz:** dois cliques no `MinerusAds-Setup.exe` → (SmartScreen: *Mais informações → Executar
assim mesmo*) → **Avançar → Instalar** → acompanha a página "Preparando o Minerus Ads" → **Concluir** (abre o app).

**O que o assistente faz:**

1. Instala `MinerusAds.exe` e `minerus-ads.ico` em `%USERPROFILE%\MinerusAds` (ou em `AdminerAbner`, se for
   a instalação antiga e a nova não existir). Sem pedir administrador (`PrivilegesRequired=lowest`).
2. Roda o `MinerusAds.exe --progresso <arquivo>` escondido. O `.exe` faz os 7 passos de sempre e grava o passo
   atual num arquivo de texto (estado, passo, total, título, detalhe); o assistente lê a cada 0,4 s e mostra
   "Passo N de 7" e a última linha do Docker. O código de saída volta por um `fim.txt` gravado pelo `cmd`.
3. **Baixa tudo já na instalação:** `docker compose build` (imagens do app e do Playwright), `pull db`
   (postgres:16), `up -d`, alembic, seeds e o **modelo de transcrição** whisper `small` (~470 MB) em
   `app/data/models`, que antes só baixava no primeiro vídeo transcrito.
4. Se o WSL 2 ou o Docker pedirem reinício, o `.exe` sai com **3010**, grava o RunOnce e o assistente oferece
   reiniciar; no login a instalação continua sozinha na janela preta.
5. Atalhos: área de trabalho **Minerus Ads**; Menu Iniciar com **Minerus Ads**, **Fechar o Minerus Ads**
   (`--fechar` = `docker compose down`, os dados ficam), a pasta e o desinstalador.
6. Fim: "Abrir o Minerus Ads agora" (http://127.0.0.1:8000). Se deu erro, mostra a mensagem, o caminho do
   `instalacao.log` e a opção "Tentar de novo agora".
7. **Desinstalar** desliga os contêineres e remove o `.exe` e os atalhos. `.env`, banco e fichas ficam na pasta.

**Mudanças no `instalador.py`:** opções `--progresso`, `--fechar` (e `--silencioso`); comandos longos com saída
lida linha a linha (`rodar_acompanhando`, `BUILDKIT_PROGRESS=plain`); `build` antes do `up` (o `worker-enrich`
usa a imagem do `worker-geral`); a pasta do app é a do próprio `.exe` quando há `unins000.exe` ao lado; o atalho
próprio do `.exe` não é criado quando o assistente instalou; ao abrir no dia a dia pede a coleta
(`POST /api/ops/collect-now`), como o `abrir.cmd`.

**Arte (Avello, `gpt-image-2-codex`):** painel lateral (onda neon, "M" e cartões de vidro) e ícone (quadrado
arredondado com o "M" neon e selo de download). Originais e conversão em `app/installer/arte/`
(`gerar_arte.py` gera os 5 BMP de cada imagem do assistente e o `.ico` de 16 a 256 px). Custo ≈ US$ 0,0324
(R$ 0,18; dólar R$ 5,5704 em 30/11/2026 16:31).

**Como gerar:** `.pp\installeruild.ps1` agora tem 5 etapas; a 5ª chama o `ISCC.exe` do Inno Setup 6.7.3
(instalado por usuário: `winget install -e --id JRSoftware.InnoSetup --version 6.7.3 --scope user`). Saída:
`app\installer\dist\MinerusAds-Setup.exe`. `ISCC /DTeste` gera uma variante que roda com `--sem-subir`, sem
atalhos nem desinstalador, para testar o assistente neste PC sem mexer nos contêineres (o projeto compose
se chama `adspy` nos dois lugares).

**Testado em 30/11/2026:** build completo com o frontend atual; `MinerusAds.exe --progresso ... --sem-subir`
numa pasta de teste (código 0, 7/7, `.env` criado, `compose config` válido); variante `/DTeste` do assistente em
modo `/SILENT` (instalou, rodou o `.exe`, esperou o fim e terminou sem pedir reinício). **Não testado:** o
assistente num PC limpo (WSL, Docker, build e o download do modelo de verdade) e o visual das telas.

## O que o amigo faz (MinerusAds.exe sozinho, modo antigo)

1. Recebe o arquivo `MinerusAds.exe` (cerca de 8 MB) e dá dois cliques.
2. Se o Windows mostrar "O Windows protegeu o computador" (SmartScreen), clica em **Mais informações → Executar assim mesmo**. O executável não é assinado digitalmente; é esperado.
3. Segue as mensagens da janela preta. Em um PC sem nada instalado, a ordem é:
   - pede permissão de administrador para instalar o **WSL 2** → pede para **reiniciar**; ao entrar de novo no Windows o instalador abre sozinho e continua;
   - pede permissão de administrador para baixar e instalar o **Docker Desktop** (~600 MB);
   - abre o Docker Desktop; se aparecer a janela dos termos de uso, clica em **Accept** (não precisa criar conta);
   - monta as imagens e sobe o app (10 a 30 minutos na primeira vez; baixa ~2 GB);
   - abre http://127.0.0.1:8000 no navegador.
4. Depois disso, o atalho **Minerus Ads** na área de trabalho abre o app (é o mesmo `.exe`, que só confere, sobe e abre).

Requisitos que o instalador confere e explica se faltarem: Windows 10 22H2 ou Windows 11, 64 bits;
virtualização ligada na BIOS (VT-x/AMD-V); 20 GB livres no disco; 8 GB de memória (aviso, não bloqueia).

## Onde fica tudo no PC do amigo

| O quê | Caminho |
| :--- | :--- |
| App (código, compose, `.env`, dados, backups) | `C:\Users\<nome>\MinerusAds\app\` |
| Fichas exportadas (`.md`) | `C:\Users\<nome>\MinerusAds\fichas\` |
| Cópia do executável usada pelo atalho | `C:\Users\<nome>\MinerusAds\MinerusAds.exe` |
| Registro do que o instalador fez | `C:\Users\<nome>\MinerusAds\instalacao.log` |
| Versão instalada | `app\VERSAO.txt` (data e hora do build + hash curto do git) |

A variável de ambiente `MINERUS_ADS_DIR` troca a pasta raiz (usada nos testes). A antiga, `ADMINER_ABNER_DIR`,
continua valendo.

### Quem já tinha instalado (antes de 20/11/2026)

A instalação feita com o `AdminerAbner.exe` fica em `C:\Users\<nome>\AdminerAbner\`. Lá estão o `.env`, com a
senha do banco, e os dados. Se o instalador novo criasse a pasta `MinerusAds`, geraria uma senha nova e o
app subiria sem acesso ao banco antigo. Por isso o `MinerusAds.exe` escolhe a pasta nesta ordem:

1. a variável `MINERUS_ADS_DIR`, ou a antiga `ADMINER_ABNER_DIR`;
2. `%USERPROFILE%\AdminerAbner`, se ela existe e `MinerusAds` não;
3. `%USERPROFILE%\MinerusAds`.

Na pasta antiga, o instalador novo também:

- grava a cópia `MinerusAds.exe` e apaga a `AdminerAbner.exe`;
- cria o atalho **Minerus Ads** e apaga o **Adminer Abner**;
- apaga a continuação automática com o nome antigo (`AdminerAbnerInstalador`, no RunOnce), além da nova
  (`MinerusAdsInstalador`).

## O que o instalador faz, passo a passo

| Passo | O que confere | O que faz se faltar |
| :--- | :--- | :--- |
| 1 Windows | 64 bits, compilação ≥ 19045, RAM, disco livre | Para com mensagem clara (versão antiga, disco cheio) |
| 2 Virtualização e WSL 2 | `HypervisorPresent` / `VirtualizationFirmwareEnabled` via CIM; `wsl --status` | Virtualização desligada: explica como ligar na BIOS. WSL ausente: parte elevada roda `wsl --install --no-distribution` (plano B: `dism` nos dois recursos), `wsl --update`, grava RunOnce em HKCU e pede reinício |
| 3 Docker Desktop | `Docker Desktop.exe` em Program Files ou `%LOCALAPPDATA%\Programs\DockerDesktop`; `docker.exe` | Parte elevada: `winget install Docker.DockerDesktop --silent`; se não der, baixa o instalador oficial e roda `install --quiet --accept-license --backend=wsl-2`; adiciona o usuário ao grupo `docker-users` |
| 4 Ligar o Docker | `docker info` | Abre o Docker Desktop e espera até 10 min; detecta "acesso negado" (precisa sair e entrar no Windows) |
| 5 Copiar o app | `VERSAO.txt` instalada × embutida | Extrai o `app_bundle.zip` embutido; apaga e recria só `backend`, `frontend`, `db`, `icone`; **nunca toca `.env` nem `data/`** |
| 6 Configurar | `.env` existe? portas 8000 e `DB_PORT` livres? | Cria o `.env` a partir do `.env.example` com `POSTGRES_PASSWORD` aleatória (32 caracteres) e `COLLECTOR=meta_browser`; para se as portas estiverem ocupadas por outro programa |
| 7 Subir | — | Versão nova ou primeira vez: `docker compose up -d --build`, `alembic upgrade head`, `python -m adspy.seeds` (idempotente). Senão: `docker compose up -d`. Espera `/api/health` 200 por até 5 min |
| Fim | — | Liga o Docker Desktop junto com o Windows (`AutoStart` no `settings-store.json` + HKCU Run), cria o atalho na área de trabalho com o `.ico` do app (`icone/minerus-ads.ico`), abre o navegador |

As partes que exigem administrador rodam em um segundo processo do mesmo `.exe` (`--admin-tarefa wsl|docker`),
aberto com `Start-Process -Verb RunAs`; o resultado volta pelo arquivo `.admin-resultado.json`. O uso diário
não pede UAC.

Opções de linha de comando: `--conferir` (só diagnostica, não altera nada), `--sem-subir` (copia e configura,
valida com `docker compose config`, não mexe no Docker; para testes), `--sem-abrir` (não abre o navegador).

## Como gerar o executável (no PC do Abner)

```powershell
.\app\installer\build.ps1              # compila a interface, monta o zip e gera o .exe
.\app\installer\build.ps1 -PularFrontend   # reaproveita frontend/dist que já existe
```

Saída: `app\installer\dist\MinerusAds.exe` e `MinerusAds-Setup.exe`. O script:

1. roda `npm run build` em `app/frontend` (ou pula);
2. cria `app/installer/.venv` com PyInstaller (venv limpo, porque o Python global tem o pacote `pathlib` antigo que quebra o PyInstaller);
3. `empacotar.py` monta `build/app_bundle.zip` com `backend/` (sem `tests`, caches e `.pyc`), `frontend/dist/`, `db/`, `icone/`, `docker-compose.yml`, `.env.example`, `abrir.cmd`, `tasks.ps1`, `README.md` e `VERSAO.txt` (188 arquivos, ~4 MB);
4. PyInstaller `--onefile --console --icon` com o zip como `--add-data`;
5. ISCC compila `MinerusAds.iss` no assistente `MinerusAds-Setup.exe`.

Para atualizar o app do amigo: gerar um `.exe` novo e mandar. Ao rodar, ele vê que a versão mudou,
troca o código, reconstrói as imagens e roda as migrações; `.env`, banco (volume `pgdata`) e `data/` ficam.

`.venv/`, `build/` e `dist/` do instalador estão no `.gitignore`.

## Decisões

- **Imagens Docker são construídas no PC do amigo**, não embutidas: o `.exe` fica com 7 MB em vez de ~2 GB, e o Docker baixa só o que falta. Custo: a primeira subida demora 10 a 30 min e exige internet.
- **Pasta `%USERPROFILE%\MinerusAds`** (era `AdminerAbner` até 20/11/2026) em vez de Documentos: Documentos costuma ser sincronizado pelo OneDrive, e `data/media` chega a dezenas de GB.
- **`COLLECTOR=meta_browser`** no `.env` gerado: o amigo quer coletar de verdade, não o modo de desenvolvimento.
- **Sem assinatura digital**: SmartScreen vai avisar na primeira execução; antivírus podem marcar executáveis PyInstaller como suspeitos (falso positivo conhecido). Se isso atrapalhar, a alternativa é um instalador Inno Setup ou assinar com certificado.
- **E-mail diário, chave da IA e SMTP** ficam vazios no `.env` do amigo; ele configura pela tela (Configurações → IA) ou editando o `.env`.

## O que foi testado (16/10/2026)

- Build completo no PC do Abner: `AdminerAbner.exe` com 6,9 MB, versão `2026-10-16 15:57 (0ec61c6)`.
- `--conferir` numa pasta de teste: reconheceu Windows 11 (26200), 31,7 GB de RAM, 90 GB livres, hipervisor presente, WSL 2, Docker Desktop (instalação por usuário) e motor 29.7.2.
- `--sem-subir --sem-abrir`: extraiu 188 arquivos, criou `.env` com senha de 32 caracteres e `COLLECTOR=meta_browser`, `docker compose config` validou compose + `.env`. Segunda execução: "já está na versão", `.env` mantido. O atalho real da área de trabalho (que aponta para `abrir.cmd`) ficou intacto.
- **Não testado:** a instalação do WSL e do Docker Desktop em um PC limpo, o reinício com RunOnce e a primeira subida completa (`up --build` + migrate + seed) pelo `.exe`. Os comandos são os mesmos do `tasks.ps1`, já usados todo dia, mas o caminho completo só se prova no PC do amigo. Pedir a ele o `instalacao.log` se algo falhar.

## Troca de nome (20/11/2026)

- Build: `MinerusAds.exe` com 8,3 MB, versão `2026-11-20 01:24 (ffe98a4)`. O `AdminerAbner.exe` antigo foi apagado de `dist/`.
- `--sem-subir --sem-abrir` numa pasta de teste (`MINERUS_ADS_DIR`): copiou o app com `icone/minerus-ads.*`, criou o `.env` e validou o compose.
- Escolha da pasta conferida em 4 casos:
  - só a pasta antiga existe: usa `AdminerAbner`;
  - nenhuma existe: usa `MinerusAds`;
  - as duas existem: usa `MinerusAds`;
  - só `ADMINER_ABNER_DIR` definida: usa a pasta dela.
- **Não testado:** a troca do atalho e do RunOnce numa instalação antiga de verdade. Ela só acontece no PC do amigo, ao rodar o `.exe` novo.
