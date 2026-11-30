# Instalador do Minerus Ads (chamado pelo INSTALAR.bat e pelos atalhos).
# Confere cada item e só instala o que falta. Tudo vem da pasta "pacotes", ao lado do INSTALAR.bat:
#   imagens.tar.gz              imagens Docker do app já montadas (docker load, sem internet)
#   modelo-whisper-small.tar    modelo de transcrição de vídeo
#   DockerDesktopInstaller.exe  instalador oficial do Docker Desktop
#   wsl.x64.msi                 instalador oficial do WSL 2
# Para cancelar: fechar a janela ou Ctrl+C. Rodar de novo continua de onde parou.
#
# Modos:  (nenhum) instala/confere e abre   -Abrir  uso do dia a dia (atalho)   -Fechar  desliga o app
#         -Tarefa admin  parte que roda como administrador (WSL e Docker Desktop)
# Testes: -Raiz <pasta> instala em outra pasta; -SemAtalhos não cria atalhos;
#         -SemSubir confere e copia tudo, mas não liga os contêineres (nem olha outras instalações).

param(
    [switch]$Abrir,
    [switch]$Fechar,
    [string]$Tarefa = "",
    [switch]$FazerWsl,
    [switch]$FazerDocker,
    [string]$Usuario = "",
    [string]$Pacotes = "",
    [string]$MsiWsl = "",
    [string]$InstDocker = "",
    [string]$Raiz = "",
    [switch]$SemAtalhos,
    [switch]$SemSubir
)

$ErrorActionPreference = "Continue"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}

$NOME = "Minerus Ads"
$PROJETO = "adspy"                       # nome do projeto no docker-compose.yml (name: adspy)
$IMAGENS = @("adspy-api", "adspy-worker-geral", "adspy-worker-coleta", "postgres:16")
$URL_APP = "http://127.0.0.1:8000"
$REINICIAR = 3010
$TOTAL = 8

# Sem a pasta "pacotes" (kit pequeno enviado pela internet), os instaladores do WSL e do Docker Desktop são
# baixados das fontes oficiais, com versão fixa, e conferidos pelo SHA-256 antes de rodar.
$DOWNLOADS = @{
    "wsl.x64.msi" = @{
        Url  = "https://github.com/microsoft/WSL/releases/download/3.0.5/wsl.3.0.5.0.x64.msi"
        Sha  = "2313EFC5873E3F8552F42E77F950FABD913C0289078FA89D2100F3421A525EAA"
        Nome = "WSL 3.0.5 (Microsoft, ~350 MB)"
    }
    "DockerDesktopInstaller.exe" = @{
        Url  = "https://desktop.docker.com/win/main/amd64/247714/Docker%20Desktop%20Installer.exe"
        Sha  = "A0B3689ECAB384BD17DB0D34C1AE4C9FF84E3923A309473D42E1D4C7B930A492"
        Nome = "Docker Desktop 4.101.0 (Docker Inc, ~580 MB)"
    }
}

if (-not $Raiz) {
    # Quem instalou quando o app se chamava Adminer Abner continua na pasta antiga (lá estão o .env e os dados).
    $antiga = Join-Path $env:USERPROFILE "AdminerAbner"
    $Raiz = if ((Test-Path (Join-Path $antiga "app\.env")) -and -not (Test-Path (Join-Path $env:USERPROFILE "MinerusAds\app\.env"))) { $antiga }
            else { Join-Path $env:USERPROFILE "MinerusAds" }
}
$App = Join-Path $Raiz "app"
$Fichas = Join-Path $Raiz "fichas"
$Log = Join-Path $Raiz "instalacao.log"
$MarcaBanco = Join-Path $Raiz "banco-criado.txt"
$MarcaImagens = Join-Path $Raiz "imagens-carregadas.txt"
$ArqPacotes = Join-Path $Raiz "pacotes.txt"

# Rodando da pasta do instalador (INSTALAR.bat, app\, pacotes\, instalador\instalar.ps1)?
$Origem = Split-Path -Parent $PSScriptRoot
$DoPacote = (Test-Path (Join-Path $Origem "INSTALAR.bat")) -and (Test-Path (Join-Path $Origem "app\docker-compose.yml"))
if (-not $Pacotes) {
    if ($DoPacote -and (Test-Path (Join-Path $Origem "pacotes"))) { $Pacotes = Join-Path $Origem "pacotes" }
    elseif (Test-Path $ArqPacotes) { $Pacotes = ([IO.File]::ReadAllText($ArqPacotes)).Trim() }
}
if ($Pacotes -and -not (Test-Path $Pacotes)) { $Pacotes = "" }

$script:Docker = $null
$script:JaTinha = New-Object System.Collections.Generic.List[string]
$script:Instalado = New-Object System.Collections.Generic.List[string]

# ------------------------------------------------------------------ saída na tela e no registro

function Registrar([string]$t) {
    try { Add-Content -Path $Log -Value ("{0:dd/MM HH:mm:ss}  {1}" -f (Get-Date), $t) -Encoding UTF8 } catch {}
}
function Passo([int]$n, [string]$t) {
    Write-Host ""
    Write-Host "[$n/$TOTAL] $t" -ForegroundColor Cyan
    Registrar "[$n/$TOTAL] $t"
}
function Ok([string]$t)    { Write-Host "      OK   $t" -ForegroundColor Green; Registrar "OK   $t" }
function Info([string]$t)  { Write-Host "      ...  $t"; Registrar "...  $t" }
function Aviso([string]$t) { Write-Host "      !    $t" -ForegroundColor Yellow; Registrar "AVISO $t" }
function Parar([string]$t) { throw "PARAR|$t" }

function JaTinha([string]$item)   { $script:JaTinha.Add($item) }
function Instalou([string]$item)  { $script:Instalado.Add($item) }

# ------------------------------------------------------------------ comandos

# Roda um programa com limite de tempo e devolve código, saída e erro (sem travar se ele não responder).
function Rodar-Limite([string]$exe, [string]$argumentos, [int]$segundos = 60) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $exe
    $psi.Arguments = $argumentos
    $psi.UseShellExecute = $false
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.RedirectStandardInput = $true   # entrada fechada: um "pressione qualquer tecla" não fica esperando
    $psi.CreateNoWindow = $true
    try { $p = [System.Diagnostics.Process]::Start($psi) }
    catch { return @{ Codigo = -2; Saida = ""; Erro = $_.Exception.Message } }
    try { $p.StandardInput.Close() } catch {}
    $o = $p.StandardOutput.ReadToEndAsync()
    $e = $p.StandardError.ReadToEndAsync()
    if (-not $p.WaitForExit($segundos * 1000)) {
        taskkill.exe /PID $p.Id /T /F 2>&1 | Out-Null   # mata também os processos filhos
        return @{ Codigo = -1; Saida = ""; Erro = "sem resposta em $segundos s" }
    }
    # Um processo filho pode segurar a saída aberta: não espera por ela mais que 5 s.
    $saida = if ($o.Wait(5000)) { $o.Result } else { "" }
    $erro = if ($e.Wait(5000)) { $e.Result } else { "" }
    return @{ Codigo = $p.ExitCode; Saida = $saida; Erro = $erro }
}

# WSL instalado de verdade? O C:\Windows\System32\wsl.exe existe mesmo sem o WSL: é um atalho que,
# sem o WSL, mostra "pressione qualquer tecla para instalar" e fica parado. Por isso só roda o
# wsl.exe da instalação real (Arquivos de Programas\WSL), com limite de tempo.
function Wsl-Instalado {
    $exe = Join-Path $env:ProgramFiles "WSL\wsl.exe"
    if (-not (Test-Path $exe)) { return $false }
    $r = Rodar-Limite $exe "--version" 30
    return ($r.Codigo -eq 0)
}

# Devolve o caminho do instalador: o da pasta "pacotes" ou, sem ela, baixado (com retomada) e conferido.
function Obter-Pacote([string]$arquivo) {
    if ($Pacotes -and (Test-Path (Join-Path $Pacotes $arquivo))) { return (Join-Path $Pacotes $arquivo) }
    $d = $DOWNLOADS[$arquivo]
    $pasta = Join-Path $Raiz "downloads"
    New-Item -ItemType Directory -Force -Path $pasta | Out-Null
    $destino = Join-Path $pasta $arquivo
    if ((Test-Path $destino) -and ((Get-FileHash $destino -Algorithm SHA256).Hash -eq $d.Sha)) {
        Info "$($d.Nome): já baixado antes."; return $destino
    }
    $parte = "$destino.part"
    Info "Baixando $($d.Nome). Se a internet cair, rode de novo: continua de onde parou."
    for ($t = 1; $t -le 3; $t++) {
        curl.exe -L --fail --retry 3 -C - --progress-bar -o "$parte" "$($d.Url)"
        if ($LASTEXITCODE -eq 0) { break }
        Aviso "O download parou (código $LASTEXITCODE); tentativa $t de 3."
    }
    if (-not (Test-Path $parte)) { Parar "Não consegui baixar $($d.Nome). Confira a internet e rode de novo." }
    $hash = (Get-FileHash $parte -Algorithm SHA256).Hash
    if ($hash -ne $d.Sha) {
        Remove-Item $parte -Force
        Parar "O arquivo baixado de $($d.Nome) não confere (SHA-256 diferente) e foi apagado. Rode de novo."
    }
    Move-Item $parte $destino -Force
    Ok "$($d.Nome): baixado e conferido (SHA-256)."
    return $destino
}

function Recurso-Ligado([string]$nome) {
    try { return ((Get-WindowsOptionalFeature -Online -FeatureName $nome -ErrorAction Stop).State -eq "Enabled") }
    catch { return $false }
}

# Roda mostrando a saída na tela (recuada) e no registro. Devolve o código de saída.
function Rodar-Mostrando([string]$exe, [string[]]$argumentos) {
    & $exe @argumentos 2>&1 | ForEach-Object { $l = "$_"; Write-Host "           $l" -ForegroundColor DarkGray; Registrar "     $l" }
    return $LASTEXITCODE
}

function Compose([string[]]$argumentos) {
    Push-Location $App
    try { return (Rodar-Mostrando $script:Docker (@("compose") + $argumentos)) } finally { Pop-Location }
}

# ------------------------------------------------------------------ WSL e Docker

function Achar-Docker {
    $c = Get-Command docker -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($c) { return $c.Source }
    foreach ($x in @("$env:ProgramFiles\Docker\Docker\resources\bin\docker.exe",
                     "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe")) {
        if (Test-Path $x) { return $x }
    }
    return $null
}

function Achar-DockerDesktop {
    foreach ($x in @("$env:ProgramFiles\Docker\Docker\Docker Desktop.exe",
                     "$env:LOCALAPPDATA\Programs\DockerDesktop\Docker Desktop.exe")) {
        if (Test-Path $x) { return $x }
    }
    return $null
}

function Docker-Funciona {
    if (-not $script:Docker) { return $false }
    $r = Rodar-Limite $script:Docker "info --format {{.ServerVersion}}" 40
    return ($r.Codigo -eq 0 -and $r.Saida.Trim().Length -gt 0)
}

function Normalizar([string]$c) {
    $c = ($c -split ',')[0].Trim().Replace('\', '/').ToLower()
    if ($c -match '^/mnt/([a-z])/(.*)$') { $c = $Matches[1] + ':/' + $Matches[2] }
    return $c
}

# Outra cópia do app (por exemplo a de desenvolvimento) usando o mesmo projeto "adspy"?
function Instalacao-Em-Outra-Pasta {
    $r = Rodar-Limite $script:Docker "compose ls --all --format json" 60
    if ($r.Codigo -ne 0 -or -not $r.Saida.Trim()) { return $null }
    try { $lista = $r.Saida | ConvertFrom-Json } catch { return $null }
    $nosso = Normalizar (Join-Path $App "docker-compose.yml")
    foreach ($p in @($lista)) {
        if ($p.Name -eq $PROJETO -and $p.ConfigFiles -and ((Normalizar $p.ConfigFiles) -ne $nosso)) { return $p.ConfigFiles }
    }
    return $null
}

function Porta-Ocupada([int]$porta) {
    return [bool](Get-NetTCPConnection -State Listen -LocalPort $porta -ErrorAction SilentlyContinue)
}

function Registrar-Continuacao {
    $alvo = if ($DoPacote) { Join-Path $Origem "INSTALAR.bat" } else { Join-Path $Raiz "Abrir Minerus Ads.bat" }
    Set-ItemProperty -Path "HKCU:\Software\Microsoft\Windows\CurrentVersion\RunOnce" -Name "MinerusAdsInstalar" `
        -Value ("cmd.exe /c `"`"" + $alvo + "`"`"")
}

function Pedir-Reinicio([string]$motivo) {
    Registrar-Continuacao
    Write-Host ""
    Write-Host "  $motivo" -ForegroundColor Yellow
    Write-Host "  Depois do reinício, ao entrar no Windows, a instalação continua sozinha." -ForegroundColor Yellow
    if ($DoPacote) { Write-Host "  (Se a pasta do instalador estiver num pendrive, deixe-o conectado.)" -ForegroundColor Yellow }
    Registrar "Reinício pedido: $motivo"
    $r = Read-Host "  Reiniciar agora? (S/N)"
    if ($r -match '^[sS]') { shutdown.exe /r /t 5 /c "Minerus Ads: reinício para terminar a instalação" | Out-Null }
    exit $REINICIAR
}

# ------------------------------------------------------------------ parte de administrador

function Tarefa-Admin {
    $codigo = 0
    Write-Host "Minerus Ads - instalando como administrador" -ForegroundColor Cyan
    if ($FazerWsl) {
        foreach ($rec in @("VirtualMachinePlatform", "Microsoft-Windows-Subsystem-Linux")) {
            if (Recurso-Ligado $rec) { Write-Host "Recurso do Windows $rec já estava ligado."; continue }
            Write-Host "Ligando o recurso do Windows $rec..."
            $p = Start-Process dism.exe -ArgumentList "/online /enable-feature /featurename:$rec /all /norestart" -Wait -PassThru -NoNewWindow
            if ($p.ExitCode -eq $REINICIAR) { $codigo = $REINICIAR }
            elseif ($p.ExitCode -ne 0) { Write-Host "  dism devolveu $($p.ExitCode)" -ForegroundColor Yellow }
        }
        $msi = if ($MsiWsl) { $MsiWsl } elseif ($Pacotes) { Join-Path $Pacotes "wsl.x64.msi" } else { "" }
        if (Wsl-Instalado) {
            Write-Host "O WSL já estava instalado; não reinstala."
        } elseif ($msi -and (Test-Path $msi)) {
            Write-Host "Instalando o WSL 2 a partir do pacote..."
            $p = Start-Process msiexec.exe -ArgumentList "/i `"$msi`" /qn /norestart" -Wait -PassThru
            if ($p.ExitCode -eq $REINICIAR) { $codigo = $REINICIAR }
            elseif ($p.ExitCode -ne 0 -and $p.ExitCode -ne 1638) {   # 1638 = já havia uma versão instalada
                Write-Host "  O instalador do WSL falhou (código $($p.ExitCode))." -ForegroundColor Red; exit 1
            }
        } else {
            Write-Host "Pacote do WSL não encontrado; instalando pela internet..."
            wsl.exe --install --no-distribution
            $codigo = $REINICIAR
        }
    }
    if ($FazerDocker) {
        $inst = if ($InstDocker) { $InstDocker } elseif ($Pacotes) { Join-Path $Pacotes "DockerDesktopInstaller.exe" } else { "" }
        if (Achar-DockerDesktop) {
            Write-Host "O Docker Desktop já estava instalado; não reinstala."
        } elseif ($inst -and (Test-Path $inst)) {
            Write-Host "Instalando o Docker Desktop a partir do pacote (5 a 10 minutos)..."
            $p = Start-Process $inst -ArgumentList "install --quiet --accept-license --backend=wsl-2" -Wait -PassThru
            Write-Host "  instalador do Docker terminou com código $($p.ExitCode)"
        } else {
            Write-Host "Pacote do Docker Desktop não encontrado; instalando pelo winget..."
            winget install -e --id Docker.DockerDesktop --silent --accept-package-agreements --accept-source-agreements
        }
        if (-not (Achar-DockerDesktop)) { Write-Host "O Docker Desktop não foi instalado." -ForegroundColor Red; exit 1 }
        if ($Usuario) { net.exe localgroup docker-users "$Usuario" /add 2>&1 | Out-Null }
        $codigo = $REINICIAR   # o grupo docker-users só vale depois de entrar de novo no Windows
    }
    exit $codigo
}

# ------------------------------------------------------------------ passos

function Passo-Requisitos {
    Passo 1 "Requisitos do computador"
    if (-not [Environment]::Is64BitOperatingSystem) { Parar "O Windows precisa ser de 64 bits." }
    $build = [Environment]::OSVersion.Version.Build
    if ($build -lt 19045) { Parar "Windows antigo demais (build $build). O Docker precisa do Windows 10 22H2 ou do Windows 11. Atualize pelo Windows Update e rode de novo." }
    $cs = Get-CimInstance Win32_ComputerSystem
    $cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
    $ram = [math]::Round($cs.TotalPhysicalMemory / 1GB)
    $script:Hipervisor = [bool]$cs.HypervisorPresent
    if (-not $script:Hipervisor -and $cpu.VirtualizationFirmwareEnabled -eq $false) {
        Parar ("A virtualização está DESLIGADA na BIOS. Ligue a opção Intel VT-x / Intel Virtualization Technology / AMD-V / SVM Mode " +
               "na configuração da placa-mãe (tecla Del ou F2 ao ligar o PC) e rode de novo.")
    }
    $livre = [math]::Floor((Get-PSDrive -Name C).Free / 1GB)
    Ok "Windows build $build, 64 bits, $ram GB de memória, $livre GB livres no disco C:"
    if ($ram -lt 8) { Aviso "Menos de 8 GB de memória: o app roda, mas pode ficar lento." }
    if ($livre -lt 15) { Parar "Pouco espaço no disco C: ($livre GB). O app precisa de uns 15 GB (Docker, imagens e vídeos). Libere espaço e rode de novo." }
}

function Passo-WslDocker {
    Passo 2 "WSL 2"
    Info "Conferindo (até 30 s)..."
    $temWsl = Wsl-Instalado
    $precisaWsl = -not ($temWsl -and $script:Hipervisor)
    if (-not $temWsl) { Info "Falta o WSL 2." }
    elseif ($precisaWsl) { Info "O WSL está instalado, mas falta ligar a plataforma de máquina virtual do Windows." }
    else { Ok "Já instalado"; JaTinha "WSL 2" }

    Passo 3 "Docker Desktop"
    $script:Docker = Achar-Docker
    $precisaDocker = -not ((Achar-DockerDesktop) -or ($script:Docker -and (Docker-Funciona)))
    if ($precisaDocker) { Info "Falta o Docker Desktop." } else { Ok "Já instalado"; JaTinha "Docker" }

    if ($precisaWsl -or $precisaDocker) {
        $itens = @(); if ($precisaWsl) { $itens += "WSL 2" }; if ($precisaDocker) { $itens += "Docker Desktop" }
        # Baixa antes (como usuário comum, com progresso na tela) só o instalador do que falta.
        $msi = if ($precisaWsl -and -not $temWsl) { Obter-Pacote "wsl.x64.msi" } else { "" }
        $inst = if ($precisaDocker) { Obter-Pacote "DockerDesktopInstaller.exe" } else { "" }
        Info ("Instalando " + ($itens -join " e ") + ". O Windows vai pedir permissão de administrador: clique em Sim.")
        $a = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Tarefa admin -Usuario `"$env:USERDOMAIN\$env:USERNAME`" -Raiz `"$Raiz`""
        if ($Pacotes) { $a += " -Pacotes `"$Pacotes`"" }
        if ($msi) { $a += " -MsiWsl `"$msi`"" }
        if ($inst) { $a += " -InstDocker `"$inst`"" }
        if ($precisaWsl) { $a += " -FazerWsl" }
        if ($precisaDocker) { $a += " -FazerDocker" }
        try { $p = Start-Process powershell.exe -Verb RunAs -ArgumentList $a -Wait -PassThru }
        catch { Parar "A permissão de administrador foi negada. Rode o INSTALAR.bat de novo e clique em Sim." }
        if ($p.ExitCode -eq $REINICIAR) {
            foreach ($i in $itens) { Instalou $i }
            Pedir-Reinicio (($itens -join " e ") + " instalado(s). Falta reiniciar o computador.")
        }
        if ($p.ExitCode -ne 0) { Parar "A instalação de $($itens -join ' e ') falhou (código $($p.ExitCode)). Veja a janela de administrador e rode de novo." }
        foreach ($i in $itens) { Instalou $i }
        $script:Docker = Achar-Docker
    }
}

function Passo-LigarDocker {
    Passo 4 "Ligar o Docker"
    if (-not $script:Docker) { $script:Docker = Achar-Docker }
    if (-not $script:Docker) { Parar "Não achei o comando docker. Reinicie o computador e rode de novo." }
    if (Docker-Funciona) { Ok "Docker já está ligado"; return }
    $dd = Achar-DockerDesktop
    if (-not $dd) { Parar "O Docker não responde e o Docker Desktop não foi encontrado." }
    Info "Abrindo o Docker Desktop (se aparecer uma janela de termos, clique em Accept)..."
    Start-Process $dd | Out-Null
    $inicio = Get-Date
    while (-not (Docker-Funciona)) {
        $s = [int]((Get-Date) - $inicio).TotalSeconds
        Write-Host -NoNewline "`r      ...  esperando o Docker ligar: $s s   "
        if ($s -gt 360) {
            Write-Host ""
            Parar ("O Docker não ligou em 6 minutos. Abra o Docker Desktop pelo menu Iniciar, veja se ele mostra algum aviso " +
                   "(termos de uso, atualização do WSL), espere ficar verde e rode de novo. Se ele acabou de ser instalado, reinicie o computador.")
        }
        Start-Sleep -Seconds 3
    }
    Write-Host ""
    Ok "Docker ligado"
}

function Passo-Arquivos {
    Passo 5 "Arquivos do app"
    New-Item -ItemType Directory -Force -Path $Raiz, $Fichas | Out-Null
    if ($DoPacote) {
        $vNova = ([IO.File]::ReadAllText((Join-Path $Origem "app\VERSAO.txt"))).Trim()
        $arqV = Join-Path $App "VERSAO.txt"
        $vAtual = if (Test-Path $arqV) { ([IO.File]::ReadAllText($arqV)).Trim() } else { "" }
        if ($vAtual -eq $vNova) { Ok "App já está na versão $vNova"; JaTinha "arquivos do app" }
        else {
            Info "Copiando o app (versão $vNova) para $App..."
            robocopy.exe (Join-Path $Origem "app") $App /E /XD data /XF .env /NFL /NDL /NJH /NJS /NP /R:2 /W:2 | Out-Null
            if ($LASTEXITCODE -ge 8) { Parar "Falha ao copiar os arquivos do app (robocopy $LASTEXITCODE)." }
            Ok "App copiado"; Instalou "arquivos do app"
        }
        Copy-Item $PSCommandPath (Join-Path $Raiz "instalar.ps1") -Force
        [IO.File]::WriteAllText($ArqPacotes, $Pacotes)
        $bat = "@echo off`r`ntitle Minerus Ads`r`npowershell -NoProfile -ExecutionPolicy Bypass -File `"%~dp0instalar.ps1`" {0}`r`nif errorlevel 1 pause`r`n"
        [IO.File]::WriteAllText((Join-Path $Raiz "Abrir Minerus Ads.bat"), ($bat -f "-Abrir"))
        [IO.File]::WriteAllText((Join-Path $Raiz "Fechar Minerus Ads.bat"), ($bat -f "-Fechar"))
    } elseif (-not (Test-Path (Join-Path $App "docker-compose.yml"))) {
        Parar "O app não está instalado em $App. Rode o INSTALAR.bat da pasta do instalador."
    } else { Ok "App instalado em $App" }
    New-Item -ItemType Directory -Force -Path (Join-Path $App "data") | Out-Null

    # .env: criado uma vez, com senha do banco gerada; depois nunca é sobrescrito.
    $env_ = Join-Path $App ".env"
    $script:EnvNovo = $false
    if (-not (Test-Path $env_)) {
        $bytes = New-Object byte[] 24
        [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
        $senha = ([Convert]::ToBase64String($bytes)) -replace '[+/=]', ''
        $linhas = foreach ($l in [IO.File]::ReadAllLines((Join-Path $App ".env.example"))) {
            if ($l -match '^\s*POSTGRES_PASSWORD\s*=') { "POSTGRES_PASSWORD=$senha" }
            elseif ($l -match '^\s*COLLECTOR\s*=') { "COLLECTOR=meta_browser" }
            else { $l }
        }
        [IO.File]::WriteAllLines($env_, [string[]]$linhas, (New-Object Text.UTF8Encoding $false))
        $script:EnvNovo = $true
        Ok ".env criado com senha do banco gerada"
    } else { Ok ".env já existe (mantido)" }
    $script:PortaDb = 5455
    foreach ($l in [IO.File]::ReadAllLines($env_)) {
        if ($l -match '^\s*DB_PORT\s*=\s*(\d+)') { $script:PortaDb = [int]$Matches[1] }
    }
}

# docker load lendo o arquivo aos poucos, para mostrar a porcentagem.
function Carregar-Imagens([string]$arquivo) {
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $script:Docker
    $psi.Arguments = "load"
    $psi.UseShellExecute = $false
    $psi.RedirectStandardInput = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.CreateNoWindow = $true
    $p = [System.Diagnostics.Process]::Start($psi)
    $o = $p.StandardOutput.ReadToEndAsync()
    $e = $p.StandardError.ReadToEndAsync()
    $entrada = [IO.File]::OpenRead($arquivo)
    $total = $entrada.Length
    $buf = New-Object byte[] (4MB)
    $lido = 0L; $ultimo = -1; $inicio = Get-Date
    try {
        while (($n = $entrada.Read($buf, 0, $buf.Length)) -gt 0) {
            $p.StandardInput.BaseStream.Write($buf, 0, $n)
            $lido += $n
            $pct = [int](100 * $lido / $total)
            if ($pct -ne $ultimo) {
                $ultimo = $pct
                $seg = [int]((Get-Date) - $inicio).TotalSeconds
                Write-Progress -Activity "Carregando as imagens do app" -Status ("{0}% de {1:N1} GB  ({2} s)" -f $pct, ($total / 1GB), $seg) -PercentComplete $pct
                if ($pct % 10 -eq 0) { Registrar "     imagens: $pct%" }
            }
        }
    } catch {
        Registrar "Erro enviando as imagens ao Docker: $($_.Exception.Message)"
    } finally {
        $entrada.Close()
        try { $p.StandardInput.Close() } catch {}
    }
    Write-Progress -Activity "Carregando as imagens do app" -Status "Docker terminando de gravar..." -PercentComplete 100
    $p.WaitForExit()
    Write-Progress -Activity "Carregando as imagens do app" -Completed
    foreach ($l in (($o.Result + "`n" + $e.Result) -split "`n")) { if ($l.Trim()) { Write-Host "           $($l.Trim())" -ForegroundColor DarkGray; Registrar "     $($l.Trim())" } }
    return $p.ExitCode
}

function Imagens-Que-Faltam {
    $faltam = @()
    foreach ($i in $IMAGENS) {
        $r = Rodar-Limite $script:Docker "image inspect $i --format {{.Id}}" 60
        if ($r.Codigo -ne 0) { $faltam += $i }
    }
    return ,$faltam
}

function Passo-Imagens {
    Passo 6 "Imagens do app (Docker)"
    $faltam = Imagens-Que-Faltam
    $arq = if ($Pacotes) { Join-Path $Pacotes "imagens.tar.gz" } else { "" }
    $vPacote = if ($Pacotes -and (Test-Path (Join-Path $Pacotes "versao-imagens.txt"))) { ([IO.File]::ReadAllText((Join-Path $Pacotes "versao-imagens.txt"))).Trim() } else { "" }
    $vCarregada = if (Test-Path $MarcaImagens) { ([IO.File]::ReadAllText($MarcaImagens)).Trim() } else { "" }
    $velhas = $vPacote -and $vCarregada -and ($vPacote -ne $vCarregada) -and $arq -and (Test-Path $arq)

    if ($faltam.Count -eq 0 -and -not $velhas) { Ok "Todas as imagens já estão no Docker"; JaTinha "imagens do app"; return }
    if ($velhas) { Info "O pacote traz imagens mais novas que as carregadas." }
    else { Info ("Faltam: " + ($faltam -join ", ")) }

    if ($arq -and (Test-Path $arq)) {
        Info ("Carregando as imagens do pacote ({0:N1} GB). Leva de 3 a 10 minutos, sem internet." -f ((Get-Item $arq).Length / 1GB))
        $c = Carregar-Imagens $arq
        $faltam = Imagens-Que-Faltam
        if ($c -ne 0 -or $faltam.Count -gt 0) {
            Parar ("O carregamento das imagens não terminou (código $c; faltam: " + ($faltam -join ", ") +
                   "). Confira se há espaço no disco e se o arquivo pacotes\imagens.tar.gz está inteiro, e rode de novo.")
        }
        if ($vPacote) { [IO.File]::WriteAllText($MarcaImagens, $vPacote) }
        Ok "Imagens carregadas"; Instalou "imagens do app"
    } else {
        Aviso "Sem o pacote de imagens: vou montar as imagens pela internet (10 a 40 minutos)."
        if ((Compose @("build")) -ne 0) { Parar "A montagem das imagens (docker compose build) falhou. Confira a internet e rode de novo." }
        if ((Compose @("pull", "db")) -ne 0) { Parar "Não consegui baixar a imagem do banco (postgres:16)." }
        Ok "Imagens montadas"; Instalou "imagens do app (montadas)"
    }
}

function Passo-Modelo {
    Passo 7 "Modelo de transcrição de vídeo"
    $marca = Join-Path $App "data\models\.minerus-modelo-ok"
    $snap = Join-Path $App "data\models\models--Systran--faster-whisper-small\snapshots"
    $tem = (Test-Path $marca) -or [bool](Get-ChildItem $snap -Recurse -Filter model.bin -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($tem) { Ok "Já instalado"; JaTinha "modelo de transcrição"; return }
    $tar = if ($Pacotes) { Join-Path $Pacotes "modelo-whisper-small.tar" } else { "" }
    if ($tar -and (Test-Path $tar)) {
        Info "Copiando o modelo do pacote (464 MB)..."
        New-Item -ItemType Directory -Force -Path (Join-Path $App "data") | Out-Null
        $c = Rodar-Mostrando "tar.exe" @("-xf", $tar, "-C", (Join-Path $App "data"))
        if ($c -ne 0) { Aviso "Não consegui extrair o modelo (código $c); ele será baixado no primeiro vídeo transcrito."; return }
        [IO.File]::WriteAllText($marca, (Get-Date).ToString("s"))
        Ok "Modelo instalado"; Instalou "modelo de transcrição"
    } else {
        Aviso "Sem o pacote do modelo: ele será baixado no primeiro vídeo transcrito."
    }
}

function Esperar-App([int]$segundos = 300) {
    $inicio = Get-Date
    while (((Get-Date) - $inicio).TotalSeconds -lt $segundos) {
        try {
            $r = Invoke-WebRequest -Uri "$URL_APP/api/health" -UseBasicParsing -TimeoutSec 5
            if ($r.StatusCode -eq 200) { Write-Host ""; return $true }
        } catch {}
        Write-Host -NoNewline ("`r      ...  esperando o app responder: {0} s   " -f [int]((Get-Date) - $inicio).TotalSeconds)
        Start-Sleep -Seconds 3
    }
    Write-Host ""
    return $false
}

function Passo-Subir {
    Passo 8 "Subir o app"
    Push-Location $App
    $r = Rodar-Limite $script:Docker "compose ps -q" 60
    Pop-Location
    $rodando = ($r.Codigo -eq 0 -and $r.Saida.Trim())
    if (-not $rodando) {
        $ocupadas = @(8000, $script:PortaDb) | Where-Object { Porta-Ocupada $_ }
        if ($ocupadas) {
            Parar ("A(s) porta(s) " + ($ocupadas -join ", ") + " já estão em uso por outro programa. O app usa a 8000 (tela) e a " +
                   $script:PortaDb + " (banco). Feche o programa que usa a porta, ou mude DB_PORT em $App\.env, e rode de novo.")
        }
    }
    Info "Ligando os contêineres..."
    if ((Compose @("up", "-d", "--no-build")) -ne 0) { Parar "docker compose up falhou. Veja as mensagens acima e o registro em $Log." }
    Info "Criando/atualizando as tabelas do banco..."
    if ((Compose @("run", "--rm", "api", "alembic", "upgrade", "head")) -ne 0) { Parar "A criação das tabelas (alembic) falhou. Veja as mensagens acima." }
    if (-not (Test-Path $MarcaBanco)) { [IO.File]::WriteAllText($MarcaBanco, (Get-Date).ToString("s")); Instalou "banco de dados" }
    Info "Conferindo a carga inicial (regras, filtros, palavras-chave)..."
    if ((Compose @("run", "--rm", "api", "python", "-m", "adspy.seeds")) -ne 0) { Aviso "A carga inicial devolveu erro; o app sobe assim mesmo." }
    if (-not (Esperar-App 300)) {
        Parar "Os contêineres subiram, mas o app não respondeu em $URL_APP. Em $App rode: docker compose logs api --tail 100"
    }
    Ok "App respondendo em $URL_APP"
    try { Invoke-WebRequest -Uri "$URL_APP/api/ops/collect-now" -Method Post -UseBasicParsing -TimeoutSec 15 | Out-Null } catch {}
}

function Criar-Atalhos {
    if ($SemAtalhos) { return }
    $ws = New-Object -ComObject WScript.Shell
    $icone = Join-Path $App "icone\minerus-ads.ico"
    $menu = Join-Path ([Environment]::GetFolderPath("Programs")) "Minerus Ads"
    New-Item -ItemType Directory -Force -Path $menu | Out-Null
    $itens = @(
        @{ Lnk = Join-Path ([Environment]::GetFolderPath("Desktop")) "Minerus Ads.lnk"; Alvo = Join-Path $Raiz "Abrir Minerus Ads.bat"; Desc = "Abre o Minerus Ads" },
        @{ Lnk = Join-Path $menu "Minerus Ads.lnk"; Alvo = Join-Path $Raiz "Abrir Minerus Ads.bat"; Desc = "Abre o Minerus Ads" },
        @{ Lnk = Join-Path $menu "Fechar o Minerus Ads.lnk"; Alvo = Join-Path $Raiz "Fechar Minerus Ads.bat"; Desc = "Desliga o app (os dados ficam guardados)" }
    )
    foreach ($i in $itens) {
        $s = $ws.CreateShortcut($i.Lnk)
        $s.TargetPath = $i.Alvo
        $s.WorkingDirectory = $Raiz
        if (Test-Path $icone) { $s.IconLocation = $icone }
        $s.Description = $i.Desc
        $s.Save()
    }
    Ok "Atalhos: área de trabalho e Menu Iniciar (Minerus Ads, Fechar o Minerus Ads)"
}

# ------------------------------------------------------------------ modos

function Modo-Fechar {
    $script:Docker = Achar-Docker
    if (-not $script:Docker -or -not (Docker-Funciona)) { Write-Host "O Docker não está ligado; o app já está desligado."; return }
    $outra = Instalacao-Em-Outra-Pasta
    if ($outra) { Write-Host "O Minerus Ads que está rodando é de outra pasta ($outra); não mexi nele." -ForegroundColor Yellow; return }
    Write-Host "Desligando o Minerus Ads (os dados ficam guardados)..."
    Compose @("down") | Out-Null
    Write-Host "Pronto." -ForegroundColor Green
    Start-Sleep -Seconds 2
}

function Modo-Instalar {
    New-Item -ItemType Directory -Force -Path $Raiz | Out-Null
    Registrar "==== Minerus Ads: $(if ($Abrir) {'abrir'} else {'instalar'}) (pacotes: $(if ($Pacotes) {$Pacotes} else {'nenhum'}))"
    Write-Host ""
    Write-Host "  MINERUS ADS - $(if ($Abrir) {'abrindo'} else {'instalador'})" -ForegroundColor Cyan
    Write-Host "  Confere cada item e só instala o que falta." -ForegroundColor Cyan
    Write-Host "  Para cancelar: feche esta janela ou aperte Ctrl+C. Rodar de novo continua de onde parou." -ForegroundColor DarkCyan

    Passo-Requisitos
    Passo-WslDocker
    Passo-LigarDocker

    $outra = if ($SemSubir) { $null } else { Instalacao-Em-Outra-Pasta }
    if ($outra) {
        Write-Host ""
        Write-Host "  O Minerus Ads já está instalado neste computador, em outra pasta:" -ForegroundColor Yellow
        Write-Host "    $outra" -ForegroundColor Yellow
        Write-Host "  Para não misturar os dados, este instalador não mexe nele. Abrindo o app que já existe." -ForegroundColor Yellow
        Registrar "Parado: projeto $PROJETO já existe em $outra"
        Start-Process $URL_APP
        return
    }

    Passo-Arquivos

    # Banco de outra instalação (volume adspy_pgdata) com um .env novo: a senha não bateria.
    $vol = Rodar-Limite $script:Docker "volume inspect ${PROJETO}_pgdata" 60
    if (-not $SemSubir -and $vol.Codigo -eq 0 -and $script:EnvNovo -and -not (Test-Path $MarcaBanco)) {
        Parar ("Este computador já tem um banco do Minerus Ads (volume ${PROJETO}_pgdata) criado por outra instalação. " +
               "Para não misturar, não continuei. Copie o .env da instalação antiga para $App e rode de novo.")
    }

    Passo-Imagens
    Passo-Modelo
    if ($SemSubir) { Aviso "Teste (-SemSubir): contêineres não foram ligados."; return }
    Passo-Subir
    if ($DoPacote) { Criar-Atalhos }

    Write-Host ""
    Write-Host "  PRONTO. O Minerus Ads está rodando em $URL_APP" -ForegroundColor Green
    if ($script:JaTinha.Count) { Write-Host ("  Já estava pronto: " + ($script:JaTinha -join ", ")) }
    if ($script:Instalado.Count) { Write-Host ("  Instalado agora:  " + ($script:Instalado -join ", ")) }
    if ($DoPacote) { Write-Host "  Nos próximos dias, abra pelo atalho Minerus Ads na área de trabalho." }
    Registrar ("PRONTO. Já tinha: " + ($script:JaTinha -join ", ") + " | Instalado: " + ($script:Instalado -join ", "))
    Start-Process $URL_APP
}

# ------------------------------------------------------------------ início

if ($Tarefa -eq "admin") { Tarefa-Admin }

try {
    if ($Fechar) { Modo-Fechar } else { Modo-Instalar }
    exit 0
} catch {
    $m = "$($_.Exception.Message)"
    if ($m.StartsWith("PARAR|")) { $m = $m.Substring(6) } else { $m = "Erro inesperado: $m" }
    Write-Host ""
    Write-Host "  A instalação parou:" -ForegroundColor Red
    Write-Host "  $m" -ForegroundColor Red
    Write-Host "  Registro completo: $Log" -ForegroundColor DarkGray
    Registrar "PAROU: $m"
    exit 1
}
