@echo off
rem Fecha o Adminer Abner e libera a memoria: para os conteineres do app e desliga o WSL.
rem O banco (volume adspy_pgdata) e a pasta app\data continuam no disco; nada e apagado.
setlocal
cd /d "%~dp0"
title Fechar Adminer Abner

echo Parando o app...
call docker compose down

echo Desligando o WSL para devolver a memoria ao Windows...
wsl.exe --shutdown

echo Pronto. Pode fechar esta janela.
ping -n 3 127.0.0.1 >nul
endlocal
