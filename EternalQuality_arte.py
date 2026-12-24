# -*- coding: utf-8 -*-
"""EternalQuality — desenhos (logo, icone), no estilo da familia Eternal: tela azul, barras laranja/amarela/verde
(qualidade subindo), a linha vermelha da familia e a lupa verde. Fundo escuro."""
from PySide6 import QtCore, QtGui

VERDE = QtGui.QColor("#3ddc84")
LARANJA = QtGui.QColor("#ff9f43")
AZUL = QtGui.QColor("#4aa3ff")
AMARELO = QtGui.QColor("#ffd43b")
VERMELHO = QtGui.QColor("#ff5c5c")
CIANO = QtGui.QColor("#4dd0e1")
FUNDO = QtGui.QColor("#15171c")
PAINEL = QtGui.QColor("#1d2027")
TEXTO = QtGui.QColor("#e8e8e8")
APAGADO = QtGui.QColor("#8a8f98")
CORES_FONTES = ["#3ddc84", "#4aa3ff", "#ff9f43", "#ffd43b", "#ff5c5c", "#4dd0e1", "#c084fc", "#f472b6", "#a3e635",
                "#fb7185"]


def cor_da_letra(letra):
    return QtGui.QColor(CORES_FONTES[(ord(letra[:1] or "A") - 65) % len(CORES_FONTES)])


def desenhar_logo(p: QtGui.QPainter, r: QtCore.QRectF, fundo=True):
    p.save()
    p.setRenderHint(QtGui.QPainter.Antialiasing, True)
    s = min(r.width(), r.height())
    q = QtCore.QRectF(r.center().x() - s / 2, r.center().y() - s / 2, s, s)

    def R(x, y, w, h):
        return QtCore.QRectF(q.left() + s * x, q.top() + s * y, s * w, s * h)
    if fundo:
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(PAINEL)
        p.drawRoundedRect(q, s * 0.2, s * 0.2)
    p.setPen(QtGui.QPen(AZUL, max(1.5, s * 0.045)))
    p.setBrush(QtGui.QColor(20, 32, 46))
    p.drawRoundedRect(R(0.14, 0.18, 0.62, 0.44), s * 0.07, s * 0.07)
    p.setPen(QtCore.Qt.NoPen)
    for x, y, h, cor in ((0.22, 0.44, 0.11, LARANJA), (0.34, 0.36, 0.19, AMARELO), (0.46, 0.27, 0.28, VERDE)):
        p.setBrush(cor)
        p.drawRoundedRect(R(x, y, 0.08, h), s * 0.02, s * 0.02)
    p.setPen(QtGui.QPen(VERMELHO, max(1.5, s * 0.045), QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
    p.drawLine(QtCore.QPointF(q.left() + s * 0.17, q.top() + s * 0.79), QtCore.QPointF(q.left() + s * 0.58,
                                                                                         q.top() + s * 0.79))
    c = QtCore.QPointF(q.left() + s * 0.72, q.top() + s * 0.70)
    p.setPen(QtGui.QPen(FUNDO, max(2.0, s * 0.1)))
    p.setBrush(QtCore.Qt.NoBrush)
    p.drawEllipse(c, s * 0.14, s * 0.14)
    p.setPen(QtGui.QPen(VERDE, max(1.5, s * 0.05)))
    p.drawEllipse(c, s * 0.14, s * 0.14)
    p.setPen(QtGui.QPen(VERDE, max(2.0, s * 0.06), QtCore.Qt.SolidLine, QtCore.Qt.RoundCap))
    p.drawLine(c + QtCore.QPointF(s * 0.1, s * 0.1), c + QtCore.QPointF(s * 0.19, s * 0.19))
    p.restore()


def icone(tamanhos=(16, 24, 32, 48, 64, 128, 256)):
    ic = QtGui.QIcon()
    for t in tamanhos:
        img = QtGui.QImage(t, t, QtGui.QImage.Format_ARGB32_Premultiplied)
        img.fill(QtCore.Qt.transparent)
        p = QtGui.QPainter(img)
        desenhar_logo(p, QtCore.QRectF(0, 0, t, t))
        p.end()
        ic.addPixmap(QtGui.QPixmap.fromImage(img))
    return ic


def salvar_icone(caminho_ico, caminho_png=None):
    img = QtGui.QImage(256, 256, QtGui.QImage.Format_ARGB32_Premultiplied)
    img.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(img)
    desenhar_logo(p, QtCore.QRectF(0, 0, 256, 256))
    p.end()
    ok = img.save(caminho_ico, "ICO")
    if caminho_png:
        img.save(caminho_png, "PNG")
    return ok


def letra_pixmap(letra, tam=26):
    img = QtGui.QPixmap(tam, tam)
    img.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(img)
    p.setRenderHint(QtGui.QPainter.Antialiasing, True)
    p.setPen(QtCore.Qt.NoPen)
    p.setBrush(cor_da_letra(letra))
    p.drawRoundedRect(QtCore.QRectF(0, 0, tam, tam), tam * 0.28, tam * 0.28)
    f = QtGui.QFont()
    f.setPixelSize(int(tam * 0.6))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QtGui.QColor("#111111"))
    p.drawText(QtCore.QRectF(0, 0, tam, tam), QtCore.Qt.AlignCenter, letra)
    p.end()
    return img
