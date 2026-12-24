@echo off
setlocal
chcp 65001 >nul
title Consertar o PySide6
cd /d "%~dp0"

rem  O PySide6 (a parte das janelas) do Python
rem  deste computador parou de abrir. Este arquivo tira o PySide6 quebrado e poe de
rem  volta a versao 6.12.0, que funciona aqui (a mesma dos .exe das ferramentas Eternal).

echo.
echo  Consertar o PySide6 (as janelas do EternalQuality e das outras ferramentas
echo  que abrem pelo Python).
echo  Repair PySide6, the windows library of the Eternal tools that run on Python.
echo.
echo  Antes de continuar, feche as ferramentas Eternal que estiverem abertas
echo  pelo Python (as que abrem pelo .exe podem ficar abertas).
echo  Close the Eternal tools running on Python first. The .exe ones can stay open.
echo.
pause

set "PY="
python -c "import sys" >nul 2>&1
if not errorlevel 1 set "PY=python"
if not defined PY (
  py -3 -c "import sys" >nul 2>&1
  if not errorlevel 1 set "PY=py -3"
)
if not defined PY (
  echo.
  echo  Python 3 nao encontrado.
  echo  Python 3 not found.
  pause
  exit /b 1
)

echo.
echo  Como esta agora:
echo  Current state:
%PY% -m pip list 2>nul | findstr /i "pyside shiboken"
%PY% -c "from PySide6 import QtCore, QtWidgets; print('  PySide6 funcionando - Qt', QtCore.qVersion())"
if not errorlevel 1 (
  echo.
  echo  O PySide6 ja esta funcionando. Nada para consertar.
  echo  PySide6 is already working. Nothing to repair.
  echo.
  pause
  exit /b 0
)

echo.
echo  Tirando o PySide6 quebrado...
echo  Removing the broken PySide6...
%PY% -m pip uninstall -y PySide6 PySide6_Essentials PySide6_Addons PySide6_Pdf PySide6_WebEngine shiboken6

echo.
echo  Instalando o PySide6 6.12.0 (pode demorar)...
echo  Installing PySide6 6.12.0, it may take a while...
%PY% -m pip install --no-cache-dir "PySide6==6.12.0"

echo.
echo  Conferindo:
echo  Checking:
%PY% -c "from PySide6 import QtCore, QtWidgets; print('  PySide6 funcionando - Qt', QtCore.qVersion())"
if errorlevel 1 goto :ainda

echo.
echo  Pronto! Pode abrir o EternalQuality de novo pelo EternalTools.
echo  Done! You can open EternalQuality again.
echo.
pause
exit /b 0

:ainda
echo.
echo  Ainda nao abriu. Duas coisas para tentar:
echo   1. Instalar o "Microsoft Visual C++ Redistributable" (x64) mais novo:
echo      https://aka.ms/vs/17/release/vc_redist.x64.exe  e reiniciar o computador.
echo   2. Se continuar, copie todo o texto desta janela e mande para o Claude.
echo  Still not loading: install the VC++ Redistributable from the link above and restart, or copy the text of this window to ask for help.
echo.
pause
exit /b 1
