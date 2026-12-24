# -*- coding: utf-8 -*-
"""Prints da janela para o README (uso interno):  python tests/prints.py resultado.pkl pasta_saida"""
import os
import pickle
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6 import QtWidgets  # noqa: E402

import EternalQuality_comparar as comp  # noqa: E402
import EternalQuality_gui as gui  # noqa: E402


def main(arq, pasta):
    app = QtWidgets.QApplication(sys.argv)
    app.setStyleSheet(gui.ESTILO)
    with open(arq, "rb") as f:
        res = pickle.load(f)
    j = gui.Janela()
    j.resize(1400, 940)
    j.entradas = [comp.Entrada(fonte=p.fonte) for p in res.participantes]
    j.res = res
    j.clipe.setText(res.clipe or "a-ha - The Sun Always Shines on T.V. (1985)")
    j._tabela()
    j._mostrar_resultado()
    j._botoes()
    j.show()
    for nome, aba in (("resultado", j.aba_res), ("lupa", j.lupa), ("detalhe", j.grafico), ("fichas", j.fichas)):
        j.abas.setCurrentWidget(aba)
        for _ in range(10):
            app.processEvents()
        j.grab().save(os.path.join(pasta, nome + ".png"))
    j.close()


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
