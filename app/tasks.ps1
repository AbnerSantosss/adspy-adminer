# Atalhos do AdSpy. Uso: .\tasks.ps1 <comando> [argumentos]
#   up           sobe tudo (constrói as imagens se precisar)
#   down         desliga os contêineres (os dados ficam)
#   logs [nome]  acompanha os logs (todos ou de um serviço)
#   migrate      cria/atualiza as tabelas do banco
#   seed         carga inicial (regras, assinaturas, configurações, palavras-chave)
#   test         roda os testes
#   lint         verifica o código com ruff
#   build-front  compila a interface (frontend/dist)
#   shell        abre um terminal dentro do contêiner da API
param(
    [Parameter(Position = 0)][string]$Comando = "ajuda",
    [Parameter(Position = 1, ValueFromRemainingArguments = $true)][string[]]$Resto
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

function Invoke-Compose {
    docker compose @args
    if ($LASTEXITCODE -ne 0) { throw "docker compose falhou (código $LASTEXITCODE)" }
}

switch ($Comando) {
    "up"          { Invoke-Compose up -d --build }
    "down"        { Invoke-Compose down }
    "logs"        { Invoke-Compose logs -f --tail 100 @Resto }
    "migrate"     { Invoke-Compose run --rm api alembic upgrade head }
    "seed"        { Invoke-Compose run --rm api python -m adspy.seeds }
    "test"        { Invoke-Compose run --rm -e COLLECTOR=fixture api pytest -q @Resto }
    "lint"        { Invoke-Compose run --rm api ruff check adspy tests @Resto }
    "build-front" {
        Push-Location frontend
        try {
            npm ci
            if ($LASTEXITCODE -ne 0) { throw "npm ci falhou" }
            npm run build
            if ($LASTEXITCODE -ne 0) { throw "npm run build falhou" }
        } finally { Pop-Location }
    }
    "shell"       { Invoke-Compose run --rm api bash }
    default {
        Write-Host "Uso: .\tasks.ps1 <up|down|logs|migrate|seed|test|lint|build-front|shell>"
    }
}
