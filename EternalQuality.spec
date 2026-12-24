# -*- mode: python ; coding: utf-8 -*-
# SPDX-License-Identifier: MIT
# EternalQuality.spec - receita do PyInstaller (pyinstaller EternalQuality.spec --noconfirm --clean).
# No Windows basta dar dois cliques em Gerar_EXE.bat. O FFmpeg NAO vai junto (o mesmo do EternalDub).
import sys

ICONE = "EternalQuality.ico" if sys.platform == "win32" else None

QT_QUE_NAO_USA = [
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick", "PySide6.QtWebChannel",
    "PySide6.QtWebSockets", "PySide6.QtWebView", "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic", "PySide6.Qt3DAnimation", "PySide6.Qt3DExtras", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.QtQuickControls2", "PySide6.QtQml", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtGraphs", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtDesigner",
    "PySide6.QtHelp", "PySide6.QtLocation", "PySide6.QtPositioning", "PySide6.QtRemoteObjects",
    "PySide6.QtScxml", "PySide6.QtSpatialAudio", "PySide6.QtTextToSpeech", "PySide6.QtVirtualKeyboard",
    "PySide6.QtHttpServer", "PySide6.QtStateMachine", "PySide6.QtUiTools", "PySide6.QtXml", "PySide6.QtMultimedia",
]

a = Analysis(
    ["EternalQuality_gui.py"],
    pathex=["."],
    binaries=[],
    datas=[("icone.png", "."), ("LICENSE", "."), ("README.md", "."), ("README.pt-BR.md", "."),
           ("CHANGELOG.md", ".")],
    hiddenimports=["EternalQuality_idioma", "EternalQuality_en", "EternalCut_core", "EternalCut_anuncios", "EternalQuality_bordas", "EternalQuality_core", "EternalQuality_dvd", "EternalQuality_localizar",
                   "EternalQuality_metricas", "EternalQuality_comparar", "EternalQuality_placar",
                   "EternalQuality_exportar", "EternalQuality_relatorio", "EternalQuality_pesquisa",
                   "EternalQuality_ia_local", "EternalQuality_capturas",
                   "EternalQuality_arte"],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "pandas", "IPython", "pytest"] + QT_QUE_NAO_USA,
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="EternalQuality", debug=False, strip=False, upx=False,
          console=False, icon=ICONE)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="EternalQuality")
