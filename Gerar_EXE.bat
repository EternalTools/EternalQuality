@echo off
setlocal
chcp 65001 >nul
title Gerar o EternalQuality.exe
cd /d "%~dp0"

rem  Uso:  Gerar_EXE.bat  -> pasta dist\EternalQuality com o EternalQuality.exe
rem  O FFmpeg NAO vai dentro: o programa usa o mesmo do EternalDub (PATH / winget).

for %%F in (EternalQuality_gui.py EternalQuality_idioma.py EternalQuality_en.py EternalQuality_core.py EternalQuality_dvd.py EternalQuality_localizar.py EternalQuality_metricas.py EternalQuality_comparar.py EternalQuality_placar.py EternalQuality_exportar.py EternalQuality_relatorio.py EternalQuality_pesquisa.py EternalQuality_ia_local.py EternalQuality_capturas.py EternalQuality_bordas.py EternalQuality_arte.py EternalCut_core.py EternalCut_anuncios.py EternalQuality.spec requirements.txt) do if not exist "%%F" (
  echo.
  echo  Falta o arquivo / Missing file: %%F
  echo.
  pause
  exit /b 1
)

set "PY="
python -c "import sys" >nul 2>&1
if not errorlevel 1 set "PY=python"
if not defined PY (
  py -3 -c "import sys" >nul 2>&1
  if not errorlevel 1 set "PY=py -3"
)
if not defined PY (
  echo.
  echo  Python 3 nao encontrado. Instale em python.org marcando "Add python.exe to PATH".
  echo  Python 3 not found. Install it from python.org with "Add python.exe to PATH" checked.
  echo.
  pause
  exit /b 1
)

echo.
echo  Conferindo os componentes...
echo  Checking the components...
rem  So o PyInstaller e atualizado. PySide6 fica em 6.12.0 (a que funciona neste PC);
rem  numpy e Pillow so sao instalados se faltarem. NUNCA --upgrade neles.
%PY% -m pip install --upgrade pyinstaller
if errorlevel 1 goto :erro
%PY% -c "from PySide6 import QtCore, QtWidgets" >nul 2>&1
if errorlevel 1 (
  %PY% -m pip show PySide6 >nul 2>&1
  if not errorlevel 1 (
    echo.
    echo  O PySide6 esta instalado mas nao abre. Rode o Consertar_PySide6.bat antes.
    echo  PySide6 is installed but fails to load. Run Consertar_PySide6.bat first.
    echo.
    pause
    exit /b 1
  )
  %PY% -m pip install "PySide6==6.12.0"
  if errorlevel 1 goto :erro
)
%PY% -c "import numpy" >nul 2>&1
if errorlevel 1 %PY% -m pip install "numpy>=1.24"
%PY% -c "import PIL" >nul 2>&1
if errorlevel 1 %PY% -m pip install "Pillow>=9.5"

if not exist EternalQuality.ico %PY% EternalQuality_gui.py --gerar-icone

echo.
echo  Gerando o programa (pode levar alguns minutos)...
echo  Building the program, this may take a few minutes...
%PY% -m PyInstaller EternalQuality.spec --noconfirm --clean
if errorlevel 1 goto :erro

echo.
echo  Autoteste do .exe (gera 3 copias de um clipe de teste, compara e exporta um trecho)...
echo  Self-test of the .exe...
if exist autoteste.txt del autoteste.txt
start /wait "" "dist\EternalQuality\EternalQuality.exe" --autoteste "%~dp0autoteste.txt"
type autoteste.txt
findstr /b /c:"AUTOTESTE OK" autoteste.txt >nul
if errorlevel 1 goto :erro

echo.
echo  Pronto! / Done!
echo  dist\EternalQuality\EternalQuality.exe
explorer dist\EternalQuality
echo.
pause
exit /b 0

:erro
echo.
echo  Deu erro. Copie o texto acima e mande para o Claude.
echo  Something went wrong. Copy the text above.
echo.
pause
exit /b 1
