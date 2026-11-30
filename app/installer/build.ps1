# Gera em app/installer/dist/ o MinerusAds.exe (instalador + abridor) e o assistente MinerusAds-Setup.exe.
# Precisa do Inno Setup 6 (winget install -e --id JRSoftware.InnoSetup --version 6.7.3 --scope user).
# Uso (PowerShell, em qualquer pasta):  .\app\installer\build.ps1 [-PularFrontend]
#   -PularFrontend  usa o frontend/dist que já existe em vez de rodar npm run build
param([switch]$PularFrontend)

$ErrorActionPreference = "Stop"
$aqui = $PSScriptRoot
$app = Split-Path $aqui -Parent
$build = Join-Path $aqui "build"
$dist = Join-Path $aqui "dist"
$venv = Join-Path $aqui ".venv"
$py = Join-Path $venv "Scripts\python.exe"

Write-Host "== 1/5 Interface (frontend/dist) =="
if ($PularFrontend) {
    if (-not (Test-Path (Join-Path $app "frontend\dist\index.html"))) { throw "frontend/dist não existe; rode sem -PularFrontend" }
    Write-Host "   usando o dist existente"
} else {
    Push-Location (Join-Path $app "frontend")
    try {
        if (-not (Test-Path "node_modules")) { npm ci; if ($LASTEXITCODE -ne 0) { throw "npm ci falhou" } }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "npm run build falhou" }
    } finally { Pop-Location }
}

Write-Host "== 2/5 Ambiente Python do build (.venv com PyInstaller) =="
if (-not (Test-Path $py)) {
    python -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "python -m venv falhou (Python 3.10+ precisa estar no PATH)" }
}
& $py -m pip install --quiet --upgrade pip "pyinstaller>=6.0"
if ($LASTEXITCODE -ne 0) { throw "pip install pyinstaller falhou" }

Write-Host "== 3/5 Pacote do app (app_bundle.zip) =="
New-Item -ItemType Directory -Force $build | Out-Null
$hash = (git -C $app rev-parse --short HEAD 2>$null)
if (-not $hash) { $hash = "local" }
$versao = "{0} ({1})" -f (Get-Date -Format "yyyy-MM-dd HH:mm"), $hash
& $py (Join-Path $aqui "empacotar.py") $app (Join-Path $build "app_bundle.zip") $versao
if ($LASTEXITCODE -ne 0) { throw "empacotar.py falhou" }

Write-Host "== 4/5 PyInstaller =="
$icone = Join-Path $app "icone\minerus-ads.ico"
& $py -m PyInstaller --noconfirm --clean --onefile --console `
    --name MinerusAds `
    --icon $icone `
    --add-data "$(Join-Path $build 'app_bundle.zip');." `
    --distpath $dist `
    --workpath (Join-Path $build "pyi") `
    --specpath $build `
    (Join-Path $aqui "instalador.py")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falhou" }

$exe = Join-Path $dist "MinerusAds.exe"
$mb = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host "   $exe ($mb MB)"

Write-Host "== 5/5 Assistente de instalação (Inno Setup) =="
$iscc = @(
    (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe"),
    (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
    (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe")
) | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $iscc) { throw "ISCC.exe não encontrado. Instale: winget install -e --id JRSoftware.InnoSetup --version 6.7.3 --scope user" }
$versaoNum = Get-Date -Format "yyyy.M.d.Hmm"
Push-Location $aqui
try {
    & $iscc /Q "/DVersao=$versaoNum" "/DVersaoTexto=$versao" (Join-Path $aqui "MinerusAds.iss")
    if ($LASTEXITCODE -ne 0) { throw "ISCC falhou" }
} finally { Pop-Location }

$setup = Join-Path $dist "MinerusAds-Setup.exe"
$mbSetup = [math]::Round((Get-Item $setup).Length / 1MB, 1)
Write-Host ""
Write-Host "PRONTO: $setup ($mbSetup MB, versão $versao)"
Write-Host "Mande esse arquivo para o seu amigo. Ele dá dois cliques e segue o assistente."
