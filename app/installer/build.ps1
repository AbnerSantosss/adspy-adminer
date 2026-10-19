# Gera o executável AdminerAbner.exe (instalador + abridor) em app/installer/dist/.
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

Write-Host "== 1/4 Interface (frontend/dist) =="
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

Write-Host "== 2/4 Ambiente Python do build (.venv com PyInstaller) =="
if (-not (Test-Path $py)) {
    python -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "python -m venv falhou (Python 3.10+ precisa estar no PATH)" }
}
& $py -m pip install --quiet --upgrade pip "pyinstaller>=6.0"
if ($LASTEXITCODE -ne 0) { throw "pip install pyinstaller falhou" }

Write-Host "== 3/4 Pacote do app (app_bundle.zip) =="
New-Item -ItemType Directory -Force $build | Out-Null
$hash = (git -C $app rev-parse --short HEAD 2>$null)
if (-not $hash) { $hash = "local" }
$versao = "{0} ({1})" -f (Get-Date -Format "yyyy-MM-dd HH:mm"), $hash
& $py (Join-Path $aqui "empacotar.py") $app (Join-Path $build "app_bundle.zip") $versao
if ($LASTEXITCODE -ne 0) { throw "empacotar.py falhou" }

Write-Host "== 4/4 PyInstaller =="
$icone = Join-Path $app "icone\adminer-abner.ico"
& $py -m PyInstaller --noconfirm --clean --onefile --console `
    --name AdminerAbner `
    --icon $icone `
    --add-data "$(Join-Path $build 'app_bundle.zip');." `
    --distpath $dist `
    --workpath (Join-Path $build "pyi") `
    --specpath $build `
    (Join-Path $aqui "instalador.py")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller falhou" }

$exe = Join-Path $dist "AdminerAbner.exe"
$mb = [math]::Round((Get-Item $exe).Length / 1MB, 1)
Write-Host ""
Write-Host "PRONTO: $exe ($mb MB, versão $versao)"
Write-Host "Mande esse arquivo para o seu amigo. Ele dá dois cliques e segue as mensagens."
