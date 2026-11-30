@echo off
rem Minerus Ads - instalador. Confere cada item e so instala o que falta.
rem Tudo vem da pasta "pacotes" ao lado deste arquivo (sem baixar nada da internet).
rem Para cancelar: feche esta janela ou aperte Ctrl+C. Rodar de novo continua de onde parou.
setlocal
chcp 65001 >nul
title Minerus Ads - Instalador
cd /d "%~dp0"
if not exist "%~dp0instalador\instalar.ps1" (
    echo Faltou o arquivo instalador\instalar.ps1. Copie a pasta do instalador inteira.
    pause
    exit /b 1
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalador\instalar.ps1" %*
echo.
pause
endlocal
