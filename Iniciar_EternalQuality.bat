@echo off
setlocal
chcp 65001 >nul
title EternalQuality
cd /d "%~dp0"

for %%F in (EternalQuality_gui.py EternalQuality_idioma.py EternalQuality_en.py EternalQuality_core.py EternalQuality_dvd.py EternalQuality_localizar.py EternalQuality_metricas.py EternalQuality_comparar.py EternalQuality_placar.py EternalQuality_exportar.py EternalQuality_relatorio.py EternalQuality_pesquisa.py EternalQuality_ia_local.py EternalQuality_capturas.py EternalQuality_bordas.py EternalQuality_arte.py EternalCut_core.py EternalCut_anuncios.py requirements.txt) do if not exist "%%F" (
  echo.
  echo  Falta o arquivo / Missing file: %%F
  echo  %~dp0
  echo  Coloque todos os arquivos do EternalQuality na mesma pasta.
  echo  Put all EternalQuality files in the same folder.
  echo.
  pause
  exit /b 1
)

call :procurar
if defined PY goto :run

echo.
echo  Instalando os componentes que faltam (PySide6, numpy, Pillow)...
echo  Installing missing components (PySide6, numpy, Pillow)...
echo.
rem  Sem --upgrade: so instala o que falta e nunca troca a versao do PySide6 que ja
rem  existe (o --upgrade ja quebrou o PySide6 deste PC duas vezes).
python -m pip install -r requirements.txt
if errorlevel 1 py -3 -m pip install -r requirements.txt
call :procurar
if defined PY goto :run

rem  O PySide6 esta instalado, mas nao abre (erro de DLL)?
python -m pip show PySide6 >nul 2>&1
if errorlevel 1 py -3 -m pip show PySide6 >nul 2>&1
if not errorlevel 1 (
  echo.
  echo  O PySide6 esta instalado, mas nao abre ^(erro de DLL^).
  echo  Rode o Consertar_PySide6.bat desta pasta e depois abra de novo.
  echo  PySide6 is installed but fails to load. Run Consertar_PySide6.bat.
  echo.
  pause
  exit /b 1
)

echo.
echo  Nao consegui instalar. Confira se o Python 3 esta instalado (python.org,
echo  marcando "Add python.exe to PATH") e rode este arquivo de novo.
echo  Could not install. Check that Python 3 is installed, from python.org with "Add python.exe to PATH" checked, and run this file again.
echo.
pause
exit /b 1

:run
where ffmpeg >nul 2>&1
if errorlevel 1 (
  echo.
  echo  Aviso: o FFmpeg nao foi encontrado no PATH. O EternalQuality tambem procura nas
  echo  pastas do winget; se nao achar, instale com:  winget install Gyan.FFmpeg
  echo  Warning: FFmpeg was not found in PATH. If the app does not find it, run: winget install Gyan.FFmpeg
  echo.
)
echo.
echo  Abrindo o EternalQuality... / Starting EternalQuality...
echo  (nao feche esta janela / do not close this window)
%PY% EternalQuality_gui.py %*
if errorlevel 1 pause
exit /b

:procurar
set "PY="
python -c "from PySide6 import QtCore, QtWidgets; import numpy, PIL" >nul 2>&1
if not errorlevel 1 set "PY=python"
if defined PY exit /b 0
py -3 -c "from PySide6 import QtCore, QtWidgets; import numpy, PIL" >nul 2>&1
if not errorlevel 1 set "PY=py -3"
exit /b 0
