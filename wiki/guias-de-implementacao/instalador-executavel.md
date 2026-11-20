---
tipo: guia
criado: 2026-10-16
atualizado: 2026-11-20
tags: [app, instalador, executavel, distribuicao, docker, windows, pyinstaller]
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

---

## O que o amigo faz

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

Saída: `app\installer\dist\MinerusAds.exe`. O script:

1. roda `npm run build` em `app/frontend` (ou pula);
2. cria `app/installer/.venv` com PyInstaller (venv limpo, porque o Python global tem o pacote `pathlib` antigo que quebra o PyInstaller);
3. `empacotar.py` monta `build/app_bundle.zip` com `backend/` (sem `tests`, caches e `.pyc`), `frontend/dist/`, `db/`, `icone/`, `docker-compose.yml`, `.env.example`, `abrir.cmd`, `tasks.ps1`, `README.md` e `VERSAO.txt` (188 arquivos, ~4 MB);
4. PyInstaller `--onefile --console --icon` com o zip como `--add-data`.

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
