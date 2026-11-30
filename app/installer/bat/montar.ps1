# Monta a pasta de distribuição do instalador .bat (Minerus Ads).
# Uso:  powershell -ExecutionPolicy Bypass -File app\installer\bat\montar.ps1 [-Destino <pasta>] [-GerarPacotes]
#   sem -GerarPacotes: atualiza só app\, instalador\ e os .bat/.txt (os pacotes grandes ficam como estão)
#   com -GerarPacotes: também exporta as imagens Docker e o modelo (pede o Docker Engine do WSL "Ubuntu")
# Os instaladores do Docker Desktop e do WSL são baixados à mão (ver wiki: instalador-executavel).

#   com -Kit: monta o kit pequeno (~3,5 MB, sem "pacotes") para mandar pela internet; ele baixa o WSL e o Docker
#             Desktop das fontes oficiais (versão fixa, SHA-256 conferido) e monta as imagens online. Gera também o .zip.

param(
    [string]$Destino = "",
    [switch]$GerarPacotes,
    [switch]$Kit
)
$ErrorActionPreference = "Stop"
if (-not $Destino) { $Destino = Join-Path $env:USERPROFILE ("Downloads\" + $(if ($Kit) { "MinerusAds-Kit" } else { "MinerusAds-Instalador" })) }
$Bat = $PSScriptRoot
$App = Resolve-Path (Join-Path $Bat "..\..")
$Pac = Join-Path $Destino "pacotes"
if ($Kit -and (Test-Path $Destino)) { Remove-Item -Recurse -Force $Destino }
New-Item -ItemType Directory -Force -Path $Destino, (Join-Path $Destino "instalador") | Out-Null
if (-not $Kit) { New-Item -ItemType Directory -Force -Path $Pac | Out-Null }

if (-not (Test-Path (Join-Path $App "frontend\dist\index.html"))) { throw "Falta frontend\dist. Rode npm run build em app\frontend." }

# 1. app\ (mesma lista do empacotar.py; sem .env, data, testes e caches; sem abrir/fechar.cmd, que são do Docker do WSL deste PC)
$dApp = Join-Path $Destino "app"
if (Test-Path $dApp) { Remove-Item -Recurse -Force $dApp }
$xd = @("__pycache__", ".pytest_cache", ".ruff_cache", "tests", "node_modules", ".venv")
foreach ($p in @("backend", "frontend\dist", "db", "icone")) {
    robocopy.exe (Join-Path $App $p) (Join-Path $dApp $p) /E /XD @xd /XF *.pyc *.pyo /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -ge 8) { throw "robocopy falhou em $p" }
}
foreach ($f in @("docker-compose.yml", ".env.example", "tasks.ps1", "README.md")) { Copy-Item (Join-Path $App $f) (Join-Path $dApp $f) }
$hash = (git -C $App rev-parse --short HEAD 2>$null)
$versao = "{0:yyyy.MM.dd-HHmm}{1}" -f (Get-Date), $(if ($hash) { "-$hash" } else { "" })
[IO.File]::WriteAllText((Join-Path $dApp "VERSAO.txt"), $versao)

# 2. scripts (o .ps1 vai com BOM UTF-8: o PowerShell 5.1 lê sem BOM como ANSI e estraga os acentos)
$ps1 = [IO.File]::ReadAllText((Join-Path $Bat "instalar.ps1"))
[IO.File]::WriteAllText((Join-Path $Destino "instalador\instalar.ps1"), $ps1, (New-Object Text.UTF8Encoding $true))
Copy-Item (Join-Path $Bat "INSTALAR.bat") $Destino -Force
if ($Kit) {
    Copy-Item (Join-Path $Bat "LEIA-ME-KIT.txt") (Join-Path $Destino "LEIA-ME.txt") -Force
    $zip = "$Destino.zip"
    if (Test-Path $zip) { Remove-Item -Force $zip }
    Compress-Archive -Path (Join-Path $Destino "*") -DestinationPath $zip
    Write-Host ("Kit montado: $Destino (app versão $versao)`nZip para enviar: $zip ({0:N1} MB)" -f ((Get-Item $zip).Length / 1MB))
    return
}
Copy-Item (Join-Path $Bat "LEIA-ME.txt") $Destino -Force

# 3. pacotes grandes (opcional)
if ($GerarPacotes) {
    $wDest = "/mnt/" + $Pac.Substring(0, 1).ToLower() + ($Pac.Substring(2) -replace '\\', '/')
    $wData = "/mnt/" + "$App".Substring(0, 1).ToLower() + ("$App".Substring(2) -replace '\\', '/') + "/data"
    Write-Host "Exportando as imagens (alguns minutos)..."
    wsl.exe -d Ubuntu -- sh -c "docker save adspy-api adspy-worker-geral adspy-worker-coleta postgres:16 | pigz -6 > '$wDest/imagens.tar.gz'"
    if ($LASTEXITCODE -ne 0) { throw "docker save falhou" }
    Write-Host "Empacotando o modelo whisper small..."
    wsl.exe -d Ubuntu -- tar -chf "$wDest/modelo-whisper-small.tar" -C "$wData" models/models--Systran--faster-whisper-small/refs models/models--Systran--faster-whisper-small/snapshots
    if ($LASTEXITCODE -ne 0) { throw "tar do modelo falhou" }
    [IO.File]::WriteAllText((Join-Path $Pac "versao-imagens.txt"), $versao)
}

Write-Host "Pasta montada: $Destino (app versão $versao)"
foreach ($n in @("imagens.tar.gz", "modelo-whisper-small.tar", "DockerDesktopInstaller.exe", "wsl.x64.msi", "versao-imagens.txt")) {
    $a = Join-Path $Pac $n
    if (Test-Path $a) { Write-Host ("  OK     pacotes\{0}  ({1:N0} MB)" -f $n, ((Get-Item $a).Length / 1MB)) }
    else { Write-Host "  FALTA  pacotes\$n" -ForegroundColor Yellow }
}
