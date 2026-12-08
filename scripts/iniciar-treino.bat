@echo off
rem So para desenvolvimento: sobe uma copia local do Pace Lab (painel + API) com o banco do PC.
rem O uso normal e pelo servidor (docs/servidor.md). Feche a janela para parar.
cd /d "%~dp0.."
title Treino
if exist "web\dist\index.html" (
  rem abre o painel no navegador depois que o servico subir
  start "" /b cmd /c "timeout /t 4 /nobreak >nul & start http://127.0.0.1:8000"
) else (
  echo Painel ainda nao compilado: rode "npm install" e "npm run build" na pasta web.
)
".venv\Scripts\treino.exe" servico
pause
