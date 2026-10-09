@echo off
rem Abre o Adminer Abner: liga o Docker Desktop se precisar, sobe os conteineres e abre o navegador.
setlocal
cd /d "%~dp0"
title Adminer Abner

docker info >nul 2>&1
if errorlevel 1 (
    echo Ligando o Docker Desktop...
    start "" "%LOCALAPPDATA%\Programs\DockerDesktop\Docker Desktop.exe"
    :espera
    ping -n 4 127.0.0.1 >nul
    docker info >nul 2>&1
    if errorlevel 1 goto espera
)

echo Subindo o app...
docker compose up -d
if errorlevel 1 (
    echo.
    echo Nao foi possivel subir o app. Veja a mensagem acima.
    pause
    exit /b 1
)

echo Esperando o app responder...
:saude
ping -n 3 127.0.0.1 >nul
curl -s -o nul http://127.0.0.1:8000/api/health
if errorlevel 1 goto saude

start "" "http://127.0.0.1:8000"
endlocal
