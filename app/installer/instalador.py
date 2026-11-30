# -*- coding: utf-8 -*-
"""Minerus Ads — instalador e abridor para Windows.

Um único executável que:
  1. confere o Windows (64 bits, versão, memória, disco);
  2. confere a virtualização e o WSL 2 (instala se faltar; pode pedir reinício);
  3. confere o Docker Desktop (baixa e instala se faltar) e o liga;
  4. copia o app embutido para %USERPROFILE%\\MinerusAds\\app (mantém .env e dados);
  5. cria o .env com senha gerada, confere as portas;
  6. sobe os contêineres, cria as tabelas (alembic) e a carga inicial (seeds);
  7. cria o atalho na área de trabalho, liga o Docker junto com o Windows e abre o navegador.

Rodar de novo é seguro: se tudo já estiver instalado, só confere, sobe e abre.

Opções:
  --conferir       só confere o que está faltando, não instala nada
  --sem-subir      copia e configura, mas não mexe no Docker (uso em testes)
  --sem-abrir      não abre o navegador no fim
  --admin-tarefa X uso interno: parte que roda elevada (X = wsl | docker)

Variável de ambiente MINERUS_ADS_DIR (ou a antiga ADMINER_ABNER_DIR) troca a pasta de instalação
(padrão: %USERPROFILE%\\MinerusAds). Quem instalou quando o app se chamava Adminer Abner continua em
%USERPROFILE%\\AdminerAbner, onde estão o .env (senha do banco) e os dados.
"""

from __future__ import annotations

import ctypes
import json
import os
import platform
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import winreg
import zipfile
from datetime import datetime
from pathlib import Path

NOME = "Minerus Ads"
NOME_EXE = "MinerusAds.exe"
# Nome antigo do app (até 19/11/2026). Uma instalação feita com ele continua na pasta antiga,
# porque lá estão o .env (senha do banco) e os dados; trocar de pasta criaria um banco novo e vazio.
NOME_ANTIGO = "Adminer Abner"
NOME_EXE_ANTIGO = "AdminerAbner.exe"
PASTA_ANTIGA = Path.home() / "AdminerAbner"
PASTA_NOVA = Path.home() / "MinerusAds"
RUNONCE_VALOR = "MinerusAdsInstalador"
RUNONCE_VALOR_ANTIGO = "AdminerAbnerInstalador"


def _pasta_raiz() -> Path:
    """Pasta de instalação: a variável de ambiente; a pasta do próprio .exe quando ele foi instalado pelo
    assistente (tem o desinstalador unins000.exe ao lado); senão a pasta antiga (se já existe), senão a nova."""
    escolhida = os.environ.get("MINERUS_ADS_DIR") or os.environ.get("ADMINER_ABNER_DIR")
    if escolhida:
        return Path(escolhida)
    if getattr(sys, "frozen", False):
        pasta_exe = Path(sys.executable).resolve().parent
        if (pasta_exe / "unins000.exe").exists():
            return pasta_exe
    if PASTA_ANTIGA.exists() and not PASTA_NOVA.exists():
        return PASTA_ANTIGA
    return PASTA_NOVA


PASTA_RAIZ = _pasta_raiz()
PASTA_APP = PASTA_RAIZ / "app"
PASTA_FICHAS = PASTA_RAIZ / "fichas"
ARQ_LOG = PASTA_RAIZ / "instalacao.log"
ARQ_VERSAO = PASTA_APP / "VERSAO.txt"
ARQ_RESULTADO_ADMIN = PASTA_RAIZ / ".admin-resultado.json"

URL_APP = "http://127.0.0.1:8000"
URL_SAUDE = URL_APP + "/api/health"
URL_DOCKER_INSTALLER = "https://desktop.docker.com/win/main/amd64/Docker%20Desktop%20Installer.exe"

BUILD_WINDOWS_MINIMO = 19045  # Windows 10 22H2; o Docker Desktop não instala em versões mais antigas
RAM_MINIMA_GB = 8
DISCO_MINIMO_GB = 20

RUNONCE_KEY = r"Software\Microsoft\Windows\CurrentVersion\RunOnce"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


# --------------------------------------------------------------------------- tela e log

class Tela:
    """Escreve na tela e no instalacao.log. Com `progresso` definido (modo assistente), também grava o
    passo atual num arquivo de texto que o assistente Inno Setup lê a cada meio segundo:
    linha 1 estado (rodando | ok | erro | reiniciar), 2 passo, 3 total, 4 título, 5 detalhe."""

    def __init__(self) -> None:
        self._log = None
        self.progresso: Path | None = None
        self._passo = 0
        self._total = 7
        self._titulo = "Preparando"
        self._ultimo_gravado = 0.0
        self.ultimo_erro = ""

    def gravar_progresso(self, detalhe: str, estado: str = "rodando", forcar: bool = True) -> None:
        if not self.progresso:
            return
        agora = time.time()
        if not forcar and agora - self._ultimo_gravado < 0.4:
            return
        self._ultimo_gravado = agora
        limpo = " ".join(detalhe.split())[:300]
        texto = "\n".join([estado, str(self._passo), str(self._total), self._titulo, limpo]) + "\n"
        tmp = self.progresso.with_suffix(".tmp")
        for _ in range(5):
            try:
                tmp.write_text(texto, encoding="utf-8-sig")
                os.replace(tmp, self.progresso)
                return
            except OSError:
                time.sleep(0.1)  # o assistente pode estar lendo o arquivo neste instante

    def abrir_log(self) -> None:
        try:
            PASTA_RAIZ.mkdir(parents=True, exist_ok=True)
            self._log = open(ARQ_LOG, "a", encoding="utf-8")
            self._log.write(f"\n===== {datetime.now():%d/%m/%Y %H:%M:%S} — {' '.join(sys.argv)} =====\n")
        except OSError:
            self._log = None

    def _escreve(self, texto: str) -> None:
        print(texto, flush=True)
        if self._log:
            try:
                self._log.write(texto + "\n")
                self._log.flush()
            except OSError:
                pass

    def passo(self, n: int, total: int, titulo: str) -> None:
        self._passo, self._total, self._titulo = n, total, titulo
        self._escreve(f"\n[{n}/{total}] {titulo}")
        self.gravar_progresso("")

    def ok(self, msg: str) -> None:
        self._escreve(f"   [OK]    {msg}")
        self.gravar_progresso(msg)

    def info(self, msg: str) -> None:
        self._escreve(f"   ...     {msg}")
        self.gravar_progresso(msg)

    def aviso(self, msg: str) -> None:
        self._escreve(f"   [AVISO] {msg}")
        self.gravar_progresso(msg)

    def erro(self, msg: str) -> None:
        self._escreve(f"   [ERRO]  {msg}")
        self.ultimo_erro = msg

    def linha_comando(self, linha: str) -> None:
        """Uma linha de saída de um comando longo (docker compose build): vai ao log e ao detalhe."""
        print(linha, flush=True)
        if self._log:
            try:
                self._log.write(linha + "\n")
                self._log.flush()
            except OSError:
                pass
        if linha.strip():
            self.gravar_progresso(linha, forcar=False)

    def texto(self, msg: str = "") -> None:
        self._escreve(msg)


tela = Tela()


class Parar(Exception):
    """Interrompe a instalação com uma mensagem para o usuário."""


def preparar_console() -> None:
    try:
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
        ctypes.windll.kernel32.SetConsoleCP(65001)
        ctypes.windll.kernel32.SetConsoleTitleW(f"{NOME} — instalador")
    except Exception:
        pass
    for fluxo in (sys.stdout, sys.stderr):
        try:
            fluxo.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def pausar(msg: str = "Pressione Enter para fechar.") -> None:
    if tela.progresso:  # no modo assistente a janela fica escondida: ninguém apertaria Enter
        return
    try:
        input(f"\n{msg}")
    except EOFError:
        pass


# --------------------------------------------------------------------------- utilidades

def recurso(nome: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / nome


def _decodifica(dados: bytes) -> str:
    if not dados:
        return ""
    if b"\x00" in dados[:4]:  # wsl.exe escreve UTF-16
        try:
            return dados.decode("utf-16-le", errors="replace")
        except Exception:
            pass
    for enc in ("utf-8", "cp850", "cp1252"):
        try:
            return dados.decode(enc)
        except UnicodeDecodeError:
            continue
    return dados.decode("utf-8", errors="replace")


def rodar(cmd: list[str], *, cwd: Path | None = None, mostrar: bool = False,
          timeout: float | None = None) -> subprocess.CompletedProcess:
    """Roda um comando. Com mostrar=True a saída vai direto para a tela."""
    flags = 0 if mostrar else subprocess.CREATE_NO_WINDOW
    if mostrar:
        return subprocess.run(cmd, cwd=cwd, timeout=timeout)
    p = subprocess.run(cmd, cwd=cwd, timeout=timeout, capture_output=True, creationflags=flags)
    p.stdout = _decodifica(p.stdout)
    p.stderr = _decodifica(p.stderr)
    return p


def rodar_acompanhando(cmd: list[str], *, cwd: Path | None = None) -> int:
    """Roda um comando longo lendo a saída linha a linha: tela, log e detalhe do assistente."""
    env = dict(os.environ)
    env.setdefault("BUILDKIT_PROGRESS", "plain")
    proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.DEVNULL, env=env, creationflags=subprocess.CREATE_NO_WINDOW)
    assert proc.stdout is not None
    for bruto in iter(proc.stdout.readline, b""):
        tela.linha_comando(_decodifica(bruto).rstrip())
    return proc.wait()


def powershell(script: str, timeout: float | None = 120) -> subprocess.CompletedProcess:
    return rodar(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                  "-Command", script], timeout=timeout)


def eh_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def caminho_proprio() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve()
    return Path(__file__).resolve()


def comando_proprio(args: list[str]) -> list[str]:
    if getattr(sys, "frozen", False):
        return [str(caminho_proprio()), *args]
    return [sys.executable, str(caminho_proprio()), *args]


def rodar_elevado(tarefa: str) -> dict:
    """Relança este programa como administrador para uma tarefa e espera o resultado."""
    try:
        ARQ_RESULTADO_ADMIN.unlink(missing_ok=True)
    except OSError:
        pass
    cmd = comando_proprio(["--admin-tarefa", tarefa])
    exe, *resto = cmd
    lista_args = ",".join(f"'{a}'" for a in resto)
    script = (
        f"$p = Start-Process -FilePath '{exe}' -ArgumentList @({lista_args}) -Verb RunAs -Wait -PassThru; "
        f"exit $p.ExitCode"
    )
    tela.info("O Windows vai pedir permissão de administrador (janela azul). Clique em Sim.")
    p = powershell(script, timeout=None)
    if p.returncode != 0 and not ARQ_RESULTADO_ADMIN.exists():
        if "canceled" in (p.stderr or "").lower() or "cancelad" in (p.stderr or "").lower():
            raise Parar("A permissão de administrador foi negada. Sem ela não dá para instalar "
                        "o WSL ou o Docker Desktop. Rode o instalador de novo e clique em Sim.")
        raise Parar(f"A parte administrativa falhou ({p.stderr.strip() or 'sem detalhes'}). "
                    f"Veja o arquivo {ARQ_LOG}.")
    try:
        return json.loads(ARQ_RESULTADO_ADMIN.read_text(encoding="utf-8"))
    except Exception:
        return {"ok": False, "reiniciar": False, "mensagem": "sem resultado da parte administrativa"}


def gravar_resultado_admin(ok: bool, reiniciar: bool = False, mensagem: str = "") -> None:
    PASTA_RAIZ.mkdir(parents=True, exist_ok=True)
    ARQ_RESULTADO_ADMIN.write_text(
        json.dumps({"ok": ok, "reiniciar": reiniciar, "mensagem": mensagem}, ensure_ascii=False),
        encoding="utf-8",
    )


def baixar(url: str, destino: Path, rotulo: str) -> None:
    pedido = urllib.request.Request(url, headers={"User-Agent": f"{NOME} instalador"})
    with urllib.request.urlopen(pedido, timeout=60) as resp, open(destino, "wb") as saida:
        total = int(resp.headers.get("Content-Length") or 0)
        lido = 0
        ultimo = -1
        while True:
            bloco = resp.read(1024 * 256)
            if not bloco:
                break
            saida.write(bloco)
            lido += len(bloco)
            if total:
                pct = int(lido * 100 / total)
                if pct != ultimo and pct % 5 == 0:
                    ultimo = pct
                    print(f"\r   ...     Baixando {rotulo}: {pct}% ({lido // 1_048_576} MB)", end="", flush=True)
        print()


def porta_livre(porta: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
        try:
            s.bind(("127.0.0.1", porta))
            return True
        except OSError:
            return False


def registrar_runonce(limpar: bool = False) -> None:
    """Faz este instalador abrir sozinho no próximo login (depois de um reinício)."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUNONCE_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if limpar:
                for valor in (RUNONCE_VALOR, RUNONCE_VALOR_ANTIGO):
                    try:
                        winreg.DeleteValue(k, valor)
                    except FileNotFoundError:
                        pass
            else:
                exe = PASTA_RAIZ / NOME_EXE
                alvo = exe if exe.exists() else caminho_proprio()
                winreg.SetValueEx(k, RUNONCE_VALOR, 0, winreg.REG_SZ, f'"{alvo}"')
    except OSError as e:
        tela.aviso(f"Não consegui registrar a continuação automática ({e}). "
                   f"Depois do reinício, abra o {NOME_EXE} de novo.")


def copiar_exe_para_pasta() -> Path | None:
    """Guarda uma cópia do executável na pasta de instalação (vale para o atalho e para o RunOnce)."""
    if not getattr(sys, "frozen", False):
        return None
    origem = caminho_proprio()
    destino = PASTA_RAIZ / NOME_EXE
    try:
        PASTA_RAIZ.mkdir(parents=True, exist_ok=True)
        if origem != destino:
            shutil.copy2(origem, destino)
        antigo = PASTA_RAIZ / NOME_EXE_ANTIGO
        try:
            if antigo.exists() and antigo.resolve() != origem.resolve():
                antigo.unlink()  # cópia do executável com o nome antigo do app
        except OSError:
            pass
        return destino
    except OSError as e:
        tela.aviso(f"Não consegui copiar o executável para {PASTA_RAIZ} ({e}).")
        return origem


# --------------------------------------------------------------------------- 1. Windows

def conferir_windows() -> None:
    if platform.system() != "Windows":
        raise Parar("Este instalador é só para Windows.")
    if platform.machine().upper() not in ("AMD64", "X86_64"):
        raise Parar(f"Processador {platform.machine()} não é suportado pelo Docker Desktop (precisa ser 64 bits Intel/AMD).")
    ver = sys.getwindowsversion()
    nome = "Windows 11" if ver.build >= 22000 else "Windows 10"
    if ver.build < BUILD_WINDOWS_MINIMO:
        raise Parar(f"{nome} compilação {ver.build} é antigo demais. Atualize o Windows (Configurações → "
                    f"Windows Update) até pelo menos o Windows 10 22H2 e rode de novo.")
    tela.ok(f"{nome} (compilação {ver.build}), 64 bits")

    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
    mem = MEMORYSTATUSEX()
    mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
    ram_gb = mem.ullTotalPhys / 1024 ** 3
    if ram_gb < RAM_MINIMA_GB - 0.5:
        tela.aviso(f"Memória: {ram_gb:.1f} GB. O app usa até ~6 GB nos contêineres; com menos de "
                   f"{RAM_MINIMA_GB} GB pode ficar lento ou faltar memória para a coleta.")
    else:
        tela.ok(f"Memória: {ram_gb:.1f} GB")

    uso = shutil.disk_usage(PASTA_RAIZ.drive + "\\" if PASTA_RAIZ.drive else "C:\\")
    livre_gb = uso.free / 1024 ** 3
    if livre_gb < DISCO_MINIMO_GB:
        raise Parar(f"Só há {livre_gb:.0f} GB livres no disco {PASTA_RAIZ.drive}. Precisa de pelo menos "
                    f"{DISCO_MINIMO_GB} GB (Docker ~3 GB, imagens ~4 GB e os vídeos coletados). Libere espaço e rode de novo.")
    tela.ok(f"Disco livre: {livre_gb:.0f} GB")


# --------------------------------------------------------------------------- 2. Virtualização e WSL 2

def virtualizacao_ok() -> tuple[bool, str]:
    p = powershell(
        "$cs=Get-CimInstance Win32_ComputerSystem; $cpu=Get-CimInstance Win32_Processor | Select-Object -First 1; "
        "@{hv=[bool]$cs.HypervisorPresent; fw=$cpu.VirtualizationFirmwareEnabled} | ConvertTo-Json -Compress"
    )
    try:
        d = json.loads(p.stdout.strip() or "{}")
    except json.JSONDecodeError:
        return True, "não foi possível conferir a virtualização; seguindo"
    if d.get("hv"):
        return True, "virtualização ativa (hipervisor presente)"
    if d.get("fw") is False:
        return False, ("a virtualização está DESLIGADA na BIOS/UEFI. Ligue a opção chamada "
                       "Intel VT-x, Intel Virtualization Technology, AMD-V ou SVM Mode na configuração da placa-mãe "
                       "(aperte Del ou F2 ao ligar o PC) e rode o instalador de novo.")
    return True, "virtualização disponível no processador"


def wsl_pronto() -> bool:
    # O C:\Windows\System32\wsl.exe existe mesmo sem o WSL: sem ele, mostra "pressione qualquer tecla
    # para instalar" e fica parado (era o travamento depois de "Virtualização ativa"). Só roda o
    # wsl.exe da instalação real, com a entrada fechada e limite de tempo que mata os filhos.
    wsl = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "WSL" / "wsl.exe"
    if not wsl.exists():
        return False
    try:
        proc = subprocess.Popen([str(wsl), "--version"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError:
        return False
    try:
        return proc.wait(timeout=30) == 0
    except subprocess.TimeoutExpired:
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)
        return False


def tarefa_admin_wsl() -> None:
    """Roda elevado: instala o WSL 2 sem distribuição."""
    wsl = shutil.which("wsl") or r"C:\Windows\System32\wsl.exe"
    tela.info("Instalando o WSL 2 (plataforma de máquina virtual do Windows)...")
    p = rodar([wsl, "--install", "--no-distribution"], mostrar=True, timeout=1800)
    if p.returncode not in (0, 1, 3010):  # 3010 = precisa reiniciar
        # Plano B: ligar os recursos do Windows à mão
        tela.aviso(f"wsl --install devolveu {p.returncode}; ligando os recursos do Windows diretamente...")
        for rec in ("Microsoft-Windows-Subsystem-Linux", "VirtualMachinePlatform"):
            rodar(["dism.exe", "/online", "/enable-feature", f"/featurename:{rec}", "/all", "/norestart"],
                  mostrar=True, timeout=1800)
    try:
        rodar([wsl, "--update"], mostrar=True, timeout=1800)
        rodar([wsl, "--set-default-version", "2"], timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        pass
    gravar_resultado_admin(ok=True, reiniciar=True, mensagem="WSL instalado; é preciso reiniciar o computador.")


# --------------------------------------------------------------------------- 3. Docker Desktop

def docker_desktop_exe() -> Path | None:
    candidatos = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Docker" / "Docker" / "Docker Desktop.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "DockerDesktop" / "Docker Desktop.exe",
    ]
    for c in candidatos:
        if c.exists():
            return c
    return None


def docker_cli() -> str | None:
    achado = shutil.which("docker")
    if achado:
        return achado
    candidatos = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Docker" / "Docker" / "resources" / "bin" / "docker.exe",
        Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "DockerDesktop" / "resources" / "bin" / "docker.exe",
    ]
    for c in candidatos:
        if c.exists():
            return str(c)
    return None


def docker_funciona(docker: str) -> tuple[bool, str]:
    try:
        p = rodar([docker, "info", "--format", "{{.ServerVersion}}"], timeout=40)
    except (OSError, subprocess.TimeoutExpired):
        return False, "sem resposta"
    if p.returncode == 0 and p.stdout.strip():
        return True, p.stdout.strip()
    return False, (p.stderr or p.stdout).strip()


def winget_exe() -> str | None:
    achado = shutil.which("winget")
    if achado:
        return achado
    c = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WindowsApps" / "winget.exe"
    return str(c) if c.exists() else None


def tarefa_admin_docker() -> None:
    """Roda elevado: instala o Docker Desktop (winget ou download direto)."""
    if docker_desktop_exe():
        gravar_resultado_admin(ok=True, mensagem="Docker Desktop já estava instalado.")
        return
    instalado = False
    wg = winget_exe()
    if wg:
        tela.info("Instalando o Docker Desktop pelo winget (pode levar vários minutos)...")
        p = rodar([wg, "install", "-e", "--id", "Docker.DockerDesktop", "--silent",
                   "--accept-package-agreements", "--accept-source-agreements",
                   "--disable-interactivity"], mostrar=True, timeout=3600)
        instalado = docker_desktop_exe() is not None
        if not instalado:
            tela.aviso(f"winget não concluiu (código {p.returncode}); tentando o download direto.")
    if not instalado:
        destino = Path(tempfile.gettempdir()) / "DockerDesktopInstaller.exe"
        tela.info("Baixando o Docker Desktop (cerca de 600 MB)...")
        try:
            baixar(URL_DOCKER_INSTALLER, destino, "Docker Desktop")
        except Exception as e:
            gravar_resultado_admin(ok=False, mensagem=f"Falha ao baixar o Docker Desktop: {e}")
            return
        tela.info("Instalando o Docker Desktop (modo silencioso, pode levar vários minutos)...")
        p = rodar([str(destino), "install", "--quiet", "--accept-license", "--backend=wsl-2"],
                  mostrar=True, timeout=3600)
        instalado = docker_desktop_exe() is not None
        if not instalado:
            gravar_resultado_admin(ok=False, mensagem=f"O instalador do Docker Desktop terminou com código {p.returncode}.")
            return
    # Garante o usuário atual no grupo docker-users (o instalador costuma fazer isso, mas não custa).
    usuario = os.environ.get("USERNAME", "")
    if usuario:
        rodar(["net", "localgroup", "docker-users", usuario, "/add"], timeout=60)
    gravar_resultado_admin(ok=True, mensagem="Docker Desktop instalado.")


def ligar_docker(docker: str, espera_max: int = 600) -> str:
    ok, versao = docker_funciona(docker)
    if ok:
        return versao
    exe = docker_desktop_exe()
    if not exe:
        raise Parar("Não achei o Docker Desktop instalado.")
    tela.info("Ligando o Docker Desktop...")
    try:
        subprocess.Popen([str(exe)], creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    except OSError as e:
        raise Parar(f"Não consegui abrir o Docker Desktop ({e}).")
    tela.info("Se aparecer a janela do Docker pedindo para aceitar os termos de uso, clique em Accept. "
              "Não precisa criar conta nem fazer login (pode fechar ou pular essa parte).")
    inicio = time.time()
    ultimo_erro = ""
    while time.time() - inicio < espera_max:
        time.sleep(5)
        ok, detalhe = docker_funciona(docker)
        if ok:
            print()
            return detalhe
        ultimo_erro = detalhe
        if "access is denied" in detalhe.lower() or "acesso negado" in detalhe.lower():
            raise Parar("O Docker está instalado, mas o seu usuário ainda não tem permissão para usá-lo. "
                        "Saia do Windows e entre de novo (ou reinicie) e abra o instalador outra vez.")
        print(f"\r   ...     Esperando o Docker responder ({int(time.time() - inicio)} s)", end="", flush=True)
    print()
    raise Parar("O Docker Desktop não respondeu em 10 minutos. Abra o Docker Desktop pela barra de tarefas, "
                f"veja se ele mostra algum erro e rode o instalador de novo. Último erro: {ultimo_erro[:200]}")


def ligar_docker_com_windows(exe: Path) -> None:
    """Deixa o Docker Desktop iniciando junto com o Windows (melhor esforço)."""
    try:
        arq = Path(os.environ.get("APPDATA", "")) / "Docker" / "settings-store.json"
        if arq.exists():
            dados = json.loads(arq.read_text(encoding="utf-8") or "{}")
            if dados.get("AutoStart") is not True:
                dados["AutoStart"] = True
                arq.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "Docker Desktop", 0, winreg.REG_SZ, f'"{exe}" -Autostart')
        tela.ok("Docker Desktop configurado para iniciar com o Windows (a coleta diária depende disso)")
    except Exception as e:
        tela.aviso(f"Não consegui ligar o início automático do Docker ({e}). Faça à mão: Docker Desktop → "
                   "Settings → General → Start Docker Desktop when you sign in.")


# --------------------------------------------------------------------------- 4/5. app e .env

def versao_embutida() -> str:
    try:
        with zipfile.ZipFile(recurso("app_bundle.zip")) as z:
            return z.read("VERSAO.txt").decode("utf-8").strip()
    except Exception:
        return "desconhecida"


def versao_instalada() -> str | None:
    try:
        return ARQ_VERSAO.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def extrair_app() -> None:
    pacote = recurso("app_bundle.zip")
    if not pacote.exists():
        raise Parar("O pacote do app não está embutido neste executável (app_bundle.zip ausente). "
                    "Gere o executável de novo com o build.ps1.")
    PASTA_APP.mkdir(parents=True, exist_ok=True)
    PASTA_FICHAS.mkdir(parents=True, exist_ok=True)
    # Só o código é substituído; .env e data/ nunca são tocados.
    for pasta in ("backend", "frontend", "db", "icone"):
        alvo = PASTA_APP / pasta
        if alvo.exists():
            shutil.rmtree(alvo, ignore_errors=True)
    with zipfile.ZipFile(pacote) as z:
        for membro in z.infolist():
            nome = membro.filename.replace("\\", "/")
            if nome.startswith("data/") or nome == ".env" or nome.endswith("/"):
                continue
            destino = PASTA_APP / Path(*nome.split("/"))
            destino.parent.mkdir(parents=True, exist_ok=True)
            with z.open(membro) as fonte, open(destino, "wb") as saida:
                shutil.copyfileobj(fonte, saida)
    (PASTA_APP / "data").mkdir(exist_ok=True)
    tela.ok(f"App copiado para {PASTA_APP} (versão {versao_instalada()})")


def garantir_env() -> dict[str, str]:
    env = PASTA_APP / ".env"
    exemplo = PASTA_APP / ".env.example"
    if not env.exists():
        if not exemplo.exists():
            raise Parar("Faltou o .env.example no pacote do app.")
        linhas = []
        for linha in exemplo.read_text(encoding="utf-8").splitlines():
            chave = linha.split("=", 1)[0].strip() if "=" in linha and not linha.lstrip().startswith("#") else None
            if chave == "POSTGRES_PASSWORD":
                linhas.append(f"POSTGRES_PASSWORD={secrets.token_urlsafe(24)}")
            elif chave == "COLLECTOR":
                linhas.append("COLLECTOR=meta_browser")
            else:
                linhas.append(linha)
        env.write_text("\n".join(linhas) + "\n", encoding="utf-8")
        tela.ok("Arquivo .env criado com senha do banco gerada automaticamente")
    else:
        tela.ok("Arquivo .env já existia; mantido (senha, chaves e e-mail preservados)")
    valores: dict[str, str] = {}
    for linha in env.read_text(encoding="utf-8").splitlines():
        s = linha.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        valores[k.strip()] = v.split(" #", 1)[0].strip()
    return valores


def conferir_portas(docker: str | None, porta_db: int) -> None:
    rodando = False
    if docker:
        p = rodar([docker, "compose", "ps", "-q"], cwd=PASTA_APP, timeout=60)
        rodando = p.returncode == 0 and bool(p.stdout.strip())
    if rodando:
        tela.ok("Contêineres do app já estão de pé")
        return
    ocupadas = [pt for pt in (8000, porta_db) if not porta_livre(pt)]
    if ocupadas:
        raise Parar(f"A(s) porta(s) {', '.join(map(str, ocupadas))} já estão em uso por outro programa. "
                    "O app precisa da 8000 (interface) e da " + str(porta_db) + " (banco). Feche o programa "
                    "que está usando a porta ou mude DB_PORT no arquivo .env e rode de novo.")
    tela.ok(f"Portas 8000 e {porta_db} livres")


# --------------------------------------------------------------------------- 6. subir

def compose(docker: str, *args: str, mostrar: bool = True, timeout: float | None = None) -> int:
    p = rodar([docker, "compose", *args], cwd=PASTA_APP, mostrar=mostrar, timeout=timeout)
    return p.returncode


def esperar_saude(segundos: int = 300) -> bool:
    inicio = time.time()
    while time.time() - inicio < segundos:
        try:
            with urllib.request.urlopen(URL_SAUDE, timeout=4) as r:
                if r.status == 200:
                    print()
                    return True
        except Exception:
            pass
        espera = f"Esperando o app responder ({int(time.time() - inicio)} s)"
        print(f"\r   ...     {espera}", end="", flush=True)
        tela.gravar_progresso(espera)
        time.sleep(3)
    print()
    return False


COMANDO_MODELO = (
    "from faster_whisper import WhisperModel; "
    "WhisperModel('small', device='cpu', compute_type='int8', download_root='/data/models'); "
    "print('modelo de transcricao pronto')"
)


def baixar_modelo_transcricao(docker: str) -> None:
    """Baixa já na instalação o modelo de transcrição (whisper small, ~470 MB) para data/models.
    Sem isso ele seria baixado no primeiro vídeo transcrito."""
    if (PASTA_APP / "data" / "models").exists() and any((PASTA_APP / "data" / "models").rglob("model.bin")):
        tela.ok("Modelo de transcrição já baixado")
        return
    tela.info("Baixando o modelo de transcrição de vídeo (~470 MB)...")
    codigo = rodar_acompanhando([docker, "compose", "run", "--rm", "--no-deps", "worker-geral",
                                 "python", "-c", COMANDO_MODELO], cwd=PASTA_APP)
    if codigo == 0:
        tela.ok("Modelo de transcrição baixado")
    else:
        tela.aviso("Não consegui baixar o modelo de transcrição agora; ele será baixado no primeiro uso.")


def subir(docker: str, primeira_vez_ou_novo: bool) -> None:
    if primeira_vez_ou_novo:
        tela.info("Montando as imagens do app. Na primeira vez isso baixa uns 2 GB e pode levar de 10 a "
                  "30 minutos. Acompanhe abaixo:")
        tela.texto()
        # build antes do up: o worker-enrich usa a imagem do worker-geral e não tem build próprio.
        if rodar_acompanhando([docker, "compose", "build"], cwd=PASTA_APP) != 0:
            raise Parar("docker compose build falhou. Veja o registro. Causas comuns: sem internet, "
                        "antivírus bloqueando o Docker ou disco cheio.")
        tela.info("Baixando a imagem do banco de dados...")
        if rodar_acompanhando([docker, "compose", "pull", "db"], cwd=PASTA_APP) != 0:
            raise Parar("Não consegui baixar a imagem do banco (postgres:16). Confira a internet.")
        tela.info("Subindo os contêineres...")
        if rodar_acompanhando([docker, "compose", "up", "-d"], cwd=PASTA_APP) != 0:
            raise Parar("docker compose up falhou. Veja o registro. Causas comuns: porta ocupada, "
                        "antivírus bloqueando o Docker ou disco cheio.")
        tela.texto()
        tela.info("Criando/atualizando as tabelas do banco...")
        if compose(docker, "run", "--rm", "api", "alembic", "upgrade", "head") != 0:
            raise Parar("A criação das tabelas (alembic upgrade head) falhou. Veja as mensagens acima.")
        tela.info("Gravando a carga inicial (regras, filtros, palavras-chave)...")
        if compose(docker, "run", "--rm", "api", "python", "-m", "adspy.seeds") != 0:
            raise Parar("A carga inicial (adspy.seeds) falhou. Veja as mensagens acima.")
        baixar_modelo_transcricao(docker)
    else:
        tela.info("Subindo os contêineres...")
        if compose(docker, "up", "-d") != 0:
            raise Parar("docker compose up falhou. Veja as mensagens acima.")
    if not esperar_saude():
        raise Parar(f"Os contêineres subiram, mas o app não respondeu em {URL_SAUDE}. "
                    f"Rode em {PASTA_APP}: docker compose logs api --tail 100")
    tela.ok(f"App respondendo em {URL_APP}")


# --------------------------------------------------------------------------- 7. atalho

def pasta_conhecida(guid: str) -> Path | None:
    """Pasta especial do Windows (Desktop, Documentos) respeitando OneDrive."""
    try:
        class GUID(ctypes.Structure):
            _fields_ = [("Data1", ctypes.c_ulong), ("Data2", ctypes.c_ushort), ("Data3", ctypes.c_ushort),
                        ("Data4", ctypes.c_ubyte * 8)]
        g = GUID()
        ctypes.windll.ole32.CLSIDFromString(ctypes.c_wchar_p(guid), ctypes.byref(g))
        ptr = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(ptr)) == 0:
            caminho = Path(ptr.value)
            ctypes.windll.ole32.CoTaskMemFree(ptr)
            return caminho
    except Exception:
        pass
    return None


def criar_atalho(exe: Path) -> None:
    desktop = pasta_conhecida("{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}") or (Path.home() / "Desktop")
    lnk = desktop / f"{NOME}.lnk"
    icone = PASTA_APP / "icone" / "minerus-ads.ico"
    script = (
        f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{lnk}'); "
        f"$s.TargetPath='{exe}'; $s.WorkingDirectory='{PASTA_RAIZ}'; "
        f"$s.Description='Abre o {NOME} (confere o Docker, sobe o app e abre o navegador)'; "
        + (f"$s.IconLocation='{icone},0'; " if icone.exists() else "")
        + "$s.Save()"
    )
    p = powershell(script)
    if p.returncode == 0 and lnk.exists():
        tela.ok(f"Atalho criado na área de trabalho: {lnk.name}")
        antigo = desktop / f"{NOME_ANTIGO}.lnk"
        try:
            if antigo.exists():
                antigo.unlink()
                tela.ok(f"Atalho com o nome antigo removido: {antigo.name}")
        except OSError:
            pass
    else:
        tela.aviso(f"Não consegui criar o atalho ({(p.stderr or '').strip()[:120]}). Abra pelo {exe}.")


# --------------------------------------------------------------------------- fluxo principal

def tarefa_admin(nome: str) -> int:
    preparar_console()
    tela.abrir_log()
    tela.texto(f"=== {NOME} — parte administrativa: {nome} ===")
    try:
        if nome == "wsl":
            tarefa_admin_wsl()
        elif nome == "docker":
            tarefa_admin_docker()
        else:
            gravar_resultado_admin(ok=False, mensagem=f"tarefa desconhecida: {nome}")
            return 2
    except Exception as e:  # noqa: BLE001
        gravar_resultado_admin(ok=False, mensagem=f"{type(e).__name__}: {e}")
        tela.erro(str(e))
        time.sleep(8)
        return 1
    return 0


def main() -> int:
    args = sys.argv[1:]
    if "--admin-tarefa" in args:
        i = args.index("--admin-tarefa")
        return tarefa_admin(args[i + 1] if i + 1 < len(args) else "")

    preparar_console()
    if "--fechar" in args:
        return fechar_app()
    so_conferir = "--conferir" in args
    sem_subir = "--sem-subir" in args
    sem_abrir = "--sem-abrir" in args
    if "--progresso" in args:  # chamado pelo assistente (MinerusAds-Setup.exe), com a janela escondida
        i = args.index("--progresso")
        if i + 1 < len(args):
            tela.progresso = Path(args[i + 1])
        sem_abrir = True

    PASTA_RAIZ.mkdir(parents=True, exist_ok=True)
    tela.abrir_log()
    registrar_runonce(limpar=True)
    try:
        codigo = _instalar_ou_abrir(so_conferir, sem_subir, sem_abrir)
    except BaseException:
        tela.gravar_progresso("Erro inesperado; veja o instalacao.log", estado="erro")
        raise
    if tela.progresso:
        estado = {0: "ok", CODIGO_REINICIAR: "reiniciar"}.get(codigo, "erro")
        tela.gravar_progresso(tela.ultimo_erro if estado == "erro" else "", estado=estado)
    return codigo


CODIGO_REINICIAR = 3010  # código padrão do Windows para "instalado, falta reiniciar"


def fechar_app() -> int:
    """Desliga os contêineres (o mesmo que o fechar.cmd, sem desligar o WSL). Os dados ficam."""
    tela.abrir_log()
    docker = docker_cli()
    if not docker or not (PASTA_APP / "docker-compose.yml").exists():
        tela.texto("Nada para fechar.")
        return 0
    ok, _ = docker_funciona(docker)
    if not ok:
        tela.texto("O Docker já está desligado; nada para fechar.")
        return 0
    tela.texto(f"Fechando o {NOME} (os dados ficam guardados)...")
    compose(docker, "down", timeout=300)
    tela.texto("Fechado.")
    if not tela.progresso and "--silencioso" not in sys.argv:
        time.sleep(3)
    return 0


def pedir_coleta() -> None:
    """Pede uma coleta logo ao abrir (o abrir.cmd faz o mesmo). Falha aqui não é problema."""
    try:
        req = urllib.request.Request(URL_APP + "/api/ops/collect-now", data=b"", method="POST")
        urllib.request.urlopen(req, timeout=10).close()
        tela.ok("Coleta do dia pedida")
    except Exception:  # noqa: BLE001
        pass


def _instalar_ou_abrir(so_conferir: bool, sem_subir: bool, sem_abrir: bool) -> int:

    tela.texto(f"=== {NOME} — instalador e abridor ===")
    tela.texto(f"Pasta do app: {PASTA_RAIZ}   |   versão do pacote: {versao_embutida()}")
    if so_conferir:
        tela.texto("Modo conferir: nada será instalado ou alterado.")
    total = 7
    exe_local = copiar_exe_para_pasta()

    try:
        # 1 ------------------------------------------------------------------
        tela.passo(1, total, "Conferindo o Windows")
        conferir_windows()

        # 2 ------------------------------------------------------------------
        tela.passo(2, total, "Conferindo a virtualização e o WSL 2")
        ok_virt, msg_virt = virtualizacao_ok()
        if not ok_virt:
            raise Parar("Virtualização: " + msg_virt)
        tela.ok(msg_virt.capitalize())
        if wsl_pronto():
            tela.ok("WSL 2 instalado")
        elif so_conferir:
            tela.aviso("WSL 2 não está instalado (o instalador cuida disso)")
        else:
            tela.info("WSL 2 não encontrado. Vou instalar; isso precisa de administrador e de um reinício.")
            r = rodar_elevado("wsl")
            if not r.get("ok"):
                raise Parar("Instalação do WSL falhou: " + r.get("mensagem", "sem detalhes"))
            if r.get("reiniciar"):
                registrar_runonce()
                tela.texto()
                tela.texto("O WSL 2 foi instalado. REINICIE O COMPUTADOR. Ao entrar de novo no Windows, este "
                           "instalador abre sozinho e continua de onde parou.")
                tela.texto(f"(Se não abrir, rode {exe_local or caminho_proprio()})")
                pausar("Pressione Enter para fechar e depois reinicie o computador.")
                return CODIGO_REINICIAR if tela.progresso else 0

        # 3 ------------------------------------------------------------------
        tela.passo(3, total, "Conferindo o Docker Desktop")
        docker = docker_cli()
        if docker and docker_desktop_exe():
            tela.ok(f"Docker Desktop instalado ({docker_desktop_exe()})")
        elif so_conferir:
            tela.aviso("Docker Desktop não está instalado (o instalador baixa e instala)")
        else:
            tela.info("Docker Desktop não encontrado. Vou baixar e instalar (precisa de administrador).")
            r = rodar_elevado("docker")
            if not r.get("ok"):
                raise Parar("Instalação do Docker Desktop falhou: " + r.get("mensagem", "sem detalhes") +
                            f"\n   Você pode instalar à mão em https://www.docker.com/products/docker-desktop/ "
                            f"e rodar este instalador de novo.")
            docker = docker_cli()
            if not docker and tela.progresso:
                registrar_runonce()
                tela.texto("Docker Desktop instalado; falta reiniciar o computador para ele aparecer.")
                return CODIGO_REINICIAR
            if not docker:
                registrar_runonce()
                raise Parar("O Docker Desktop foi instalado, mas o comando docker ainda não aparece. "
                            "Reinicie o computador; o instalador continua sozinho ao entrar.")
            tela.ok("Docker Desktop instalado")

        if so_conferir:
            if docker:
                ok, detalhe = docker_funciona(docker)
                tela.ok(f"Docker ligado (motor {detalhe})") if ok else tela.aviso("Docker instalado mas desligado")
            tela.texto()
            tela.texto("Conferência terminada. Rode sem --conferir para instalar o que faltar.")
            pausar()
            return 0

        # 4 ------------------------------------------------------------------
        tela.passo(4, total, "Ligando o Docker")
        if sem_subir:
            tela.aviso("--sem-subir: não vou ligar o Docker nem subir contêineres")
        else:
            versao_motor = ligar_docker(docker)
            tela.ok(f"Docker respondendo (motor {versao_motor})")

        # 5 ------------------------------------------------------------------
        tela.passo(5, total, "Copiando o app")
        nova = versao_embutida()
        atual = versao_instalada()
        precisa_construir = atual != nova or not (PASTA_APP / "docker-compose.yml").exists()
        if precisa_construir:
            if atual:
                tela.info(f"Atualizando da versão {atual} para {nova}")
            extrair_app()
        else:
            tela.ok(f"App já está na versão {atual}; nada a copiar")

        # 6 ------------------------------------------------------------------
        tela.passo(6, total, "Configurando")
        valores = garantir_env()
        try:
            porta_db = int(valores.get("DB_PORT") or 5455)
        except ValueError:
            porta_db = 5455
        if not sem_subir:
            conferir_portas(docker, porta_db)

        # 7 ------------------------------------------------------------------
        tela.passo(7, total, "Subindo o app")
        if sem_subir:
            p = rodar([docker, "compose", "config", "--quiet"], cwd=PASTA_APP, timeout=120) if docker else None
            if p is not None and p.returncode == 0:
                tela.ok("docker-compose.yml e .env válidos (conferido com docker compose config)")
            elif p is not None:
                raise Parar("docker compose config reclamou: " + (p.stderr or p.stdout).strip()[:400])
            else:
                tela.aviso("Sem docker para validar o compose")
        else:
            subir(docker, primeira_vez_ou_novo=precisa_construir)

        # fim ----------------------------------------------------------------
        tela.texto()
        exe_docker = docker_desktop_exe()
        if exe_docker and not sem_subir:
            ligar_docker_com_windows(exe_docker)
        instalado_pelo_assistente = (PASTA_RAIZ / "unins000.exe").exists()
        if exe_local and not sem_subir and not instalado_pelo_assistente:
            criar_atalho(exe_local)  # com o assistente, os atalhos são dele
        if not sem_subir and not precisa_construir:
            pedir_coleta()
        tela.texto()
        if sem_subir:
            tela.texto("PRONTO (teste): app copiado e configurado; nada foi subido no Docker.")
            return 0
        tela.texto(f"PRONTO. O {NOME} está no ar em {URL_APP}")
        tela.texto(f"Fichas exportadas: {PASTA_FICHAS}   |   dados e backups: {PASTA_APP / 'data'}")
        tela.texto("A coleta roda sozinha todo dia das 08:00 às 23:00, desde que o PC esteja ligado e o Docker aberto.")
        if not sem_abrir and not sem_subir:
            try:
                os.startfile(URL_APP)  # type: ignore[attr-defined]
            except OSError:
                pass
        tela.texto("\nEsta janela fecha sozinha em 15 segundos.")
        if not tela.progresso:
            time.sleep(15)
        return 0

    except Parar as e:
        tela.texto()
        tela.erro(str(e))
        tela.texto(f"\nRegistro completo em: {ARQ_LOG}")
        pausar()
        return 1
    except KeyboardInterrupt:
        tela.texto("\nInterrompido pelo usuário.")
        return 130
    except Exception as e:  # noqa: BLE001
        tela.texto()
        tela.erro(f"Erro inesperado: {type(e).__name__}: {e}")
        import traceback
        tela.texto(traceback.format_exc())
        tela.texto(f"Registro completo em: {ARQ_LOG}")
        pausar()
        return 1


if __name__ == "__main__":
    sys.exit(main())
