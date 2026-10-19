@echo off
rem Abre o Adminer Abner com o Docker Engine do WSL (Ubuntu), sem Docker Desktop. O "call" antes de docker e obrigatorio: docker e um .cmd no PATH.
rem liga o Docker dentro do WSL se precisar, mantem o WSL vivo, sobe os conteineres,
rem cria/atualiza as tabelas, pede uma varredura nova (toda palavra-chave e pagina volta a
rem fila; a analise segue sozinha) e abre o navegador. Para fechar e liberar memoria: fechar.cmd.
setlocal
cd /d "%~dp0"
title Adminer Abner

call docker info >nul 2>&1
if errorlevel 1 (
    echo Ligando o Docker dentro do WSL...
    wsl.exe -d Ubuntu -u root -- systemctl start docker
    :espera
    ping -n 3 127.0.0.1 >nul
    call docker info >nul 2>&1
    if errorlevel 1 goto espera
)

rem O WSL desliga a VM quando nenhum comando dele esta ativo; este processo escondido o mantem vivo.
wsl.exe -d Ubuntu -- pgrep -f "sleep infinity" >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -WindowStyle Hidden -Command "Start-Process wsl.exe -ArgumentList '-d','Ubuntu','--','sleep','infinity' -WindowStyle Hidden"
)

echo Subindo o app...
call docker compose up -d
if errorlevel 1 (
    echo.
    echo Nao foi possivel subir o app. Veja a mensagem acima.
    pause
    exit /b 1
)

echo Preparando o banco (tabelas e carga inicial)...
call docker compose run --rm --no-deps api alembic upgrade head
call docker compose run --rm --no-deps api python -m adspy.seeds

echo Esperando o app responder...
:saude
ping -n 3 127.0.0.1 >nul
curl -s -o nul http://127.0.0.1:8000/api/health
if errorlevel 1 goto saude

echo Pedindo uma varredura nova (coleta e analise)...
curl -s -o nul -X POST http://127.0.0.1:8000/api/ops/collect-now

start "" "http://127.0.0.1:8000"
endlocal
