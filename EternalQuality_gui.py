# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_gui.py - a janela (PySide6).

Fluxo: junte as fontes do mesmo clipe (arquivos, pastas de DVD; "Achar pelo nome…" procura nas suas pastas),
clique em Comparar. O EternalQuality acha o clipe dentro dos arquivos longos, mede a imagem de todas nos mesmos
quadros e mostra o placar, o porque, a lupa e o detalhe por faixa. Depois: Exportar o vencedor (sem perda) e Abrir no
EternalDub (onde entra a musica boa; de la o video vai para o Ambario).

Opcoes de linha de comando: arquivos/pastas para ja abrir; --autoteste [arquivo] (gera clipes de teste com o
FFmpeg, compara e confere o vencedor - usado pelo Gerar_EXE.bat); --gerar-icone.
"""
from __future__ import annotations

import os
import re
import sys
import html
import tempfile
import threading
import time
import traceback

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

import numpy as np

import EternalQuality_arte as arte
import EternalQuality_bordas as bordas
import EternalQuality_comparar as comp
import EternalQuality_core as core
import EternalQuality_dvd as dvd
import EternalQuality_exportar as exp
import EternalQuality_localizar as loc
import EternalQuality_capturas as capt
import EternalQuality_ia_local as ia_local
import EternalQuality_pesquisa as pesq
import EternalQuality_placar as placar
import EternalQuality_relatorio as relatorio
from EternalQuality_idioma import VIRGULA, _t, seletor_de_idioma

NOME_APP = "EternalQuality"


# ---------- textos minimos (igual em todos os apps EternalTools): rotulo curto na tela, detalhe no hover
def ui_dica(texto):
    """Tooltip que quebra linha: o Qt so quebra texto rico."""
    t = texto or ""
    if not t or re.search(r"<(b|br|i|span|p|h\d|a|div|qt|table)\b", t):
        return t
    return "<qt>%s</qt>" % html.escape(t, quote=False).replace("\n", "<br>")


def ui_curto(w, texto, detalhe=""):
    """Texto curto no widget; o texto completo vai para o hover e para o leitor de tela."""
    (w.setTitle if hasattr(w, "setTitle") else w.setText)(texto)
    w.setToolTip(ui_dica(detalhe))
    w.setAccessibleName(re.sub(r"<[^>]+>", " ", detalhe).strip() if detalhe else "")
    return w


def ui_rotulo(texto, detalhe=""):
    """Rotulo de formulario (QtWidgets.QLabel) curto, com o completo no hover."""
    return ui_curto(QtWidgets.QLabel(), texto, detalhe)


def ui_opcao(cb, texto, dado=None, detalhe=""):
    """Item curto num QComboBox, com o completo no hover do item."""
    cb.addItem(texto, dado)
    if detalhe:
        cb.setItemData(cb.count() - 1, ui_dica(detalhe), Qt.ItemDataRole.ToolTipRole)


def ui_info(detalhe):
    """O lugar de um paragrafo de explicacao: so um "i" com o texto no hover."""
    lb = ui_curto(QtWidgets.QLabel(), "ⓘ", detalhe)
    lb.setStyleSheet("color:#9aa0b4;")
    return lb


def aba_registro(abas, indice, log, nome=_t("Registro")):
    """A aba do registro mostra quantas linhas tem (o texto todo fica dentro dela)."""
    def conta(*_):
        n = 0 if log.document().isEmpty() else log.document().blockCount()
        abas.setTabText(indice, "%s · %d" % (nome, n) if n else nome)
    log.document().blockCountChanged.connect(conta)
    conta()



ESTILO = """
QWidget { background: #15171c; color: #e8e8e8; font-size: 10pt; }
QMainWindow, QDialog { background: #15171c; }
QLabel#titulo { font-size: 17pt; font-weight: 700; }
QLabel#sub { color: #8a8f98; }
QLabel#vencedor { font-size: 15pt; font-weight: 700; }
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit, QTextBrowser, QListWidget, QTreeWidget, QTableWidget {
  background: #1d2027; border: 1px solid #2c313b; border-radius: 6px; padding: 4px; selection-background-color: #2f5f8f; }
QHeaderView::section { background: #1d2027; color: #8a8f98; border: none; border-bottom: 1px solid #2c313b; padding: 5px; }
QPushButton { background: #252a33; border: 1px solid #343a46; border-radius: 7px; padding: 6px 14px; }
QPushButton:hover { border-color: #4aa3ff; }
QPushButton:disabled { color: #5a5f68; border-color: #262a31; }
QPushButton#principal { background: #1f6f45; border-color: #3ddc84; font-weight: 700; padding: 8px 22px; font-size: 11pt; }
QPushButton#principal:hover { background: #24834f; }
QPushButton#parar { background: #5a2323; border-color: #ff5c5c; }
QPushButton:checked { background: #1d3a5c; border-color: #4aa3ff; color: #ffffff; }
QProgressBar { background: #1d2027; border: 1px solid #2c313b; border-radius: 6px; text-align: center; height: 18px; }
QProgressBar::chunk { background: #3ddc84; border-radius: 5px; }
QTabWidget::pane { border: 1px solid #2c313b; border-radius: 8px; top: -1px; }
QTabBar::tab { background: #1d2027; border: 1px solid #2c313b; padding: 6px 14px; border-top-left-radius: 7px;
  border-top-right-radius: 7px; margin-right: 2px; color: #b8bcc4; }
QTabBar::tab:selected { background: #252a33; color: #ffffff; border-bottom-color: #252a33; }
QGroupBox { border: 1px solid #2c313b; border-radius: 8px; margin-top: 10px; padding-top: 8px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; color: #4dd0e1; }
QCheckBox::indicator { width: 15px; height: 15px; }
QRadioButton { spacing: 8px; color: #b8bcc4; outline: none; }
QRadioButton:checked { color: #ffffff; }
QRadioButton:disabled { color: #5a5f68; }
QRadioButton::indicator { width: 12px; height: 12px; border: 2px solid #6b7180; border-radius: 8px; background: #15171c; }
QRadioButton::indicator:hover { border-color: #4aa3ff; }
QRadioButton::indicator:checked { border-color: #3ddc84; background: qradialgradient(cx:0.5, cy:0.5, radius:0.5,
  fx:0.5, fy:0.5, stop:0 #3ddc84, stop:0.5 #3ddc84, stop:0.62 #15171c, stop:1 #15171c); }
QRadioButton::indicator:disabled { border-color: #3a3f4a; }
QScrollArea { border: none; }
QToolTip { background: #252a33; color: #e8e8e8; border: 1px solid #4aa3ff; }
QMenu { background: #1d2027; border: 1px solid #2c313b; } QMenu::item:selected { background: #2f5f8f; }
"""


# ----------------------------------------------------------------- tarefas em segundo plano
class Tarefa(QtCore.QThread):
    evento = QtCore.Signal(str, object)
    pronto = QtCore.Signal(object)
    falhou = QtCore.Signal(str, str)

    def __init__(self, funcao, pai=None):
        super().__init__(pai)
        self.funcao = funcao
        self.parar = threading.Event()

    def run(self):
        try:
            r = self.funcao(lambda tipo, dado=None: self.evento.emit(tipo, dado), self.parar)
            self.pronto.emit(r)
        except core.Cancelado:
            self.falhou.emit("cancelado", "")
        except core.ErroQualidade as e:
            self.falhou.emit(str(e), "")
        except Exception as e:      # erro inesperado: texto + detalhes
            self.falhou.emit(_t("Erro inesperado: %s") % e, traceback.format_exc())


class MiniaturasFontes(QtCore.QThread):
    chegou = QtCore.Signal(str, object)

    def __init__(self, ferr, fontes, pai=None):
        super().__init__(pai)
        self.ferr, self.fontes = ferr, list(fontes)
        self.parar = False

    def run(self):
        for f in self.fontes:
            if self.parar:
                return
            img = None
            try:
                h = 72
                w = max(2, int(round(h * f.video.dar / 2)) * 2)
                q, _ = core.ler_quadros(self.ferr, f, f.duracao * 0.4, 1, vf=core.cadeia(escala=(w, h), flags="bicubic"),
                                        tamanho=(w, h), pix="rgb24", tempos=False)
                if q is not None and len(q):
                    a = q[0].copy()
                    img = QtGui.QImage(a.data, w, h, 3 * w, QtGui.QImage.Format_RGB888).copy()
            except Exception:                  # sem miniatura: a lista funciona do mesmo jeito
                img = None
            self.chegou.emit(f.chave, img)


# ----------------------------------------------------------------- logo pintado
class Logo(QtWidgets.QWidget):
    def __init__(self, tam=46, pai=None):
        super().__init__(pai)
        self.setFixedSize(tam, tam)

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        arte.desenhar_logo(p, QtCore.QRectF(self.rect()))
        p.end()


# ----------------------------------------------------------------- grafico do detalhe
class GraficoDetalhe(QtWidgets.QWidget):
    def __init__(self, pai=None):
        super().__init__(pai)
        self.res = None
        self.setMinimumHeight(320)

    def mostrar(self, res):
        self.res = res
        self.update()

    def paintEvent(self, ev):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QtGui.QColor("#1d2027"))
        res = self.res
        centros = res.tela.get("centros") if res else None
        linhas = [(x.letra, x.nat.get("curva_detalhe")) for x in res.participantes] if res else []
        linhas = [l for l in linhas if l[1]]
        if not centros or not linhas:
            p.setPen(arte.APAGADO)
            p.drawText(self.rect(), Qt.AlignCenter, _t("compare 2 fontes"))
            p.end()
            return
        import math
        me, md, mc, mb = 56, 20, 30, 46
        W, H = self.width() - me - md, self.height() - mc - mb
        x0, x1 = math.log(min(centros)), math.log(max(centros))

        def X(c):
            return me + W * (math.log(c) - x0) / max(1e-9, x1 - x0)

        def Y(v):
            return mc + H * (1 - max(0.0, min(1.05, v)) / 1.05)
        p.setPen(QtGui.QPen(QtGui.QColor("#2c313b"), 1))
        f = p.font()
        f.setPointSizeF(8.5)
        p.setFont(f)
        for v in (0, 0.25, 0.5, 0.75, 1.0):
            p.setPen(QtGui.QColor("#2c313b"))
            p.drawLine(QtCore.QPointF(me, Y(v)), QtCore.QPointF(me + W, Y(v)))
            p.setPen(arte.APAGADO)
            p.drawText(QtCore.QRectF(0, Y(v) - 8, me - 8, 16), Qt.AlignRight | Qt.AlignVCenter, "%d%%" % round(v * 100))
        for c in centros:
            p.drawText(QtCore.QRectF(X(c) - 20, mc + H + 6, 40, 16), Qt.AlignCenter, "%d" % round(c))
        p.drawText(QtCore.QRectF(me, self.height() - 20, W, 18), Qt.AlignCenter,
                   _t("linhas de TV →"))
        p.drawText(QtCore.QRectF(me, 6, W, 18), Qt.AlignLeft,
                   _t("detalhe por faixa · 100% = melhor"))
        for k, (letra, curva) in enumerate(linhas):
            cor = arte.cor_da_letra(letra)
            p.setPen(QtGui.QPen(cor, 2.6))
            pts = [QtCore.QPointF(X(c), Y(v)) for c, v in zip(centros, curva)]
            p.drawPolyline(pts)
            p.setBrush(cor)
            for q in pts:
                p.drawEllipse(q, 3, 3)
            p.setBrush(Qt.NoBrush)
            p.drawText(QtCore.QRectF(me + W - 40 - k * 34, 6, 30, 18), Qt.AlignRight, letra)
        p.end()


# ----------------------------------------------------------------- lupa
ZOOMS = (1, 2, 3, 4, 6, 8)


class Deslizador(QtWidgets.QWidget):
    """
    Antes/depois: duas copias ALINHADAS (a mesma tela comum), uma sobre a outra. A linha divide: a esquerda mostra
    uma copia e a direita a outra, no mesmo ponto da imagem. Arrastar com o botao esquerdo move a linha; a roda do
    mouse amplia no ponto do mouse (sem suavizar: cada pixel vira um quadradinho); botao direito ou do meio arrasta
    a imagem; duplo clique volta ao quadro inteiro; as setas movem a linha.
    """
    zoom_mudou = QtCore.Signal(int)          # indice em ZOOMS (a roda do mouse muda o zoom)

    def __init__(self, pai=None):
        super().__init__(pai)
        self.pa = self.pb = None              # QPixmap da esquerda e da direita (mesmo tamanho)
        self.rotulos = (None, None)           # (letra, texto) de cada lado
        self.frac = 0.5                       # posicao da linha, em fracao da largura da IMAGEM
        self.iz = 0                           # indice em ZOOMS
        self.centro = QtCore.QPointF(0, 0)    # ponto da imagem no meio da janela
        self._arrasto = None
        self.setMinimumHeight(320)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.SplitHCursor)
        self.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)

    # ------------------------------------------------------------- dados
    def definir(self, pa, pb, rot_a, rot_b):
        """Troca as imagens; mantem linha, zoom e posicao se o tamanho da tela for o mesmo."""
        novo = self.pa is None or pa is None or pa.size() != self.pa.size()
        self.pa, self.pb, self.rotulos = pa, pb, (rot_a, rot_b)
        if novo and pa is not None:
            self.centro = QtCore.QPointF(pa.width() / 2, pa.height() / 2)
        self.update()

    def definir_zoom(self, iz, ancora=None):
        """Muda o zoom mantendo parado o ponto da imagem sob 'ancora' (posicao na janela; padrao: o meio)."""
        iz = max(0, min(len(ZOOMS) - 1, iz))
        if self.pa is None:
            self.iz = iz
            return
        if ancora is None:
            ancora = QtCore.QPointF(self.width() / 2, self.height() / 2)
        pt = self._para_imagem(ancora)
        self.iz = iz
        s = self._escala()
        self.centro = pt - (ancora - QtCore.QPointF(self.width() / 2, self.height() / 2)) / s
        self._normalizar()
        self.update()

    # ------------------------------------------------------------- geometria
    def _escala(self):
        W, H = self.pa.width(), self.pa.height()
        return min(self.width() / max(1, W), self.height() / max(1, H)) * ZOOMS[self.iz]

    def _origem(self):
        """Canto de cima da imagem na janela (sem deixar faixa vazia quando a imagem e maior que a janela)."""
        s = self._escala()
        iw, ih = self.pa.width() * s, self.pa.height() * s

        def eixo(tam_janela, tam_img, c):
            if tam_img <= tam_janela:
                return (tam_janela - tam_img) / 2
            return min(0.0, max(tam_janela - tam_img, tam_janela / 2 - c * s))
        return eixo(self.width(), iw, self.centro.x()), eixo(self.height(), ih, self.centro.y()), s

    def _normalizar(self):
        ox, oy, s = self._origem()
        self.centro = QtCore.QPointF((self.width() / 2 - ox) / s, (self.height() / 2 - oy) / s)

    def _para_imagem(self, pos):
        ox, oy, s = self._origem()
        return QtCore.QPointF((pos.x() - ox) / s, (pos.y() - oy) / s)

    def _linha_x(self):
        ox, _oy, s = self._origem()
        return ox + self.frac * self.pa.width() * s

    # ------------------------------------------------------------- desenho
    def paintEvent(self, _ev):
        p = QtGui.QPainter(self)
        p.fillRect(self.rect(), QtGui.QColor("#0f1115"))
        if self.pa is None or self.pb is None:
            p.setPen(QtGui.QColor("#6b7080"))
            p.drawText(self.rect(), Qt.AlignCenter, _t("Escolha duas cópias"))
            p.end()
            return
        ox, oy, s = self._origem()
        W, H = self.pa.width(), self.pa.height()
        alvo = QtCore.QRectF(ox, oy, W * s, H * s)
        vis = alvo.intersected(QtCore.QRectF(self.rect()))
        fonte = QtCore.QRectF((vis.x() - ox) / s, (vis.y() - oy) / s, vis.width() / s, vis.height() / s)
        # reduzido: suavizar (senao serrilha); ampliado: pixel puro, como na lupa lado a lado
        p.setRenderHint(QtGui.QPainter.SmoothPixmapTransform, s < 1.0)
        xl = self._linha_x()
        for pm, faixa in ((self.pa, QtCore.QRectF(0, 0, xl, self.height())),
                          (self.pb, QtCore.QRectF(xl, 0, self.width() - xl, self.height()))):
            p.save()
            p.setClipRect(faixa)
            p.drawPixmap(vis, pm, fonte)
            p.restore()
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        # a linha e a alca (circulo com as duas setas)
        if vis.left() - 1 <= xl <= vis.right() + 1:
            p.setPen(QtGui.QPen(QtGui.QColor(255, 255, 255, 235), 2))
            p.drawLine(QtCore.QPointF(xl, vis.top()), QtCore.QPointF(xl, vis.bottom()))
            cy = vis.center().y()
            p.setBrush(QtGui.QColor(15, 17, 21, 170))
            p.setPen(QtGui.QPen(QtGui.QColor("white"), 2.5))
            p.drawEllipse(QtCore.QPointF(xl, cy), 17, 17)
            p.setPen(Qt.NoPen)
            p.setBrush(QtGui.QColor("white"))
            for d in (-1, 1):
                p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(xl + d * 3, cy - 6), QtCore.QPointF(xl + d * 3, cy + 6),
                                               QtCore.QPointF(xl + d * 10, cy)]))
        # rotulos nos cantos de cima (qual copia esta de cada lado)
        fm = QtGui.QFontMetrics(p.font())
        for lado, rot in enumerate(self.rotulos):
            if not rot:
                continue
            letra, texto = rot
            texto = fm.elidedText(texto, Qt.ElideMiddle, int(max(60, vis.width() / 2 - 70)))
            larg = 22 + 8 + fm.horizontalAdvance(texto) + 12
            x = vis.left() + 10 if lado == 0 else vis.right() - 10 - larg
            caixa = QtCore.QRectF(x, vis.top() + 10, larg, 30)
            p.setPen(Qt.NoPen)
            p.setBrush(QtGui.QColor(15, 17, 21, 190))
            p.drawRoundedRect(caixa, 7, 7)
            p.drawPixmap(int(x + 5), int(caixa.top() + 4), arte.letra_pixmap(letra, 22))
            p.setPen(QtGui.QColor("#e8e9ee"))
            p.drawText(QtCore.QRectF(x + 32, caixa.top(), larg - 36, 30), Qt.AlignVCenter | Qt.AlignLeft, texto)
        if ZOOMS[self.iz] > 1:
            p.setPen(QtGui.QColor("#9aa0b4"))
            p.drawText(QtCore.QRectF(vis.left(), vis.bottom() - 24, vis.width() - 10, 20),
                       Qt.AlignRight | Qt.AlignVCenter, "%d×" % ZOOMS[self.iz])
        p.end()

    # ------------------------------------------------------------- mouse e teclado
    def _por_linha(self, x):
        ox, _oy, s = self._origem()
        self.frac = max(0.0, min(1.0, (x - ox) / max(1e-6, self.pa.width() * s)))
        self.update()

    def mousePressEvent(self, ev):
        if self.pa is None:
            return
        pos = ev.position()
        if ev.button() == Qt.LeftButton:
            self._arrasto = ("linha",)
            self._por_linha(pos.x())
        elif ev.button() in (Qt.RightButton, Qt.MiddleButton):
            self._arrasto = ("mover", pos, QtCore.QPointF(self.centro))
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, ev):
        if not self._arrasto or self.pa is None:
            return
        pos = ev.position()
        if self._arrasto[0] == "linha":
            self._por_linha(pos.x())
        else:
            _, p0, c0 = self._arrasto
            self.centro = c0 - (pos - p0) / self._escala()
            self._normalizar()
            self.update()

    def mouseReleaseEvent(self, _ev):
        self._arrasto = None
        self.setCursor(Qt.SplitHCursor)

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.LeftButton and self.pa is not None:
            self.definir_zoom(0)
            self.zoom_mudou.emit(self.iz)

    def wheelEvent(self, ev):
        if self.pa is None:
            return
        passos = 1 if ev.angleDelta().y() > 0 else (-1 if ev.angleDelta().y() < 0 else 0)
        if passos:
            self.definir_zoom(self.iz + passos, ev.position())
            self.zoom_mudou.emit(self.iz)
        ev.accept()

    def keyPressEvent(self, ev):
        passo = 0.10 if ev.modifiers() & Qt.ShiftModifier else 0.02
        if ev.key() == Qt.Key_Left:
            self.frac = max(0.0, self.frac - passo)
        elif ev.key() == Qt.Key_Right:
            self.frac = min(1.0, self.frac + passo)
        else:
            return super().keyPressEvent(ev)
        self.update()

    def resizeEvent(self, ev):
        if self.pa is not None:
            self._normalizar()
        super().resizeEvent(ev)


class PainelLupa(QtWidgets.QWidget):
    def __init__(self, pai=None):
        super().__init__(pai)
        self.res = None
        self._pixmaps = {}
        self._rotulo = {}
        lay = QtWidgets.QVBoxLayout(self)
        topo = QtWidgets.QHBoxLayout()
        # modo: deslizador (antes/depois) ou lado a lado
        self.bt_deslizar = ui_curto(QtWidgets.QPushButton(), _t("Deslizar"),
                                    _t("Uma cópia sobre a outra, alinhadas: arraste a linha para comparar"))
        self.bt_lado = ui_curto(QtWidgets.QPushButton(), _t("Lado a lado"),
                                _t("Todas as cópias, uma ao lado da outra"))
        self.grupo_modo = QtWidgets.QButtonGroup(self)
        for k, b in enumerate((self.bt_deslizar, self.bt_lado)):
            b.setCheckable(True)
            self.grupo_modo.addButton(b, k)
            topo.addWidget(b)
        self.bt_deslizar.setChecked(True)
        self.grupo_modo.idClicked.connect(self._trocar_modo)
        topo.addSpacing(8)
        self.cmb = QtWidgets.QComboBox()
        self.cmb.currentIndexChanged.connect(self._mostrar)
        topo.addWidget(QtWidgets.QLabel(_t("Instante:")))
        topo.addWidget(self.cmb, 1)
        # as duas copias do deslizador
        self.esq, self.dir = QtWidgets.QComboBox(), QtWidgets.QComboBox()
        self.esq.setToolTip(ui_dica(_t("Cópia à esquerda da linha")))
        self.dir.setToolTip(ui_dica(_t("Cópia à direita da linha")))
        self.trocar = ui_curto(QtWidgets.QToolButton(), "⇄", _t("Trocar os lados"))
        self.trocar.clicked.connect(self._trocar_lados)
        self.caixa_par = QtWidgets.QWidget()
        lp = QtWidgets.QHBoxLayout(self.caixa_par)
        lp.setContentsMargins(0, 0, 0, 0)
        lp.addWidget(self.esq)
        lp.addWidget(self.trocar)
        lp.addWidget(self.dir)
        topo.addWidget(self.caixa_par)
        for c in (self.esq, self.dir):
            c.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
            c.setMinimumContentsLength(16)
            c.currentIndexChanged.connect(self._mostrar_deslizador)
        self.zoom = QtWidgets.QComboBox()
        self.zoom.addItems(["%d×" % z for z in ZOOMS])
        self.zoom.setCurrentIndex(1)
        self.zoom.currentIndexChanged.connect(self._zoom_escolhido)
        topo.addWidget(ui_curto(QtWidgets.QLabel(""), "Zoom:", _t("Ampliar o recorte:")))
        topo.addWidget(self.zoom)
        self.info = ui_info("")
        topo.addWidget(self.info)
        lay.addLayout(topo)
        self.pilha = QtWidgets.QStackedWidget()
        self.desl = Deslizador()
        self.desl.zoom_mudou.connect(self._zoom_da_roda)
        self.pilha.addWidget(self.desl)
        self.area = QtWidgets.QScrollArea()
        self.area.setWidgetResizable(True)
        self.dentro = QtWidgets.QWidget()
        self.grade = QtWidgets.QGridLayout(self.dentro)
        self.grade.setSpacing(10)
        self.area.setWidget(self.dentro)
        self.pilha.addWidget(self.area)
        lay.addWidget(self.pilha, 1)
        self._zoom_desl = 0          # o deslizador abre no quadro inteiro; o lado a lado em 2×
        self._zoom_lado = 1
        self._trocar_modo(0)

    # ------------------------------------------------------------- modo
    def _deslizando(self):
        return self.pilha.currentIndex() == 0

    def _trocar_modo(self, k):
        self.pilha.setCurrentIndex(k)
        self.caixa_par.setVisible(k == 0)
        self.zoom.blockSignals(True)
        self.zoom.setCurrentIndex(self._zoom_desl if k == 0 else self._zoom_lado)
        self.zoom.blockSignals(False)
        self.info.setToolTip(ui_dica(
            _t("As duas cópias alinhadas, no mesmo ponto da imagem. Arraste a linha (ou ← →). Roda do mouse: zoom "
               "no ponto do mouse, sem suavizar. Botão direito ou do meio: mover. Duplo clique: quadro inteiro.")
            if k == 0 else
            _t("Em cima: o quadro inteiro como cada cópia é. Embaixo: o mesmo pedaço das cópias alinhadas, sem "
               "suavizar (o detalhe que sobrou, os blocos, o ruído).")))
        self._mostrar()

    def _zoom_escolhido(self, iz):
        if self._deslizando():
            self._zoom_desl = iz
            self.desl.definir_zoom(iz)
        else:
            self._zoom_lado = iz
            self._mostrar_lado()

    def _zoom_da_roda(self, iz):
        self._zoom_desl = iz
        self.zoom.blockSignals(True)
        self.zoom.setCurrentIndex(iz)
        self.zoom.blockSignals(False)

    # ------------------------------------------------------------- dados
    def mostrar(self, res):
        self.res = res
        self._pixmaps = {}
        self.cmb.blockSignals(True)
        self.cmb.clear()
        for lp in res.lupas:
            self.cmb.addItem(core.fmt_tempo(lp["t_ref"]))
        self.cmb.blockSignals(False)
        # o par padrao: o 1o contra o 2o colocado
        pos = {res.participantes[i].letra: n + 1 for n, i in enumerate(res.ordem)}
        letras = [p.letra for p in res.participantes]
        letras.sort(key=lambda l: pos.get(l, 99))
        nomes = {p.letra: p.fonte.nome for p in res.participantes}
        self._rotulo = {l: ("%dº · %s" % (pos[l], nomes.get(l, "")) if l in pos else nomes.get(l, ""))
                        for l in letras}
        for c, padrao in ((self.esq, 0), (self.dir, 1)):
            c.blockSignals(True)
            c.clear()
            for l in letras:
                c.addItem(QtGui.QIcon(arte.letra_pixmap(l, 18)), self._rotulo[l], l)
                c.setItemData(c.count() - 1, nomes.get(l, ""), Qt.ToolTipRole)
            c.setCurrentIndex(min(padrao, c.count() - 1))
            c.blockSignals(False)
        self.desl.pa = None
        self.desl.iz = self._zoom_desl
        self._mostrar()

    def _pixmap(self, k, tipo, letra):
        chave = (k, tipo, letra)
        if chave not in self._pixmaps:
            pm = QtGui.QPixmap()
            pm.loadFromData(self.res.lupas[k][tipo][letra], "PNG")
            self._pixmaps[chave] = pm
        return self._pixmaps[chave]

    def _mostrar(self, *_):
        if self._deslizando():
            self._mostrar_deslizador()
        else:
            self._mostrar_lado()

    def _trocar_lados(self):
        a, b = self.esq.currentIndex(), self.dir.currentIndex()
        for c, i in ((self.esq, b), (self.dir, a)):
            c.blockSignals(True)
            c.setCurrentIndex(i)
            c.blockSignals(False)
        self._mostrar_deslizador()

    def _mostrar_deslizador(self, *_):
        if not self.res or not self.res.lupas:
            self.desl.definir(None, None, None, None)
            return
        k = max(0, self.cmb.currentIndex())
        lp = self.res.lupas[k]
        # a tela comum inteira (1.5); resultados antigos so tem o recorte alinhado
        tipo = "alinhadas" if lp.get("alinhadas") else "recortes"
        la, lb = self.esq.currentData(), self.dir.currentData()
        if la not in lp.get(tipo, {}) or lb not in lp.get(tipo, {}):
            self.desl.definir(None, None, None, None)
            return
        self.desl.definir(self._pixmap(k, tipo, la), self._pixmap(k, tipo, lb),
                          (la, self._rotulo.get(la, la)), (lb, self._rotulo.get(lb, lb)))

    def _limpar(self):
        while self.grade.count():
            it = self.grade.takeAt(0)
            if it.widget():
                it.widget().deleteLater()

    def _mostrar_lado(self):
        self._limpar()
        if not self.res or not self.res.lupas:
            return
        k = max(0, self.cmb.currentIndex())
        lp = self.res.lupas[k]
        z = ZOOMS[self.zoom.currentIndex()]
        letras = [p.letra for p in self.res.participantes if p.letra in lp["inteiras"]]
        nomes = {p.letra: p.fonte.nome for p in self.res.participantes}
        por_linha = 3 if len(letras) > 4 else max(1, len(letras))
        for n, l in enumerate(letras):
            col, bloco = n % por_linha, (n // por_linha) * 4
            cab = QtWidgets.QLabel()
            cab.setPixmap(arte.letra_pixmap(l, 22))
            nome = QtWidgets.QLabel(nomes.get(l, ""))
            nome.setObjectName("sub")
            nome.setWordWrap(True)
            caixa = QtWidgets.QHBoxLayout()
            w = QtWidgets.QWidget()
            w.setLayout(caixa)
            caixa.addWidget(cab)
            caixa.addWidget(nome, 1)
            self.grade.addWidget(w, bloco, col)
            img = QtWidgets.QLabel()
            img.setPixmap(self._pixmap(k, "inteiras", l).scaledToHeight(220, Qt.SmoothTransformation))
            self.grade.addWidget(img, bloco + 1, col)
            if l in lp["recortes"]:
                pr = self._pixmap(k, "recortes", l)
                # ampliar = recortar o centro e esticar sem suavizar (o quadradinho continua do mesmo tamanho)
                cw, ch = max(8, pr.width() // z), max(8, pr.height() // z)
                centro = pr.copy((pr.width() - cw) // 2, (pr.height() - ch) // 2, cw, ch)
                rec = QtWidgets.QLabel()
                rec.setPixmap(centro.scaled(cw * z, ch * z, Qt.IgnoreAspectRatio, Qt.FastTransformation))
                rec.setToolTip(_t("Mesmo pedaço das cópias alinhadas, ampliado %d× sem suavizar") % z)
                self.grade.addWidget(rec, bloco + 2, col)
        self.grade.setRowStretch(self.grade.rowCount(), 1)


# ----------------------------------------------------------------- dialogos
class DialogoTrecho(QtWidgets.QDialog):
    """Escolher o trecho do clipe numa fonte (capitulo do DVD/MKV ou inicio e fim a mao), com previa."""

    def __init__(self, ferr, entrada, pai=None):
        super().__init__(pai)
        self.ferr, self.e = ferr, entrada
        f = entrada.fonte
        self.setWindowTitle(_t("Trecho — %s") % f.nome)
        self.resize(820, 600)
        lay = QtWidgets.QVBoxLayout(self)
        info = ui_curto(QtWidgets.QLabel(), "%s · %s" % (f.nome, core.fmt_tempo(f.duracao)), "%s\n%s" % (f.caminho, f.resumo()))
        info.setWordWrap(True)
        lay.addWidget(info)
        if f.capitulos:
            lay.addWidget(ui_curto(QtWidgets.QLabel(""), _t("Capítulos"), _t("Capítulos (clique para usar):")))
            self.lista = QtWidgets.QListWidget()
            for k, (a, b, t) in enumerate(f.capitulos):
                self.lista.addItem("%s  ·  %s → %s  ·  %s" % (t or (_t("Capítulo %d") % (k + 1)), core.fmt_tempo(a),
                                                            core.fmt_tempo(b), core.fmt_duracao(b - a)))
            self.lista.currentRowChanged.connect(self._capitulo)
            self.lista.setMaximumHeight(170)
            lay.addWidget(self.lista)
        form = QtWidgets.QHBoxLayout()
        self.ini = QtWidgets.QLineEdit(core.fmt_tempo(entrada.trecho[0]) if entrada.trecho else "0:00" + VIRGULA + "0")
        self.fim = QtWidgets.QLineEdit(core.fmt_tempo(entrada.trecho[1]) if entrada.trecho else core.fmt_tempo(f.duracao))
        for w in (self.ini, self.fim):
            w.setMaximumWidth(140)
            w.editingFinished.connect(self._previa)
        form.addWidget(QtWidgets.QLabel(_t("Começo:")))
        form.addWidget(self.ini)
        form.addSpacing(20)
        form.addWidget(QtWidgets.QLabel(_t("Fim:")))
        form.addWidget(self.fim)
        form.addStretch(1)
        bt = ui_curto(QtWidgets.QPushButton(""), _t("Ver"), _t("Ver os quadros"))
        bt.clicked.connect(self._previa)
        form.addWidget(bt)
        lay.addLayout(form)
        prev = QtWidgets.QHBoxLayout()
        self.p0, self.p1 = QtWidgets.QLabel(), QtWidgets.QLabel()
        for w in (self.p0, self.p1):
            w.setMinimumSize(360, 270)
            w.setAlignment(Qt.AlignCenter)
            w.setStyleSheet("background:#0f1115; border-radius:8px;")
            prev.addWidget(w)
        lay.addLayout(prev)
        self.ref = ui_curto(QtWidgets.QCheckBox(""), _t("★ Referência"), _t("Usar esta fonte como REFERÊNCIA (o clipe é procurado nas outras a partir dela)"))
        self.ref.setChecked(entrada.referencia or True)
        lay.addWidget(self.ref)
        for w in (self.ini, self.fim):
            w.setToolTip(ui_dica(_t("Tempos como 3:45,2 ou 1:02:03. Basta marcar o trecho numa fonte: nas outras o "
                                 "EternalQuality acha sozinho.")))
        bb = QtWidgets.QDialogButtonBox()
        self.bt_ok = bb.addButton(_t("Usar"), QtWidgets.QDialogButtonBox.AcceptRole)
        bt_tudo = bb.addButton(_t("Arquivo inteiro"), QtWidgets.QDialogButtonBox.ResetRole)
        bb.addButton(_t("Cancelar"), QtWidgets.QDialogButtonBox.RejectRole)
        bb.accepted.connect(self._aceitar)
        bb.rejected.connect(self.reject)
        bt_tudo.clicked.connect(self._tudo)
        lay.addWidget(bb)
        self.resultado = None
        QtCore.QTimer.singleShot(50, self._previa)

    def _capitulo(self, i):
        a, b, _ = self.e.fonte.capitulos[i]
        self.ini.setText(core.fmt_tempo(a))
        self.fim.setText(core.fmt_tempo(b))
        self._previa()

    def _quadro(self, t):
        f = self.e.fonte
        v = f.video
        h = 270
        w = int(round(h * v.dar / 2)) * 2 or 360
        try:
            q, _ = core.ler_quadros(self.ferr, f, max(0.0, min(f.duracao - 0.05, t)), 1,
                                    vf=core.cadeia(escala=(w, h), flags="bicubic"), tamanho=(w, h), pix="rgb24",
                                    tempos=False)
        except core.ErroQualidade:
            return None
        if q is None or not len(q):
            return None
        a = q[0].copy()
        img = QtGui.QImage(a.data, w, h, 3 * w, QtGui.QImage.Format_RGB888).copy()
        return QtGui.QPixmap.fromImage(img)

    def _previa(self):
        try:
            a, b = core.ler_tempo(self.ini.text()), core.ler_tempo(self.fim.text())
        except ValueError:
            return
        QtWidgets.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for lab, t in ((self.p0, a + 0.5), (self.p1, b - 0.5)):
                pm = self._quadro(t)
                if pm is not None:
                    lab.setPixmap(pm)
                else:
                    lab.setText(_t("(sem imagem)"))
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()

    def _tudo(self):
        self.resultado = (None, self.ref.isChecked())
        self.accept()

    def _aceitar(self):
        try:
            a, b = core.ler_tempo(self.ini.text()), core.ler_tempo(self.fim.text())
        except ValueError as e:
            QtWidgets.QMessageBox.warning(self, NOME_APP, _t("Tempo inválido: %s") % e)
            return
        if b - a < 2:
            QtWidgets.QMessageBox.warning(self, NOME_APP, _t("O trecho precisa ter pelo menos 2 segundos."))
            return
        a, b = max(0.0, a), min(self.e.fonte.duracao, b)
        self.resultado = ((a, b), self.ref.isChecked())
        self.accept()


class DialogoProcurar(QtWidgets.QDialog):
    """Achar as copias do clipe nas pastas, pelo nome (sem ligar para acentos e pontuacao)."""

    def __init__(self, cfg, termo, pai=None):
        super().__init__(pai)
        self.cfg = cfg
        self.setWindowTitle(_t("Achar fontes"))
        self.resize(900, 620)
        lay = QtWidgets.QVBoxLayout(self)
        f = QtWidgets.QHBoxLayout()
        f.addWidget(ui_curto(QtWidgets.QLabel(""), _t("Nome:"), _t("Palavras do nome:")))
        self.termo = QtWidgets.QLineEdit(termo)
        self.termo.setPlaceholderText(_t("ex.: sun always shines tv"))
        f.addWidget(self.termo, 1)
        self.bt = QtWidgets.QPushButton(_t("Procurar"))
        self.bt.setObjectName("principal")
        self.bt.clicked.connect(self._procurar)
        f.addWidget(self.bt)
        lay.addLayout(f)
        g = ui_curto(QtWidgets.QGroupBox(""), _t("Pastas"), _t("Pastas onde procurar (com as subpastas)"))
        gl = QtWidgets.QHBoxLayout(g)
        self.pastas = QtWidgets.QListWidget()
        self.pastas.setMaximumHeight(110)
        for p in cfg.get("pastas_busca", []):
            self.pastas.addItem(p)
        gl.addWidget(self.pastas, 1)
        col = QtWidgets.QVBoxLayout()
        b1 = ui_curto(QtWidgets.QPushButton(""), _t("+ Pasta"), _t("Adicionar pasta…"))
        b1.clicked.connect(self._add_pasta)
        b2 = QtWidgets.QPushButton(_t("Tirar"))
        b2.clicked.connect(lambda: [self.pastas.takeItem(self.pastas.row(i)) for i in self.pastas.selectedItems()])
        col.addWidget(b1)
        col.addWidget(b2)
        col.addStretch(1)
        gl.addLayout(col)
        lay.addWidget(g)
        self.lista = QtWidgets.QTreeWidget()
        self.lista.setHeaderLabels([_t("Arquivo"), _t("Tamanho"), _t("Pasta")])
        self.lista.setRootIsDecorated(False)
        self.lista.header().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        lay.addWidget(self.lista, 1)
        self.status = ui_curto(QtWidgets.QLabel(), "ⓘ DVDs", _t("DVDs (VIDEO_TS) entram se o nome da pasta do disco casar. Um DVD de "
                                       "compilação sem o nome do clipe pode ser adicionado à mão: o clipe é achado "
                                       "dentro dele."))
        self.status.setObjectName("sub")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        bb = QtWidgets.QDialogButtonBox()
        bb.addButton(_t("Adicionar"), QtWidgets.QDialogButtonBox.AcceptRole)
        bb.addButton(_t("Fechar"), QtWidgets.QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.tarefa = None

    def _add_pasta(self):
        p = QtWidgets.QFileDialog.getExistingDirectory(self, _t("Pasta onde procurar"))
        if p:
            self.pastas.addItem(os.path.normpath(p))

    def _procurar(self):
        pastas = [self.pastas.item(i).text() for i in range(self.pastas.count())]
        if not pastas:
            QtWidgets.QMessageBox.information(self, NOME_APP, _t("Adicione pelo menos uma pasta (ex.: o disco D:\\)."))
            return
        self.cfg.set("pastas_busca", pastas)
        self.lista.clear()
        self.bt.setEnabled(False)
        self.status.setText(_t("Procurando…"))
        termo = self.termo.text()

        def tarefa(emitir, parar):
            return core.procurar_fontes(pastas, termo, parar, lambda it: emitir("achou", it))
        self.tarefa = Tarefa(tarefa, self)
        self.tarefa.evento.connect(self._achou)
        self.tarefa.pronto.connect(lambda r: self._fim(len(r)))
        self.tarefa.falhou.connect(lambda m, d: self._fim(-1, m))
        self.tarefa.start()

    def _achou(self, tipo, it):
        if tipo != "achou":
            return
        w = QtWidgets.QTreeWidgetItem([("[DVD] " if it["tipo"] == "dvd" else "") + it["nome"],
                                       core.tamanho_legivel(it.get("tamanho", 0)) if it.get("tamanho") else "",
                                       os.path.dirname(it["caminho"])])
        w.setData(0, Qt.UserRole, it["caminho"])
        w.setCheckState(0, Qt.Checked)
        self.lista.addTopLevelItem(w)

    def _fim(self, n, msg=""):
        self.bt.setEnabled(True)
        ui_curto(self.status, "✓ %d" % n if n >= 0 else msg, _t("Desmarque o que não é o mesmo clipe.") if n >= 0 else msg)

    def escolhidos(self):
        out = []
        for i in range(self.lista.topLevelItemCount()):
            it = self.lista.topLevelItem(i)
            if it.checkState(0) == Qt.Checked:
                out.append(it.data(0, Qt.UserRole))
        return out

    def closeEvent(self, ev):
        if self.tarefa and self.tarefa.isRunning():
            self.tarefa.parar.set()
            self.tarefa.wait(3000)
        super().closeEvent(ev)


class DialogoOpcoes(QtWidgets.QDialog):
    def __init__(self, cfg, pai=None):
        super().__init__(pai)
        self.cfg = cfg
        self.setWindowTitle(_t("Opções"))
        self.resize(700, 640)
        externo = QtWidgets.QVBoxLayout(self)
        abas = QtWidgets.QTabWidget()
        externo.addWidget(abas, 1)
        pag1 = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(pag1)
        abas.addTab(pag1, _t("Comparação"))
        pag2 = QtWidgets.QWidget()
        lay_ia = QtWidgets.QVBoxLayout(pag2)
        abas.addTab(pag2, _t("Edições (IA)"))
        self.abas = abas
        g = ui_curto(QtWidgets.QGroupBox(""), _t("Pesos"), _t("Pesos dos critérios (o áudio nunca entra)"))
        fl = QtWidgets.QFormLayout(g)
        pesos = dict(placar.PESOS_PADRAO, **(cfg.get("pesos") or {}))
        self.pesos = {}
        for k in placar.PESOS_PADRAO:
            s = QtWidgets.QSpinBox()
            s.setRange(0, 100)
            s.setValue(int(pesos[k]))
            s.setToolTip(placar.EXPLICA[k])
            self.pesos[k] = s
            fl.addRow(placar.NOMES[k] + ":", s)
        bt = ui_curto(QtWidgets.QPushButton(""), _t("↺ Padrão"), _t("Voltar ao padrão"))
        bt.clicked.connect(lambda: [self.pesos[k].setValue(v) for k, v in placar.PESOS_PADRAO.items()])
        fl.addRow("", bt)
        lay.addWidget(g)
        g2 = QtWidgets.QGroupBox(_t("Análise"))
        f2 = QtWidgets.QFormLayout(g2)
        self.mom = QtWidgets.QSpinBox()
        self.mom.setRange(6, 40)
        self.mom.setValue(int(cfg.get("momentos", 16)))
        self.mom.setToolTip(ui_dica(_t("Quantos instantes do clipe são medidos em todas as fontes (mais = mais firme e mais lento)")))
        f2.addRow(ui_rotulo(_t("Momentos:"), _t("Momentos medidos:")), self.mom)
        self.alt = QtWidgets.QComboBox()
        for h in (576, 720, 1080, 1440, 2160):
            self.alt.addItem(_t("%d linhas") % h, h)
        self.alt.setCurrentIndex(max(0, self.alt.findData(int(cfg.get("altura_max", 1080)))))
        self.alt.setToolTip(ui_dica(_t("Altura máxima da tela comum onde as fontes são comparadas (4K acima disso é reduzido)")))
        f2.addRow(ui_rotulo(_t("Tela:"), _t("Tela comum até:")), self.alt)
        lay.addWidget(g2)
        g3 = ui_curto(QtWidgets.QGroupBox(""), _t("Programas"), _t("Programas e pastas"))
        f3 = QtWidgets.QFormLayout(g3)
        f3.addRow("Idioma / Language:", seletor_de_idioma(
            pai, antes=self.accept, argumentos=lambda: [e.fonte.caminho for e in getattr(pai, "entradas", [])]))
        self.ffmpeg = self._caminho(cfg.get("ffmpeg", ""), _t("automático"))
        self.ffprobe = self._caminho(cfg.get("ffprobe", ""), _t("automático"))
        self.saida = self._caminho(cfg.get("pasta_saida", ""), _t("Vídeos\\EternalQuality"), pasta=True)
        self.dub = self._caminho(cfg.get("eternaldub", ""), _t("automático"))
        f3.addRow("FFmpeg:", self.ffmpeg[0])
        f3.addRow("ffprobe:", self.ffprobe[0])
        f3.addRow(ui_rotulo(_t("Saída:"), _t("Pasta de saída:")), self.saida[0])
        f3.addRow("EternalDub:", self.dub[0])
        bt_cache = ui_curto(QtWidgets.QPushButton(""), _t("Limpar cache"), _t("Limpar o cache das impressões digitais"))
        bt_cache.clicked.connect(lambda: QtWidgets.QMessageBox.information(
            self, NOME_APP, _t("%d arquivo(s) de cache apagado(s).") % core.limpar_cache()))
        f3.addRow("", bt_cache)
        lay.addWidget(g3)
        lay.addStretch(1)
        g5 = ui_curto(QtWidgets.QGroupBox(""), _t("IA local"), _t("IA local — grátis, no seu PC (Ollama)"))
        f5 = QtWidgets.QFormLayout(g5)
        self.motor = QtWidgets.QComboBox()
        ui_opcao(self.motor, _t("IA local"), "local", _t("IA local (grátis)"))
        ui_opcao(self.motor, _t("Claude · pago"), "claude", _t("Claude (pesquisa sozinho na internet; pago)"))
        self.motor.setCurrentIndex(max(0, self.motor.findData(cfg.get("ia_motor", "local"))))
        f5.addRow(ui_rotulo(_t("Padrão:"), _t("Usar por padrão:")), self.motor)
        self.modelo_local = QtWidgets.QComboBox()
        self.modelo_local.setEditable(True)
        for mid, rot in ia_local.MODELOS:
            ui_opcao(self.modelo_local, mid, mid, rot)
        atual_local = cfg.get("ia_modelo_local", ia_local.MODELO_PADRAO)
        i = self.modelo_local.findData(atual_local)
        if i >= 0:
            self.modelo_local.setCurrentIndex(i)
        else:
            self.modelo_local.setEditText(atual_local)
        self.modelo_local.setToolTip(ui_dica(_t("Qualquer modelo do Ollama serve (o nome como no 'ollama list'); os que leem "
                                     "imagem podem receber as capturas")))
        f5.addRow(_t("Modelo:"), self.modelo_local)
        self.ollama_url = QtWidgets.QLineEdit(cfg.get("ollama_url", "") or "")
        self.ollama_url.setPlaceholderText(ia_local.OLLAMA_URL)
        f5.addRow(ui_rotulo("Ollama:", _t("Endereço do Ollama:")), self.ollama_url)
        self.contexto = QtWidgets.QComboBox()
        for v in (8192, 12288, 16384, 32768):
            self.contexto.addItem("%d%s" % (v, " ★" if v == ia_local.CONTEXTO_PADRAO else ""), v)
        self.contexto.setCurrentIndex(max(0, self.contexto.findData(int(cfg.get("ia_contexto",
                                                                                 ia_local.CONTEXTO_PADRAO)))))
        self.contexto.setToolTip(_t("Quanto texto a IA lê de uma vez. Mais = mais memória e mais lento"))
        f5.addRow(ui_rotulo(_t("Contexto:"), _t("Memória de leitura:")), self.contexto)
        lay_ia.addWidget(g5)
        g4 = ui_curto(QtWidgets.QGroupBox(""), _t("Claude · pago"), _t("Claude, pela API da Anthropic (opcional, pago)"))
        f4 = QtWidgets.QFormLayout(g4)
        linha = QtWidgets.QHBoxLayout()
        self.chave = QtWidgets.QLineEdit()
        self.chave.setEchoMode(QtWidgets.QLineEdit.Password)
        atual = pesq.ler_chave()
        self.chave.setPlaceholderText((_t("guardada: ") + pesq.chave_mascarada(atual)) if atual else
                                      "sk-ant-…")
        bt_teste = QtWidgets.QPushButton(_t("Testar"))
        bt_teste.clicked.connect(self._testar_chave)
        linha.addWidget(self.chave, 1)
        linha.addWidget(bt_teste)
        f4.addRow(ui_rotulo(_t("Chave:"), _t("Chave da API:")), linha)
        self.modelo = QtWidgets.QComboBox()
        for mid, rot in pesq.MODELOS:
            ui_opcao(self.modelo, rot.split(" (")[0], mid, rot)
        self.modelo.setCurrentIndex(max(0, self.modelo.findData(cfg.get("ia_modelo", pesq.MODELO_PADRAO))))
        f4.addRow(_t("Modelo:"), self.modelo)
        self.buscas = QtWidgets.QSpinBox()
        self.buscas.setRange(3, 50)
        self.buscas.setValue(int(cfg.get("ia_buscas", 20)))
        self.buscas.setToolTip(ui_dica(_t("Máximo de buscas na web por pesquisa (cada busca custa US$ 0,01 na API, mais os tokens)")))
        f4.addRow(ui_rotulo(_t("Buscas:"), _t("Buscas por pesquisa (até):")), self.buscas)
        self.tmdb = QtWidgets.QLineEdit()
        self.tmdb.setEchoMode(QtWidgets.QLineEdit.Password)
        self.tmdb.setPlaceholderText((_t("guardada: ") + pesq.chave_mascarada(pesq.ler_segredo("tmdb")))
                                     if pesq.ler_segredo("tmdb") else _t("opcional"))
        f4.addRow("TMDB:", self.tmdb)
        self.status_chave = ui_curto(QtWidgets.QLabel(), _t("🔒 criptografada"),
                                     _t("As chaves ficam criptografadas pelo Windows no seu usuário (nunca no "
                                     "config.json). Deixe em branco para manter a atual.\n"
                                     "Chave da API: console.anthropic.com ▸ API Keys. TMDB: chave v3 ou token de leitura."))
        self.status_chave.setObjectName("sub")
        self.status_chave.setWordWrap(True)
        f4.addRow("", self.status_chave)
        lay_ia.addWidget(g4)
        lay_ia.addStretch(1)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.button(QtWidgets.QDialogButtonBox.Cancel).setText(_t("Cancelar"))
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        externo.addWidget(bb)

    def _caminho(self, valor, dica, pasta=False):
        w = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        e = QtWidgets.QLineEdit(valor)
        e.setPlaceholderText(dica)
        e.setToolTip(_t("Vazio = achar sozinho") if dica == _t("automático") else dica)
        b = QtWidgets.QPushButton("…")
        b.setMaximumWidth(36)

        def escolher():
            if pasta:
                r = QtWidgets.QFileDialog.getExistingDirectory(self, dica, e.text())
            else:
                r, _ = QtWidgets.QFileDialog.getOpenFileName(self, dica, e.text())
            if r:
                e.setText(os.path.normpath(r))
        b.clicked.connect(escolher)
        h.addWidget(e, 1)
        h.addWidget(b)
        return w, e

    def _ok(self):
        self.cfg.dados["pesos"] = {k: s.value() for k, s in self.pesos.items()}
        self.cfg.dados["momentos"] = self.mom.value()
        self.cfg.dados["altura_max"] = self.alt.currentData()
        self.cfg.dados["ffmpeg"] = self.ffmpeg[1].text().strip()
        self.cfg.dados["ffprobe"] = self.ffprobe[1].text().strip()
        self.cfg.dados["pasta_saida"] = self.saida[1].text().strip()
        self.cfg.dados["eternaldub"] = self.dub[1].text().strip()
        self.cfg.dados["ia_modelo"] = self.modelo.currentData()
        self.cfg.dados["ia_buscas"] = self.buscas.value()
        self.cfg.dados["ia_motor"] = self.motor.currentData()
        i = self.modelo_local.currentIndex()
        txt = self.modelo_local.currentText().strip()
        self.cfg.dados["ia_modelo_local"] = (self.modelo_local.itemData(i) if i >= 0 and
                                             txt == self.modelo_local.itemText(i) else txt.split(" ")[0]) \
            or ia_local.MODELO_PADRAO
        self.cfg.dados["ollama_url"] = self.ollama_url.text().strip()
        self.cfg.dados["ia_contexto"] = self.contexto.currentData()
        if self.chave.text().strip():
            pesq.gravar_chave(self.chave.text().strip())
        if self.tmdb.text().strip():
            pesq.gravar_segredo("tmdb", self.tmdb.text().strip())
        self.cfg.salvar()
        self.accept()

    def _testar_chave(self):
        chave = self.chave.text().strip() or pesq.ler_chave()
        if not chave:
            ui_curto(self.status_chave, _t("⚠ Sem chave"), _t("Cole a chave primeiro."))
            return
        QtWidgets.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ok, txt = pesq.testar_chave(chave)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.status_chave.setText(("✓ " if ok else "✗ ") + txt)


class NavegadorComImagens(QtWidgets.QTextBrowser):
    """QTextBrowser que mostra os recortes das capturas (eq://recorte/N) sem gravar arquivo."""

    def __init__(self, pai=None):
        super().__init__(pai)
        self.imagens = {}

    def loadResource(self, tipo, url):
        if url.scheme() == "eq" and url.toString() in self.imagens:
            return self.imagens[url.toString()]
        return super().loadResource(tipo, url)


class TabelaCapturas(QtWidgets.QTableWidget):
    """Capturas (screenshots) e a edicao de cada uma. Aceita arrastar arquivos e pastas."""
    mudou = QtCore.Signal()

    def __init__(self, pai=None):
        super().__init__(0, 2, pai)
        self.setHorizontalHeaderLabels([_t("Captura"), _t("Edição")])
        self.horizontalHeader().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(26)
        self.setAcceptDrops(True)
        self.setDragDropMode(QtWidgets.QAbstractItemView.DropOnly)
        self.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.itemChanged.connect(lambda *_: self.mudou.emit())

    def adicionar(self, caminhos):
        existentes = {self.item(r, 0).data(Qt.UserRole) for r in range(self.rowCount())}
        arquivos = []
        for c in caminhos:
            if os.path.isdir(c):
                for raiz, _, nomes in os.walk(c):
                    arquivos += [os.path.join(raiz, n) for n in sorted(nomes)
                                 if n.lower().endswith(capt.EXTENSOES)]
            elif c.lower().endswith(capt.EXTENSOES):
                arquivos.append(c)
        self.blockSignals(True)
        for a in arquivos:
            a = os.path.normpath(a)
            if a in existentes:
                continue
            r = self.rowCount()
            self.insertRow(r)
            it = QtWidgets.QTableWidgetItem(os.path.basename(a))
            it.setData(Qt.UserRole, a)
            it.setToolTip(a)
            it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            self.setItem(r, 0, it)
            self.setItem(r, 1, QtWidgets.QTableWidgetItem(capt.edicao_pelo_nome(a)))
        self.blockSignals(False)
        self.mudou.emit()

    def remover_selecionadas(self):
        for r in sorted({i.row() for i in self.selectedIndexes()}, reverse=True):
            self.removeRow(r)
        self.mudou.emit()

    def capturas(self):
        out = []
        for r in range(self.rowCount()):
            ed = (self.item(r, 1).text() if self.item(r, 1) else "").strip() or "?"
            out.append(capt.Captura(self.item(r, 0).data(Qt.UserRole), ed))
        return out

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dragMoveEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        self.adicionar([u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()])
        ev.acceptProposedAction()


class DialogoIALocal(QtWidgets.QDialog):
    """Preparar a IA local: conferir o Ollama e baixar o modelo (pelo proprio Ollama), com progresso."""

    def __init__(self, cfg, pai=None):
        super().__init__(pai)
        self.cfg = cfg
        self.tarefa = None
        self.setWindowTitle(_t("IA local"))
        self.resize(620, 360)
        lay = QtWidgets.QVBoxLayout(self)
        intro = ui_curto(
            QtWidgets.QLabel(), _t("ⓘ grátis · 2 a 6 min"),
            _t("A IA local roda no seu computador, de graça e sem conta, pelo <b>Ollama</b>. Sem placa de vídeo ela usa "
            "o processador: o modelo recomendado é o <b>Qwen3-VL 4B</b> (3,3 GB; lê texto e imagem). Uma avaliação "
            "costuma levar de 2 a 6 minutos."))
        intro.setWordWrap(True)
        lay.addWidget(intro)
        g1 = QtWidgets.QGroupBox("1. Ollama")
        f1 = QtWidgets.QHBoxLayout(g1)
        self.st_ollama = QtWidgets.QLabel("…")
        self.st_ollama.setWordWrap(True)
        f1.addWidget(self.st_ollama, 1)
        b_site = ui_curto(QtWidgets.QPushButton(""), _t("Baixar Ollama"), _t("Abrir ollama.com/download"))
        b_site.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl("https://ollama.com/download")))
        f1.addWidget(b_site)
        b_de_novo = ui_curto(QtWidgets.QPushButton(""), _t("Verificar"), _t("Verificar de novo"))
        b_de_novo.clicked.connect(self.verificar)
        f1.addWidget(b_de_novo)
        lay.addWidget(g1)
        g2 = QtWidgets.QGroupBox(_t("2. Modelo"))
        f2 = QtWidgets.QGridLayout(g2)
        self.modelo = QtWidgets.QComboBox()
        for mid, rot in ia_local.MODELOS:
            ui_opcao(self.modelo, " · ".join(rot.split(" · ")[:2]), mid, rot)
        i = self.modelo.findData(cfg.get("ia_modelo_local", ia_local.MODELO_PADRAO))
        self.modelo.setCurrentIndex(max(0, i))
        self.modelo.currentIndexChanged.connect(self.verificar)
        f2.addWidget(self.modelo, 0, 0)
        self.bt_baixar = ui_curto(QtWidgets.QPushButton(""), _t("Baixar"), _t("Baixar o modelo"))
        self.bt_baixar.setObjectName("principal")
        self.bt_baixar.clicked.connect(self.baixar)
        f2.addWidget(self.bt_baixar, 0, 1)
        self.st_modelo = QtWidgets.QLabel("")
        self.st_modelo.setWordWrap(True)
        f2.addWidget(self.st_modelo, 1, 0, 1, 2)
        self.barra = QtWidgets.QProgressBar()
        self.barra.setVisible(False)
        f2.addWidget(self.barra, 2, 0, 1, 2)
        lay.addWidget(g2)
        lay.addStretch(1)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Close)
        bb.button(QtWidgets.QDialogButtonBox.Close).setText(_t("Fechar"))
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.estado = {}
        self.verificar()

    def url(self):
        return self.cfg.get("ollama_url", "") or ia_local.OLLAMA_URL

    def verificar(self):
        self.estado = ia_local.estado(self.url())
        if self.estado["ok"]:
            ui_curto(self.st_ollama, "✓ Ollama %s" % (self.estado["versao"],), _t("✓ Ollama %s funcionando em %s") % (self.estado["versao"], self.url()))
        else:
            ui_curto(self.st_ollama, _t("✗ sem Ollama"),
                     self.estado["erro"] + _t(" Depois de instalar, clique em Verificar."))
        m = self.modelo.currentData()
        tem = self.estado["ok"] and ia_local.tem_modelo(self.estado["modelos"], m)
        ui_curto(self.st_modelo, _t("✓ baixado") if tem else (_t("não baixado") if self.estado["ok"] else "—"),
                 (_t("✓ %s já está no Ollama.") % m) if tem else
                 (_t("Ainda não baixado.") if self.estado["ok"] else _t("Instale o Ollama primeiro.")))
        self.bt_baixar.setEnabled(self.estado["ok"] and not tem and not self._ocupado())
        if tem:
            self.cfg.dados["ia_modelo_local"] = m
            self.cfg.salvar()

    def _ocupado(self):
        return self.tarefa is not None and self.tarefa.isRunning()

    def baixar(self):
        m = self.modelo.currentData()
        url = self.url()
        self.barra.setVisible(True)
        self.barra.setRange(0, 0)
        self.bt_baixar.setEnabled(False)

        def tarefa(emitir, parar):
            return ia_local.baixar_modelo(m, url, lambda f, t: emitir("progresso", (f, t)), parar)
        self.tarefa = Tarefa(tarefa, self)
        self.tarefa.evento.connect(self._progresso)
        self.tarefa.pronto.connect(lambda _: (self.barra.setVisible(False), self.verificar()))
        self.tarefa.falhou.connect(self._falhou)
        self.tarefa.start()

    def _progresso(self, tipo, dado):
        f, t = dado
        if f is None:
            self.barra.setRange(0, 0)
        else:
            self.barra.setRange(0, 1000)
            self.barra.setValue(int(f * 1000))
        self.st_modelo.setText(_t("Baixando: %s") % t)

    def _falhou(self, msg, det):
        self.barra.setVisible(False)
        self.verificar()
        if msg != "cancelado":
            QtWidgets.QMessageBox.warning(self, NOME_APP, msg)

    def closeEvent(self, ev):
        if self._ocupado():
            self.tarefa.parar.set()
            self.tarefa.wait(3000)
        super().closeEvent(ev)

    def reject(self):
        if self._ocupado():
            self.tarefa.parar.set()
            self.tarefa.wait(3000)
        super().reject()


class JanelaPesquisa(QtWidgets.QDialog):
    """
    Avaliar edicoes (releases): qual edicao em midia fisica tem a melhor imagem.
      * IA local (gratis, Ollama): avalia o material dado - capturas (medidas pelo programa), links, texto colado;
      * Claude (pago): pesquisa sozinho na internet (e tambem le os links e as medidas).
    Nao precisa de arquivo; se houver fontes na lista principal, elas vao como "minhas copias".
    """

    def __init__(self, principal):
        super().__init__(principal)
        self.principal = principal
        self.cfg = principal.cfg
        self.tarefa = None
        self.res = None
        self.n_pedacos = 0
        self.setWindowTitle(_t("Avaliar edições"))
        self.setWindowFlag(Qt.WindowMinMaxButtonsHint, True)
        self.resize(1180, 900)
        lay = QtWidgets.QVBoxLayout(self)
        cab = ui_info(_t("Qual edição em mídia física (DVD, Blu-ray, UHD, LaserDisc…) tem a melhor imagem? Dê "
                               "capturas das edições, links de análises e fóruns ou texto colado: o EternalQuality mede "
                               "as capturas (DNR, cor, enquadramento) e a IA junta tudo num veredito, com as fontes."))
        form = QtWidgets.QGridLayout()
        self.titulo = QtWidgets.QLineEdit()
        self.titulo.setPlaceholderText(_t("título ou link do TMDB"))
        self.ano = QtWidgets.QLineEdit()
        self.ano.setPlaceholderText(_t("ano"))
        self.ano.setMaximumWidth(80)
        self.tipo = QtWidgets.QComboBox()
        for k, rot in pesq.TIPOS.items():
            self.tipo.addItem(rot, k)
        form.addWidget(cab, 0, 4)
        form.addWidget(QtWidgets.QLabel(_t("Obra:")), 0, 0)
        form.addWidget(self.titulo, 0, 1)
        form.addWidget(self.ano, 0, 2)
        form.addWidget(self.tipo, 0, 3)
        self.obs = QtWidgets.QLineEdit()
        self.obs.setPlaceholderText(_t("opcional"))
        self.obs.setToolTip(ui_dica(_t("O que você já ouviu falar — ex.: dizem que o Blu-ray tem DNR exagerado e o DVD "
                                    "italiano é melhor")))
        form.addWidget(QtWidgets.QLabel(_t("Nota:")), 1, 0)
        form.addWidget(self.obs, 1, 1, 1, 4)
        linha_ia = QtWidgets.QHBoxLayout()
        self.motor = QtWidgets.QComboBox()
        ui_opcao(self.motor, _t("IA local"), "local", _t("IA local (grátis, no seu PC)"))
        ui_opcao(self.motor, _t("Claude · pago"), "claude", _t("Claude (pesquisa sozinho na internet; pago)"))
        self.motor.setCurrentIndex(max(0, self.motor.findData(self.cfg.get("ia_motor", "local"))))
        self.motor.currentIndexChanged.connect(self._motor_mudou)
        linha_ia.addWidget(self.motor)
        self.st_ia = QtWidgets.QLabel("")
        self.st_ia.setObjectName("sub")
        linha_ia.addWidget(self.st_ia, 1)
        self.chk_imagens = ui_curto(QtWidgets.QCheckBox(""), _t("Capturas na IA"), _t("Mostrar as capturas para a IA também (lento sem placa de vídeo)"))
        self.chk_imagens.setChecked(bool(self.cfg.get("ia_imagens", False)))
        linha_ia.addWidget(self.chk_imagens)
        self.bt_preparar = ui_curto(QtWidgets.QPushButton(""), _t("Preparar…"), _t("Preparar a IA local…"))
        self.bt_preparar.clicked.connect(self._preparar)
        linha_ia.addWidget(self.bt_preparar)
        form.addWidget(QtWidgets.QLabel(_t("IA:")), 2, 0)
        form.addLayout(linha_ia, 2, 1, 1, 4)
        form.setColumnStretch(1, 1)
        lay.addLayout(form)
        # material
        self.material = QtWidgets.QTabWidget()
        self.material.setMaximumHeight(230)
        pag = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(pag)
        v.setContentsMargins(4, 4, 4, 4)
        self.tab_caps = TabelaCapturas()
        self.tab_caps.mudou.connect(self._contar)
        v.addWidget(self.tab_caps, 1)
        h = QtWidgets.QHBoxLayout()
        dica = ui_info(_t("Arraste capturas do MESMO quadro em cada edição (PNG de preferência) e escreva a "
                                "edição de cada uma. Ex.: as comparações do caps-a-holic ou DVDBeaver."))
        h.addWidget(dica, 1)
        for rot, fn in ((_t("+ Imagens…"), self._add_imagens), (_t("+ Pasta…"), self._add_pasta),
                        (_t("Remover"), self.tab_caps.remover_selecionadas)):
            b = QtWidgets.QPushButton(rot)
            b.clicked.connect(fn)
            h.addWidget(b)
        v.addLayout(h)
        self.material.addTab(pag, _t("Capturas"))
        self.links = QtWidgets.QPlainTextEdit()
        self.links.setPlaceholderText(_t("um link por linha"))
        self.links.setToolTip(ui_dica(_t("Um link por linha: análises (DVDBeaver, Blu-ray.com, caps-a-holic…), tópicos de "
                                      "fórum, blogs. O EternalQuality baixa o texto e a IA lê só o que fala de imagem.")))
        self.links.textChanged.connect(self._contar)
        self.material.addTab(self.links, "Links")
        self.colado = QtWidgets.QPlainTextEdit()
        self.colado.setPlaceholderText(_t("cole textos aqui"))
        self.colado.setToolTip(ui_dica(_t("Textos de páginas que não abrem direto (fórum com login, proteção contra "
                                       "robôs…), em qualquer língua.")))
        self.colado.textChanged.connect(self._contar)
        self.material.addTab(self.colado, _t("Texto"))
        pag2 = QtWidgets.QWidget()
        v2 = QtWidgets.QVBoxLayout(pag2)
        v2.setContentsMargins(4, 4, 4, 4)
        self.chk_copias = ui_curto(QtWidgets.QCheckBox(""), _t("Incluir minhas cópias"), _t("Incluir as cópias que tenho (fontes da lista principal) — a IA diz a "
                                              "qual edição cada uma corresponde"))
        self.chk_copias.setChecked(True)
        v2.addWidget(self.chk_copias)
        self.copias = QtWidgets.QPlainTextEdit()
        self.copias.setPlaceholderText(_t("suas cópias"))
        v2.addWidget(self.copias, 1)
        self.material.addTab(pag2, _t("Cópias"))
        lay.addWidget(self.material)
        bts = QtWidgets.QHBoxLayout()
        self.hist = QtWidgets.QComboBox()
        self.hist.setMinimumWidth(320)
        self.hist.activated.connect(self._abrir_hist)
        bts.addWidget(ui_curto(QtWidgets.QLabel(""), _t("Anteriores:"), _t("Avaliações anteriores:")))
        bts.addWidget(self.hist, 1)
        self.bt_rel = ui_curto(QtWidgets.QPushButton(""), _t("Relatório…"), _t("Salvar relatório…"))
        self.bt_rel.clicked.connect(self._salvar)
        self.bt_rel.setEnabled(False)
        bts.addWidget(self.bt_rel)
        self.bt_parar = QtWidgets.QPushButton(_t("Parar"))
        self.bt_parar.setObjectName("parar")
        self.bt_parar.setVisible(False)
        self.bt_parar.clicked.connect(self._parar)
        bts.addWidget(self.bt_parar)
        self.bt_ir = QtWidgets.QPushButton(_t("Avaliar"))
        self.bt_ir.setObjectName("principal")
        self.bt_ir.clicked.connect(self._pesquisar)
        bts.addWidget(self.bt_ir)
        lay.addLayout(bts)
        div = QtWidgets.QSplitter(Qt.Horizontal)
        self.rastro = QtWidgets.QPlainTextEdit()
        self.rastro.setReadOnly(True)
        self.rastro.setPlaceholderText(_t("registro"))
        self.resultado = NavegadorComImagens()
        self.resultado.setOpenExternalLinks(True)
        self.resultado.setHtml('<p style="color:#8a8f98">—</p>')
        div.addWidget(self.rastro)
        div.addWidget(self.resultado)
        div.setSizes([340, 840])
        lay.addWidget(div, 1)
        self.status = QtWidgets.QLabel("")
        self.status.setObjectName("sub")
        lay.addWidget(self.status)
        self._carregar_hist()
        self.texto_vivo = ""
        self.estado_local = {}
        self._motor_mudou()
        self._contar()

    # ---------------------------------------------------------------
    def _motor_mudou(self, *_):
        local = self.motor.currentData() == "local"
        self.chk_imagens.setVisible(local)
        self.bt_preparar.setVisible(local)
        self.bt_ir.setText(_t("Avaliar") if local else _t("Pesquisar"))
        if local:
            self.estado_local = ia_local.estado(self.cfg.get("ollama_url", "") or ia_local.OLLAMA_URL)
            m = self.cfg.get("ia_modelo_local", ia_local.MODELO_PADRAO)
            if not self.estado_local["ok"]:
                ui_curto(self.st_ia, _t("✗ sem Ollama"),
                         _t("Ollama não encontrado — só as capturas serão medidas. Use “Preparar…”."))
            elif not ia_local.tem_modelo(self.estado_local["modelos"], m):
                ui_curto(self.st_ia, _t("⚠ falta %s") % m, _t("Ollama ✓ · falta baixar o modelo %s (“Preparar…”)") % m)
            else:
                ui_curto(self.st_ia, "✓ %s" % m, "Ollama %s ✓ · %s" % (self.estado_local["versao"], m))
        else:
            ui_curto(self.st_ia, _t("✓ chave") if pesq.ler_chave() else _t("✗ sem chave"),
                     _t("Chave da API %s") % ("✓" if pesq.ler_chave() else _t("— falta (Opções ▸ Edições)")))

    def _contar(self):
        n = self.tab_caps.rowCount()
        eds = {c.edicao for c in self.tab_caps.capturas()}
        self.material.setTabText(0, _t("Capturas · %d") % n if n else _t("Capturas"))
        self.material.setTabToolTip(0, _t("%d, de %d %s") % (n, len(eds), _t("edição") if len(eds) == 1 else _t("edições"))
                                    if n else "")
        nl = len([x for x in self.links.toPlainText().splitlines() if x.strip()])
        self.material.setTabText(1, "Links · %d" % nl if nl else "Links")
        self.material.setTabText(2, _t("Texto ✓") if self.colado.toPlainText().strip() else _t("Texto"))

    def _add_imagens(self):
        arqs, _ = QtWidgets.QFileDialog.getOpenFileNames(self, _t("Capturas"), "", _t("Imagens (%s)") % " ".join(
            "*" + x for x in capt.EXTENSOES))
        if arqs:
            self.tab_caps.adicionar(arqs)

    def _add_pasta(self):
        p = QtWidgets.QFileDialog.getExistingDirectory(self, _t("Pasta com capturas (uma subpasta por edição, de "
                                                             "preferência)"))
        if p:
            self.tab_caps.adicionar([p])

    def _preparar(self):
        d = DialogoIALocal(self.cfg, self)
        d.exec()
        self._motor_mudou()

    def preencher_da_janela(self):
        p = self.principal
        fontes = [e.fonte for e in p.entradas]
        if fontes:
            self.copias.setPlainText(pesq.descrever_fontes(fontes, p.res))
        if not self.titulo.text().strip() and p.clipe.text().strip():
            nome = p.clipe.text().strip()
            m = re.search(r"\((\d{4})\)\s*$", nome)
            if m:
                self.ano.setText(m.group(1))
                nome = nome[:m.start()].strip()
            self.titulo.setText(nome)

    def _carregar_hist(self):
        self.hist.clear()
        self.hist.addItem("—", None)
        for cam, titulo, quando in pesq.historico():
            self.hist.addItem("%s · %s" % (quando[:16], titulo), cam)

    def _abrir_hist(self, i):
        cam = self.hist.itemData(i)
        if not cam:
            return
        try:
            self.rastro.clear()
            self._mostrar(pesq.abrir_resultado(cam))
        except (OSError, ValueError) as e:
            QtWidgets.QMessageBox.warning(self, NOME_APP, _t("Não consegui abrir: %s") % e)

    def _ocupado(self):
        return self.tarefa is not None and self.tarefa.isRunning()

    def _pesquisar(self):
        if self._ocupado():
            return
        titulo = self.titulo.text().strip()
        capturas = self.tab_caps.capturas()
        edicoes = {c.edicao for c in capturas}
        if capturas and len(edicoes) < 2:
            QtWidgets.QMessageBox.information(self, NOME_APP, _t("As capturas precisam ser de pelo menos duas edições: "
                                                              "escreva a edição de cada uma na coluna Edição."))
            return
        links = [x.strip() for x in self.links.toPlainText().splitlines() if x.strip()]
        ruins = [x for x in links if not re.match(r"https?://", x, re.I)]
        if ruins:
            QtWidgets.QMessageBox.information(self, NOME_APP, _t("Estes links não começam com http:// ou https://:\n") +
                                              "\n".join(ruins[:5]))
            return
        colado = self.colado.toPlainText()
        motor = self.motor.currentData()
        if not titulo and not capturas:
            QtWidgets.QMessageBox.information(self, NOME_APP, _t("Escreva o título da obra (ou cole o link do TMDB)."))
            return
        usar_ia = True
        modelo_local = self.cfg.get("ia_modelo_local", ia_local.MODELO_PADRAO)
        url_local = self.cfg.get("ollama_url", "") or ia_local.OLLAMA_URL
        chave = ""
        if motor == "local":
            self.estado_local = ia_local.estado(url_local)
            pronto = self.estado_local["ok"] and ia_local.tem_modelo(self.estado_local["modelos"], modelo_local)
            if not pronto:
                if not capturas:
                    r = QtWidgets.QMessageBox.question(
                        self, NOME_APP, _t("A IA local ainda não está pronta (%s).\n\nAbrir “Preparar a IA local…”?") % (
                            _t("falta o Ollama") if not self.estado_local["ok"] else _t("falta baixar %s") % modelo_local))
                    if r == QtWidgets.QMessageBox.Yes:
                        self._preparar()
                    return
                r = QtWidgets.QMessageBox.question(
                    self, NOME_APP, _t("A IA local ainda não está pronta. Medir só as capturas agora (sem o veredito da "
                    "IA)?"))
                if r != QtWidgets.QMessageBox.Yes:
                    return
                usar_ia = False
            if usar_ia and not (links or colado.strip() or capturas):
                r = QtWidgets.QMessageBox.question(
                    self, NOME_APP, _t("A IA local não pesquisa sozinha: sem capturas, links ou texto ela não tem o que "
                    "avaliar. Continuar mesmo assim?"))
                if r != QtWidgets.QMessageBox.Yes:
                    return
        else:
            chave = pesq.ler_chave()
            if not chave:
                r = QtWidgets.QMessageBox.question(
                    self, NOME_APP, _t("A pesquisa com o Claude usa a API da Anthropic e precisa de uma chave de API "
                    "(console.anthropic.com ▸ API Keys; a cobrança é por uso, separada da assinatura do claude.ai).\n\n"
                    "Abrir as Opções para colar a chave?"))
                if r == QtWidgets.QMessageBox.Yes:
                    self.principal._opcoes()
                chave = pesq.ler_chave()
                if not chave:
                    return
        self.cfg.dados["ia_imagens"] = self.chk_imagens.isChecked()
        self.cfg.dados["ia_motor"] = motor
        self.cfg.salvar()
        pedido = pesq.Pedido(titulo=titulo or _t("Capturas"), tipo=self.tipo.currentData(), ano=self.ano.text().strip(),
                             observacoes=self.obs.text().strip(),
                             minhas_copias=self.copias.toPlainText() if self.chk_copias.isChecked() else "",
                             links=links)
        imagens = self.chk_imagens.isChecked()
        modelo = self.cfg.get("ia_modelo", pesq.MODELO_PADRAO)
        buscas = int(self.cfg.get("ia_buscas", 20))
        contexto = int(self.cfg.get("ia_contexto", ia_local.CONTEXTO_PADRAO))
        tmdb_chave = pesq.ler_segredo("tmdb")
        self.rastro.clear()
        self.texto_vivo = ""
        self.n_pedacos = 0
        self.resultado.imagens = {}
        self.resultado.setHtml('<p style="color:#8a8f98">⟳</p>')

        def tarefa(emitir, parar):
            t0 = time.monotonic()
            rc = None
            if capturas:
                emitir("aviso", _t("medindo %d captura(s) de %d edições…") % (len(capturas), len(edicoes)))
                rc = capt.comparar_capturas(capturas, msg=lambda t: emitir("info", t), cancelar=parar)
                pedido.medidas = capt.resumo_texto(rc)
            t = pesq.id_tmdb(pedido.titulo)
            if t and tmdb_chave:
                try:
                    pedido.tmdb = pesq.dados_tmdb(t[0], t[1], tmdb_chave)
                    emitir("aviso", "TMDB: %s (%s), %s" % (pedido.tmdb.get("titulo_original") or
                                                           pedido.tmdb.get("titulo"), pedido.tmdb.get("ano"),
                                                           pedido.tmdb.get("diretor")))
                except Exception as e:      # o TMDB e so ajuda
                    emitir("aviso", _t("TMDB não respondeu (%s)") % e)
            if motor == "claude":
                res = pesq.pesquisar(pedido, chave, modelo, parar, emitir, max_buscas=buscas)
            elif usar_ia:
                pl = ia_local.PedidoLocal(pedido, links, colado, rc, imagens)
                res = ia_local.avaliar(pl, modelo_local, url_local, parar, emitir, contexto)
            else:
                res = pesq.Resultado(pedido={"titulo": pedido.titulo, "ano": pedido.ano, "tipo": pedido.tipo},
                                     modelo="medida", quando=time.strftime("%Y-%m-%d %H:%M:%S"))
            if rc is not None:
                res.capturas = rc.para_dict()
                res.recortes = list(rc.recortes)
            res.segundos = time.monotonic() - t0
            pesq.gravar_resultado(res)
            return res
        self.tarefa = Tarefa(tarefa, self)
        self.tarefa.evento.connect(self._evento)
        self.tarefa.pronto.connect(self._pronto)
        self.tarefa.falhou.connect(self._falhou)
        self.tarefa.start()
        self.t0 = time.monotonic()
        self._estado()

    def _estado(self):
        oc = self._ocupado()
        self.bt_ir.setVisible(not oc)
        self.bt_parar.setVisible(oc)
        self.bt_rel.setEnabled(self.res is not None and not oc)
        if oc:
            extra = (_t(" · a IA escreveu %d pedaços") % self.n_pedacos) if self.n_pedacos else ""
            ui_curto(self.status, "⟳ %s" % core.fmt_duracao(time.monotonic() - self.t0), _t("Trabalhando…%s") % extra)
            QtCore.QTimer.singleShot(1000, self._estado)

    def _evento(self, tipo, dado):
        if tipo == "busca":
            self.rastro.appendPlainText("🔎 " + str(dado))
        elif tipo == "abrindo":
            self.rastro.appendPlainText(_t("📄 abrindo ") + str(dado))
        elif tipo == "lido":
            self.rastro.appendPlainText("   ✓ " + str((dado or ("", ""))[0] or (dado or ("", ""))[1])[:100])
        elif tipo == "resultados":
            for t, u in (dado or [])[:4]:
                self.rastro.appendPlainText("     · " + (t or u)[:90])
        elif tipo == "aviso":
            self.rastro.appendPlainText("⚠ " + str(dado) if not str(dado).startswith((_t("medindo"), _t("a IA local"), "TMDB")) else "• " + str(dado))
        elif tipo == "info":
            self.rastro.appendPlainText("   " + str(dado))
        elif tipo == "rodada" and int(dado) > 1:
            self.rastro.appendPlainText(_t("… continuando (parte %s)") % dado)
        elif tipo == "tokens":
            self.n_pedacos = int(dado)
        elif tipo == "texto":
            self.texto_vivo += str(dado)
            vis = pesq.texto_sem_json(self.texto_vivo.split("```")[0])
            self.resultado.setHtml('<div style="white-space:pre-wrap">%s</div>' % _esc(vis[-6000:]))
            self.resultado.verticalScrollBar().setValue(self.resultado.verticalScrollBar().maximum())

    def _pronto(self, res):
        self._mostrar(res)
        self._carregar_hist()
        self._estado()
        ui_curto(self.status, "✓ %s" % core.fmt_duracao(res.segundos), _t("Gravado em %s") % res.arquivo)

    def _falhou(self, msg, det):
        self._estado()
        if msg == "cancelado":
            self.status.setText(_t("Parado."))
            return
        self.status.setText(_t("Erro."))
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Warning, NOME_APP, msg, parent=self)
        if det:
            box.setDetailedText(det)
        box.exec()

    def _parar(self):
        if self._ocupado():
            self.tarefa.parar.set()
            self.status.setText(_t("Parando…"))

    def _mostrar(self, res):
        self.res = res
        css = ("<style>a{color:#4aa3ff} .sub{color:#8a8f98} .selo{background:#2c313b;padding:1px 6px}"
               " .bom{background:#1f6f45} .medio{background:#6b5a12} .ruim{background:#6b2323}"
               " .aviso{background:#2a2614;padding:6px} td{padding:2px 10px 2px 0} th{text-align:left;"
               "padding:2px 10px 2px 0;color:#8a8f98} h2{color:#4dd0e1} .rec{background:#16261d}</style>")
        d = res.dados or {}
        topo = "<h2>%s%s</h2>" % (_esc(d.get("titulo") or res.pedido.get("titulo", "")),
                                  (" (%s)" % _esc(d.get("ano"))) if d.get("ano") else "")
        self.resultado.imagens = {}
        for i, png in enumerate(res.recortes or []):
            self.resultado.imagens["eq://recorte/%d" % i] = QtGui.QImage.fromData(png)

        def imagem(i, png):
            return "eq://recorte/%d" % i
        self.resultado.setHtml(css + topo + pesq.conteudo_html(res, imagem=imagem))
        if not self.rastro.toPlainText().strip():
            for k, t, u in res.rastro:
                self.rastro.appendPlainText(("🔎 " + t) if k == "busca" else ("📄 " + (t or u)) if k == "lido" else
                                            ("⚠ " + t) if k == "aviso" else ("   " + u))
        self.bt_rel.setEnabled(True)

    def _salvar(self):
        if not self.res:
            return
        nome = core.nome_de_arquivo_seguro((self.res.dados or {}).get("titulo") or self.res.pedido.get("titulo", ""))
        pasta = self.cfg.get("pasta_saida", "") or os.path.expanduser("~")
        cam, _ = QtWidgets.QFileDialog.getSaveFileName(self, _t("Salvar relatório"),
                                                       os.path.join(pasta, nome + _t(" - edições.html")),
                                                       _t("Página HTML (*.html)"))
        if cam:
            pesq.gravar_relatorio(self.res, cam)
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(cam))

    def closeEvent(self, ev):
        if self._ocupado():
            r = QtWidgets.QMessageBox.question(self, NOME_APP, _t("A avaliação ainda está rodando. Parar e fechar?"))
            if r != QtWidgets.QMessageBox.Yes:
                ev.ignore()
                return
            self.tarefa.parar.set()
            self.tarefa.wait(5000)
        super().closeEvent(ev)


# ----------------------------------------------------------------- bordas do clipe (1.3)
CONF_TEXTO = {"alta": ("✓", "#3ddc84"), "media": (_t("⚠ confira"), "#e5c07b"),
              "baixa": (_t("? incerto"), "#ff8a65")}


def _pixmap_rgb(dados, w, h, marca=None, nivel=None):
    """QPixmap de um quadro RGB; `marca` = cor da moldura; `nivel` = fracao com som (faixa embaixo)."""
    img = QtGui.QImage(dados, w, h, 3 * w, QtGui.QImage.Format_RGB888).copy()
    pm = QtGui.QPixmap.fromImage(img)
    if marca or nivel is not None:
        p = QtGui.QPainter(pm)
        if nivel is not None:
            p.fillRect(0, h - 5, w, 5, QtGui.QColor("#2a2e36"))
            p.fillRect(0, h - 5, int(w * max(0.0, min(1.0, nivel))), 5, QtGui.QColor("#3ddc84"))
        if marca:
            pen = QtGui.QPen(QtGui.QColor(marca))
            pen.setWidth(4)
            p.setPen(pen)
            p.drawRect(2, 2, w - 4, h - 4)
        p.end()
    return pm


def _ler_quadros(ferr, rec, i0, i1, largura):
    QtWidgets.QApplication.setOverrideCursor(Qt.WaitCursor)
    try:
        return bordas.miniaturas(ferr, rec.peca, i0, i1, largura)
    finally:
        QtWidgets.QApplication.restoreOverrideCursor()


class DialogoQuadros(QtWidgets.QDialog):
    """Escolher, vendo os quadros, o PRIMEIRO (ou o ULTIMO) quadro do clipe. Mostra 24 quadros seguidos."""
    COLS, LINHAS = 8, 3

    def __init__(self, ferr, rec, lado, pergunta=False, pai=None):
        super().__init__(pai)
        self.ferr, self.rec, self.lado = ferr, rec, lado
        self.borda = rec.inicio if lado == "inicio" else rec.fim
        self.escolhido = rec.indice(self.borda.t)
        self.centro = self.escolhido
        self.setWindowTitle("%s — %s" % (_t("Começo") if lado == "inicio" else _t("Fim"), rec.fonte.nome))
        lay = QtWidgets.QVBoxLayout(self)
        if pergunta:
            q = ui_curto(QtWidgets.QLabel(), _t("<b>? Onde %s</b>") % (_t("começa") if lado == "inicio" else _t("termina")),
                         _t("<b>Não tenho certeza de onde o clipe %s.</b> %s") % (
                             _t("começa") if lado == "inicio" else _t("termina"), _esc(self.borda.motivo)))
            q.setWordWrap(True)
            q.setStyleSheet("color:#ff8a65")
            lay.addWidget(q)
        inst = ui_curto(QtWidgets.QLabel(), _t("Escolha o <b>%s</b> quadro") % ("1º" if lado == "inicio" else _t("último")),
                        _t("Clique no <b>%s</b> quadro do clipe (a faixa verde embaixo de cada quadro é o som). "
                        "A moldura verde é a escolha atual.") % (_t("PRIMEIRO") if lado == "inicio" else _t("ÚLTIMO")))
        inst.setWordWrap(True)
        lay.addWidget(inst)
        sug = QtWidgets.QHBoxLayout()
        sug.addWidget(QtWidgets.QLabel(_t("Sugestões:")))
        for c in self.borda.candidatos[:4]:
            b = QtWidgets.QPushButton(core.fmt_quadro(rec.peca.na_fonte(c.t)))
            b.setToolTip(c.motivo)
            b.clicked.connect(lambda _=False, t=c.t: self._ir(rec.indice(t), escolher=True))
            sug.addWidget(b)
        sug.addStretch(1)
        lay.addLayout(sug)
        self.grade = QtWidgets.QGridLayout()
        self.botoes = []
        for k in range(self.COLS * self.LINHAS):
            b = QtWidgets.QToolButton()
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setAutoRaise(True)
            b.clicked.connect(lambda _=False, k=k: self._clicou(k))
            self.grade.addWidget(b, k // self.COLS, k % self.COLS)
            self.botoes.append(b)
        lay.addLayout(self.grade)
        nav = QtWidgets.QHBoxLayout()
        for rot, d in (("◀◀ 5 s", -int(5 * rec.fps)), (_t("◀ 24 q"), -24), (_t("24 q ▶"), 24),
                       ("5 s ▶▶", int(5 * rec.fps))):
            b = QtWidgets.QPushButton(rot)
            b.clicked.connect(lambda _=False, d=d: self._ir(self.centro + d))
            nav.addWidget(b)
        nav.addStretch(1)
        self.info = QtWidgets.QLabel("")
        self.info.setObjectName("sub")
        nav.addWidget(self.info)
        lay.addLayout(nav)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.button(QtWidgets.QDialogButtonBox.Ok).setText(_t("Usar"))
        bb.button(QtWidgets.QDialogButtonBox.Cancel).setText(_t("Cancelar"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.quadros = []
        self._ir(self.centro)

    def _ir(self, centro, escolher=False):
        n = len(self.rec.quadros_t)
        tot = self.COLS * self.LINHAS
        self.centro = max(tot // 2, min(n - 1 - tot // 2, centro))
        self.i0 = max(0, self.centro - tot // 2 + 1)
        if escolher:
            self.escolhido = max(0, min(n - 1, centro))
        fr, (w, h) = _ler_quadros(self.ferr, self.rec, self.i0, self.i0 + tot - 1, 150)
        self.quadros = fr
        self.wh = (w, h)
        self._pintar()

    def _pintar(self):
        w, h = self.wh
        q = self.rec.quadros_t
        fd = 1.0 / self.rec.fps
        lim = bordas._limiar_silencio(bordas.db_dos_quadros(self.rec.peca.an, np.array([t for t, _ in self.quadros]),
                                                            fd)) if self.quadros else -50
        for k, b in enumerate(self.botoes):
            if k < len(self.quadros):
                t, dados = self.quadros[k]
                idx = self.rec.indice(t)
                som = float(bordas.fracao_com_som(self.rec.peca.an, np.array([t]), fd, lim)[0])
                fora = (idx < self.escolhido) if self.lado == "inicio" else (idx > self.escolhido)
                pm = _pixmap_rgb(dados, w, h, "#3ddc84" if idx == self.escolhido else None, som)
                if fora:                                   # fora do clipe: mais apagado
                    p = QtGui.QPainter(pm)
                    p.fillRect(0, 0, w, h - 5, QtGui.QColor(0, 0, 0, 120))
                    p.end()
                b.setIcon(QtGui.QIcon(pm))
                b.setIconSize(QtCore.QSize(w, h))
                b.setText(core.fmt_quadro(self.rec.peca.na_fonte(t)) + (_t("  ◀ clipe") if idx == self.escolhido and
                                                                     self.lado == "fim" else
                                                                     (_t("  clipe ▶") if idx == self.escolhido else "")))
                b.setProperty("idx", idx)
                b.setEnabled(True)
            else:
                b.setIcon(QtGui.QIcon())
                b.setText("")
                b.setEnabled(False)
        ui_curto(self.info, "✓ %s" % (core.fmt_quadro(self.rec.peca.na_fonte(float(q[self.escolhido]))),), _t("Escolhido: %s (quadro %d da leitura)") % (
            core.fmt_quadro(self.rec.peca.na_fonte(float(q[self.escolhido]))), self.escolhido))

    def _clicou(self, k):
        if k < len(self.quadros):
            self.escolhido = self.botoes[k].property("idx")
            self._pintar()

    def tempo(self):
        return float(self.rec.quadros_t[self.escolhido])


class DialogoRecorte(QtWidgets.QDialog):
    """Antes de gravar: o começo e o fim achados, com os quadros; ajustar; o modo do corte."""

    def __init__(self, ferr, rec, pai=None):
        super().__init__(pai)
        self.ferr, self.rec = ferr, rec
        self.setWindowTitle(_t("Recorte — %s") % rec.fonte.nome)
        self.resize(900, 640)
        lay = QtWidgets.QVBoxLayout(self)
        self.titulo = QtWidgets.QLabel("")
        self.titulo.setObjectName("vencedor")
        lay.addWidget(self.titulo)
        self.grupos = {}
        for lado in ("inicio", "fim"):
            g = QtWidgets.QGroupBox(_t("Começo") if lado == "inicio" else _t("Fim"))
            gl = QtWidgets.QVBoxLayout(g)
            linha = QtWidgets.QHBoxLayout()
            imgs = []
            for _ in range(3):
                l = QtWidgets.QLabel()
                l.setMinimumSize(200, 150)
                l.setAlignment(Qt.AlignCenter)
                linha.addWidget(l)
                imgs.append(l)
            gl.addLayout(linha)
            txt = QtWidgets.QLabel("")
            txt.setWordWrap(True)
            gl.addWidget(txt)
            bt = QtWidgets.QPushButton(_t("Ajustar…"))
            bt.clicked.connect(lambda _=False, lado=lado: self._ajustar(lado))
            h = QtWidgets.QHBoxLayout()
            h.addStretch(1)
            h.addWidget(bt)
            gl.addLayout(h)
            lay.addWidget(g)
            self.grupos[lado] = (g, imgs, txt)
        gm = ui_curto(QtWidgets.QGroupBox(""), _t("Gravar"), _t("Como gravar"))
        ml = QtWidgets.QVBoxLayout(gm)
        self.modos = {}
        for k, rot in exp.MODOS_RECORTE.items():
            r = ui_curto(QtWidgets.QRadioButton(), {"exato": _t("Quadro exato"), "copia": _t("Só cópia")}.get(k, rot), rot)
            ml.addWidget(r)
            self.modos[k] = r
        self.modos["exato"].setChecked(True)
        for a in rec.avisos:
            x = ui_curto(QtWidgets.QLabel(), "⚠ " + (a if len(a) <= 60 else a[:57].rstrip() + "…"), a)
            x.setWordWrap(True)
            x.setStyleSheet("color:#e5c07b")
            ml.addWidget(x)
        lay.addWidget(gm)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.button(QtWidgets.QDialogButtonBox.Ok).setText(_t("Gravar"))
        bb.button(QtWidgets.QDialogButtonBox.Ok).setObjectName("principal")
        bb.button(QtWidgets.QDialogButtonBox.Cancel).setText(_t("Cancelar"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._atualizar()

    def modo(self):
        return next(k for k, r in self.modos.items() if r.isChecked())

    def _atualizar(self):
        rec = self.rec
        p = rec.peca
        ui_curto(self.titulo, "%s → %s · %s" % (
            core.fmt_quadro(p.na_fonte(rec.S())), core.fmt_quadro(p.na_fonte(rec.E())), core.fmt_duracao(rec.duracao())),
            _t("%d quadros. Confira o primeiro e o último quadro do clipe. Só o clipe vai para o arquivo novo: nada do "
            "clipe vizinho, e o começo e o fim da música não são cortados.") % rec.n_quadros())
        for lado, borda in (("inicio", rec.inicio), ("fim", rec.fim)):
            g, imgs, txt = self.grupos[lado]
            i = rec.indice(borda.t)
            fr, (w, h) = _ler_quadros(self.ferr, rec, i - 1, i + 1, 200)
            rot = (_t("último antes"), _t("1º DO CLIPE"), _t("2º do clipe")) if lado == "inicio" else \
                (_t("penúltimo do clipe"), _t("ÚLTIMO DO CLIPE"), _t("1º depois"))
            for k, l in enumerate(imgs):
                if k < len(fr):
                    t, dados = fr[k]
                    meio = rec.indice(t) == i
                    l.setPixmap(_pixmap_rgb(dados, w, h, "#3ddc84" if meio else None))
                    l.setToolTip("%s · %s" % (rot[k], core.fmt_quadro(p.na_fonte(t))))
                else:
                    l.clear()
            conf, cor = CONF_TEXTO.get(borda.confianca, ("", "#e8e8e8"))
            if borda.manual:
                conf, cor = "✓ manual", "#3ddc84"
            ui_curto(txt, '<b>%s</b> &nbsp; <span style="color:%s">%s</span>' % (
                core.fmt_quadro(p.na_fonte(borda.t)), cor, conf), borda.motivo)
            g.setStyleSheet("QGroupBox { border: 1px solid %s; }" % (
                "#ff8a65" if borda.perguntar() else "#2c313b"))

    def _ajustar(self, lado, pergunta=False):
        d = DialogoQuadros(self.ferr, self.rec, lado, pergunta, self)
        if d.exec() == QtWidgets.QDialog.Accepted:
            b = self.rec.inicio if lado == "inicio" else self.rec.fim
            t = d.tempo()
            if abs(t - b.t) > 1e-4 or pergunta:
                b.t = t
                b.manual = True
                b.motivo = _t("escolhido por você (quadro %s)") % core.fmt_quadro(self.rec.peca.na_fonte(t))
            self._atualizar()
            return True
        return False

    def perguntar_o_que_falta(self):
        """Abre a escolha de quadro para cada borda em que o programa não tem certeza."""
        for lado in ("inicio", "fim"):
            b = self.rec.inicio if lado == "inicio" else self.rec.fim
            if b.perguntar():
                self._ajustar(lado, pergunta=True)

    def accept(self):
        if self.rec.E() <= self.rec.S():
            QtWidgets.QMessageBox.warning(self, NOME_APP, _t("O fim ficou antes do começo: ajuste uma das bordas."))
            return
        super().accept()


# ----------------------------------------------------------------- janela
class Janela(QtWidgets.QMainWindow):
    COLS = ["", _t("Fonte"), _t("Vídeo"), _t("Duração"), _t("Trecho"), _t("Nota")]

    def __init__(self):
        super().__init__()
        self.cfg = core.Config()
        self.ferr = self.cfg.ferramentas()
        self.entradas = []
        self.res = None
        self.export = None
        self.tarefa = None
        self.setWindowTitle("%s %s" % (NOME_APP, core.VERSAO))
        self.setWindowIcon(arte.icone())
        self.resize(1320, 880)
        self.setAcceptDrops(True)
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        lay = QtWidgets.QVBoxLayout(central)
        lay.setContentsMargins(16, 12, 16, 10)
        # topo
        topo = QtWidgets.QHBoxLayout()
        topo.addWidget(Logo(48))
        col = QtWidgets.QVBoxLayout()
        t = QtWidgets.QLabel(NOME_APP)
        t.setObjectName("titulo")
        t.setToolTip(ui_dica(_t("Compara as cópias do mesmo clipe e aponta a melhor IMAGEM (o som vem depois, no "
                             "EternalDub). Nada é recodificado.")))
        col.addWidget(t)
        topo.addLayout(col, 1)
        self.bt_pesquisa = ui_curto(QtWidgets.QPushButton(""), _t("🔎 Edições…"), _t("🔎 Avaliar edições (IA)…"))
        self.bt_pesquisa.setToolTip(ui_dica((_t("🔎 Avaliar edições (IA)…")) + "\n" + (_t("Qual edição em DVD/Blu-ray de um filme, show ou coletânea tem a melhor imagem: "
                                    "mede capturas e a IA (local e grátis, ou o Claude) avalia — não precisa de arquivo"))))
        self.bt_pesquisa.clicked.connect(self._pesquisa)
        topo.addWidget(self.bt_pesquisa)
        for rot, fn in ((_t("Opções"), self._opcoes), (_t("Sobre"), self._sobre)):
            b = QtWidgets.QPushButton(rot)
            b.clicked.connect(fn)
            topo.addWidget(b)
        self.janela_pesquisa = None
        lay.addLayout(topo)
        linha = QtWidgets.QFrame()
        linha.setFixedHeight(3)
        linha.setStyleSheet("background:#ff5c5c; border-radius:1px;")
        linha.setMaximumWidth(220)
        lay.addWidget(linha)
        # clipe
        fc = QtWidgets.QHBoxLayout()
        fc.addWidget(QtWidgets.QLabel(_t("Clipe:")))
        self.clipe = QtWidgets.QLineEdit()
        self.clipe.setPlaceholderText(_t("Artista - Música (ano)"))
        fc.addWidget(self.clipe, 1)
        lay.addLayout(fc)
        # fontes
        div = QtWidgets.QSplitter(Qt.Vertical)
        caixa_f = QtWidgets.QWidget()
        lf = QtWidgets.QVBoxLayout(caixa_f)
        lf.setContentsMargins(0, 0, 0, 0)
        self.tab = QtWidgets.QTableWidget(0, len(self.COLS))
        self.tab.setHorizontalHeaderLabels(self.COLS)
        self.tab.verticalHeader().setVisible(False)
        self.tab.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.tab.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.tab.horizontalHeader().setSectionResizeMode(1, QtWidgets.QHeaderView.Stretch)
        self.tab.setColumnWidth(0, 34)
        self.tab.setColumnWidth(2, 290)
        self.tab.setColumnWidth(3, 80)
        self.tab.setColumnWidth(4, 260)
        self.tab.setColumnWidth(5, 150)
        self.tab.setWordWrap(False)
        self.tab.setIconSize(QtCore.QSize(64, 36))
        self.tab.verticalHeader().setDefaultSectionSize(40)
        self.minis = {}                     # chave da fonte -> QIcon (um quadro do meio)
        self.leitor_minis = None
        self.tab.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tab.customContextMenuRequested.connect(self._menu_fontes)
        self.tab.doubleClicked.connect(lambda _: self._trecho())
        lf.addWidget(self.tab, 1)
        bts = QtWidgets.QHBoxLayout()
        self.bt_arq = QtWidgets.QPushButton(_t("+ Arquivos…"))
        self.bt_arq.clicked.connect(self._add_arquivos)
        self.bt_dvd = ui_curto(QtWidgets.QPushButton(""), "+ DVD…", _t("+ DVD (pasta VIDEO_TS)…"))
        self.bt_dvd.clicked.connect(self._add_dvd)
        self.bt_achar = ui_curto(QtWidgets.QPushButton(""), _t("Achar…"), _t("Achar pelo nome…"))
        self.bt_achar.clicked.connect(self._procurar)
        self.bt_trecho = ui_curto(QtWidgets.QPushButton(""), _t("Trecho…"), _t("Trecho do clipe…"))
        self.bt_trecho.clicked.connect(self._trecho)
        self.bt_tirar = QtWidgets.QPushButton(_t("Tirar"))
        self.bt_tirar.clicked.connect(self._tirar)
        for b in (self.bt_arq, self.bt_dvd, self.bt_achar, self.bt_trecho, self.bt_tirar):
            bts.addWidget(b)
        bts.addStretch(1)
        self.bt_comparar = QtWidgets.QPushButton(_t("Comparar"))
        self.bt_comparar.setObjectName("principal")
        self.bt_comparar.clicked.connect(self._comparar)
        self.bt_parar = QtWidgets.QPushButton(_t("Parar"))
        self.bt_parar.setObjectName("parar")
        self.bt_parar.clicked.connect(self._parar)
        self.bt_parar.setVisible(False)
        bts.addWidget(self.bt_parar)
        bts.addWidget(self.bt_comparar)
        lf.addLayout(bts)
        pr = QtWidgets.QHBoxLayout()
        self.barra = QtWidgets.QProgressBar()
        self.barra.setRange(0, 1000)
        self.barra.setValue(0)
        self.barra.setFormat("")
        self.status = ui_curto(QtWidgets.QLabel(""), _t("Arraste arquivos"), _t("Arraste arquivos ou pastas de DVD para cá, ou use os botões."))
        self.status.setObjectName("sub")
        pr.addWidget(self.status, 1)
        pr.addWidget(self.barra, 1)
        lf.addLayout(pr)
        div.addWidget(caixa_f)
        # resultados
        self.abas = QtWidgets.QTabWidget()
        self.aba_res = QtWidgets.QWidget()
        lr = QtWidgets.QVBoxLayout(self.aba_res)
        cabv = QtWidgets.QHBoxLayout()
        self.letra_v = QtWidgets.QLabel()
        self.venc = ui_curto(QtWidgets.QLabel(""), "—", _t("Compare para ver qual cópia tem a melhor imagem."))
        self.venc.setObjectName("vencedor")
        self.venc.setWordWrap(True)
        cabv.addWidget(self.letra_v)
        cabv.addWidget(self.venc, 1)
        lr.addLayout(cabv)
        self.porque = QtWidgets.QTextBrowser()
        self.porque.setOpenExternalLinks(True)
        self.porque.setMinimumHeight(120)
        lr.addWidget(self.porque, 2)
        self.ranking = QtWidgets.QTableWidget(0, 0)
        self.ranking.verticalHeader().setVisible(False)
        self.ranking.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        self.ranking.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.ranking.setContextMenuPolicy(Qt.CustomContextMenu)
        self.ranking.customContextMenuRequested.connect(self._menu_ranking)
        lr.addWidget(self.ranking, 3)
        acoes = QtWidgets.QHBoxLayout()
        self.bt_exportar = ui_curto(QtWidgets.QPushButton(""), _t("Exportar…"), _t("Exportar o vencedor (sem perda)…"))
        self.bt_exportar.setObjectName("principal")
        self.bt_exportar.clicked.connect(lambda: self._exportar(None))
        self.bt_dub = ui_curto(QtWidgets.QPushButton(""), "EternalDub", _t("Abrir no EternalDub"))
        self.bt_dub.clicked.connect(self._eternaldub)
        self.bt_rel = ui_curto(QtWidgets.QPushButton(""), _t("Relatório…"), _t("Salvar relatório…"))
        self.bt_rel.clicked.connect(self._salvar_relatorio)
        self.bt_pasta = ui_curto(QtWidgets.QPushButton(""), _t("Pasta"), _t("Mostrar na pasta"))
        self.bt_pasta.clicked.connect(self._mostrar_pasta)
        for b in (self.bt_exportar, self.bt_dub, self.bt_rel, self.bt_pasta):
            acoes.addWidget(b)
        acoes.addStretch(1)
        lr.addLayout(acoes)
        self.abas.addTab(self.aba_res, _t("Resultado"))
        self.lupa = PainelLupa()
        self.abas.addTab(self.lupa, _t("Lupa"))
        self.grafico = GraficoDetalhe()
        self.abas.addTab(self.grafico, _t("Detalhe"))
        self.fichas = QtWidgets.QTextBrowser()
        self.abas.addTab(self.fichas, _t("Fichas"))
        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.abas.addTab(self.log, _t("Registro"))
        aba_registro(self.abas, self.abas.indexOf(self.log), self.log)
        div.addWidget(self.abas)
        div.setStretchFactor(0, 2)
        div.setStretchFactor(1, 5)
        div.setSizes([260, 560])
        lay.addWidget(div, 1)
        # rodape
        self.rodape = QtWidgets.QLabel()
        self.rodape.setObjectName("sub")
        lay.addWidget(self.rodape)
        self._atualizar_rodape()
        self._botoes()

    # ------------------------------------------------------------- util
    def _log(self, txt):
        self.log.appendPlainText(time.strftime("%H:%M:%S ") + txt)

    def _atualizar_rodape(self):
        probs = core.problemas_ffmpeg(self.ferr)
        if probs:
            ui_curto(self.rodape, "⚠ FFmpeg", probs[0])
        else:
            corte, dub = exp.motor_eternalcut(), exp.achar_eternaldub(self.cfg.get("eternaldub", ""))
            ui_curto(self.rodape, _t("✓ FFmpeg · %s Corte · %s EternalDub") % ("✓" if corte else "✗", "✓" if dub else "✗"),
                     _t("FFmpeg: %s · %s\nMotor de corte: %s\nEternalDub: %s") % (
                         core.versao_ffmpeg(self.ferr), self.ferr.ffmpeg,
                         "EternalCut " + exp.versao_motor() if corte else _t("faltando"),
                         _t("achado") if dub else _t("não achado")))

    def _ocupado(self):
        return self.tarefa is not None and self.tarefa.isRunning()

    def _botoes(self):
        oc = self._ocupado()
        for b in (self.bt_arq, self.bt_dvd, self.bt_achar, self.bt_tirar, self.bt_trecho):
            b.setEnabled(not oc)
        self.bt_comparar.setEnabled(not oc and len(self.entradas) >= 1)
        self.bt_comparar.setVisible(not oc)
        self.bt_parar.setVisible(oc)
        tem = self.res is not None and not oc
        for b in (self.bt_exportar, self.bt_rel):
            b.setEnabled(tem)
        self.bt_dub.setEnabled(tem)
        self.bt_pasta.setEnabled(tem)
        if tem and self.res.ordem:
            plano = exp.como_exportar(self.res.participantes[self.res.ordem[0]])
            inteiro = plano["metodo"] == "inteiro"
            ui_curto(self.bt_exportar, _t("Usar…") if inteiro else _t("Exportar…"),
                     (_t("Usar o vencedor (já é só o clipe)") if inteiro else _t("Exportar o clipe do vencedor")) + "\n" +
                     plano["texto"])

    def _rodar(self, funcao, ao_pronto, titulo):
        self.tarefa = Tarefa(funcao, self)
        self.tarefa.evento.connect(self._evento)
        self.tarefa.pronto.connect(lambda r: (self._fim_tarefa(), ao_pronto(r)))
        self.tarefa.falhou.connect(self._falhou)
        self.barra.setValue(0)
        self.status.setText(titulo)
        self._log(titulo)
        self.tarefa.start()
        self._botoes()

    def _fim_tarefa(self):
        self.barra.setValue(1000)
        QtCore.QTimer.singleShot(0, self._botoes)

    def _evento(self, tipo, dado):
        if tipo == "msg":
            self.status.setText(str(dado))
            self._log(str(dado))
        elif tipo == "prog":
            self.barra.setValue(int(1000 * max(0.0, min(1.0, float(dado)))))

    def _falhou(self, msg, det):
        self._fim_tarefa()
        if msg == "cancelado":
            self.status.setText(_t("Parado."))
            self._log(_t("Parado."))
            return
        self.status.setText(_t("Erro."))
        self._log(msg + ("\n" + det if det else ""))
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Warning, NOME_APP, msg, parent=self)
        if det:
            box.setDetailedText(det)
        box.exec()

    def _parar(self):
        if self._ocupado():
            self.tarefa.parar.set()
            self.status.setText(_t("Parando…"))

    # ------------------------------------------------------------- fontes
    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        caminhos = [u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()]
        self.adicionar(caminhos)

    def _add_arquivos(self):
        filtro = _t("Vídeos (%s);;Todos os arquivos (*)") % " ".join("*" + e for e in core.EXT_VIDEO)
        arqs, _ = QtWidgets.QFileDialog.getOpenFileNames(self, _t("Fontes do clipe"), self.cfg.get("ultima_pasta", ""),
                                                         filtro)
        if arqs:
            self.cfg.set("ultima_pasta", os.path.dirname(arqs[0]))
            self.adicionar(arqs)

    def _add_dvd(self):
        p = QtWidgets.QFileDialog.getExistingDirectory(self, _t("Pasta do DVD (VIDEO_TS ou a pasta do disco)"),
                                                       self.cfg.get("ultima_pasta", ""))
        if p:
            self.cfg.set("ultima_pasta", p)
            self.adicionar([p])

    def _procurar(self):
        termo = self.clipe.text().strip()
        if not termo and self.entradas:
            termo = self.entradas[0].fonte.nome
        termo = re.sub(r"\.[A-Za-z0-9]{2,4}$", "", termo)
        termo = re.sub(r"^\d+\s*[-.]?\s*", "", termo)
        d = DialogoProcurar(self.cfg, termo, self)
        if d.exec() == QtWidgets.QDialog.Accepted:
            self.adicionar(d.escolhidos())

    def adicionar(self, caminhos):
        caminhos = [os.path.normpath(c) for c in caminhos if c]
        if not caminhos or self._ocupado():
            return
        # DVD com varios titulos: pergunta qual (padrao: o mais longo)
        pedidos = []
        for c in caminhos:
            if os.path.isdir(c) and not dvd.eh_dvd(c):
                # pasta comum: os videos de dentro (sem subpastas)
                for n in sorted(os.listdir(c)):
                    if n.lower().endswith(core.EXT_VIDEO):
                        pedidos.append((os.path.join(c, n), None))
                continue
            titulo = None
            if dvd.eh_dvd(c) and (os.path.isdir(c) or not c.lower().endswith(core.EXT_VIDEO) or
                                  re.match(r"^VTS_\d\d_[1-9]\.VOB$", os.path.basename(c), re.I)):
                try:
                    ts = dvd.ler_titulos(c)
                except dvd.ErroDVD as e:
                    QtWidgets.QMessageBox.warning(self, NOME_APP, str(e))
                    continue
                if len(ts) > 1:
                    princ = dvd.titulo_principal(ts)
                    nomes = [t.rotulo for t in ts]
                    esc, ok = QtWidgets.QInputDialog.getItem(
                        self, NOME_APP, _t("Este DVD tem %d títulos. Qual tem os clipes?\n%s") % (len(ts), c),
                        nomes, ts.index(princ), False)
                    if not ok:
                        continue
                    titulo = ts[nomes.index(esc)].numero
                else:
                    titulo = ts[0].numero
            pedidos.append((c, titulo))
        if not pedidos:
            return
        ferr = self.ferr

        def tarefa(emitir, parar):
            novas, erros = [], []
            for k, (c, titulo) in enumerate(pedidos):
                emitir("msg", _t("Abrindo %s…") % os.path.basename(c))
                emitir("prog", k / max(1, len(pedidos)))
                try:
                    novas.append(core.sondar(ferr, c, titulo, parar))
                except core.ErroQualidade as e:
                    erros.append(str(e))
            return novas, erros
        self._rodar(tarefa, self._adicionadas, _t("Abrindo %d fonte(s)…") % len(pedidos))

    def _adicionadas(self, r):
        novas, erros = r
        chaves = {e.fonte.chave for e in self.entradas}
        for f in novas:
            if f.chave in chaves:
                self._log(_t("Já estava na lista: %s") % f.nome)
                continue
            self.entradas.append(comp.Entrada(fonte=f))
            chaves.add(f.chave)
            self._log(_t("Fonte: %s — %s") % (f.nome, f.resumo()))
            if f.dvd_titulo is not None and (f.dvd_titulo.audios or f.dvd_titulo.legendas):
                self._log(_t("      áudios: %s%s") % (", ".join(f.dvd_titulo.audios) or "—",
                                                 (_t(" · legendas: ") + ", ".join(f.dvd_titulo.legendas))
                                                 if f.dvd_titulo.legendas else ""))
        if not self.clipe.text().strip() and self.entradas:
            self.clipe.setText(self._nome_clipe(self.entradas[0].fonte))
        self._tabela()
        self.status.setText(_t("%d fonte%s") % (len(self.entradas), "" if len(self.entradas) == 1 else "s"))
        if erros:
            QtWidgets.QMessageBox.warning(self, NOME_APP, "\n\n".join(erros))
        self.res = None
        self._botoes()

    @staticmethod
    def _nome_clipe(f):
        n = os.path.splitext(f.nome)[0] if f.tipo == "arquivo" else f.nome
        n = re.sub(r"\[[^\]]*\]|\((?:official|video|clip|hd|4k|dvd)[^)]*\)", "", n, flags=re.I)
        n = re.sub(r"^\s*\d+\s*[-.]?\s*", "", n)
        return re.sub(r"\s+", " ", n).strip(" -_.")

    def _tabela(self):
        self.tab.setRowCount(len(self.entradas))
        try:
            iref = comp.escolher_referencia(self.entradas)
        except core.ErroQualidade:
            iref = -1
        for i, e in enumerate(self.entradas):
            f = e.fonte
            letra = comp.LETRAS[i % 26]
            it = QtWidgets.QTableWidgetItem()
            it.setIcon(QtGui.QIcon(arte.letra_pixmap(letra, 22)))
            self.tab.setItem(i, 0, it)
            nome = QtWidgets.QTableWidgetItem(f.nome)
            nome.setToolTip(f.caminho)
            if f.chave in self.minis:
                nome.setIcon(self.minis[f.chave])
            self.tab.setItem(i, 1, nome)
            vid = QtWidgets.QTableWidgetItem(" · ".join(f.resumo().split(" · ")[:2]))
            vid.setToolTip(f.resumo())
            self.tab.setItem(i, 2, vid)
            self.tab.setItem(i, 3, QtWidgets.QTableWidgetItem(core.fmt_tempo(f.duracao, False)))
            if e.trecho:
                tx = "✎ %s → %s" % (core.fmt_tempo(e.trecho[0]), core.fmt_tempo(e.trecho[1]))
            elif self.res is not None and i < len(self.res.participantes) and self.res.participantes[i].mapa:
                tx = loc.resumo_mapa(self.res.participantes[i].mapa, f) if i != self.res.referencia else _t("referência")
            else:
                tx = _t("inteiro") if i == iref else _t("automático")
            if i == iref:
                tx = "★" if tx in (_t("inteiro"), _t("referência")) else "★ " + tx
            tr = QtWidgets.QTableWidgetItem(tx)
            tr.setToolTip((_t("★ Referência: o clipe é procurado nas outras a partir dela\n") if i == iref else "") + (
                _t("✎ Trecho marcado por você") if e.trecho else
                (_t("O arquivo inteiro") if i == iref else _t("O trecho do clipe é achado sozinho"))))
            self.tab.setItem(i, 4, tr)
            sit = ""
            if self.res is not None and self.res.ordem and i < len(self.res.notas):
                pos = self.res.ordem.index(i) + 1
                sit = "%dº · %s" % (pos, core.num(self.res.notas[i]["total"], 1))
            self.tab.setItem(i, 5, QtWidgets.QTableWidgetItem(sit))
            self.tab.setRowHeight(i, 40)
        self._pedir_minis()

    def _pedir_minis(self):
        """Um quadro do meio de cada fonte, em segundo plano, para a lista."""
        if self.leitor_minis is not None and self.leitor_minis.isRunning():
            return
        faltam = [e.fonte for e in self.entradas if e.fonte.chave not in self.minis]
        if faltam:
            self.leitor_minis = MiniaturasFontes(self.ferr, faltam, self)
            self.leitor_minis.chegou.connect(self._mini_chegou)
            self.leitor_minis.finished.connect(self._pedir_minis)
            self.leitor_minis.start()

    def _mini_chegou(self, chave, img):
        self.minis[chave] = QtGui.QIcon() if img is None else QtGui.QIcon(QtGui.QPixmap.fromImage(img))
        for i, e in enumerate(self.entradas):
            it = self.tab.item(i, 1)
            if e.fonte.chave == chave and it is not None:
                it.setIcon(self.minis[chave])

    def _sel(self):
        r = self.tab.currentRow()
        return r if 0 <= r < len(self.entradas) else None

    def _tirar(self):
        rows = sorted({i.row() for i in self.tab.selectedIndexes()}, reverse=True)
        for r in rows:
            del self.entradas[r]
        self.res = None
        self._tabela()
        self._botoes()

    def _trecho(self):
        i = self._sel()
        if i is None or self._ocupado():
            return
        e = self.entradas[i]
        d = DialogoTrecho(self.ferr, e, self)
        if d.exec() == QtWidgets.QDialog.Accepted and d.resultado:
            trecho, ref = d.resultado
            e.trecho = trecho
            if ref:
                for x in self.entradas:
                    x.referencia = False
            e.referencia = ref
            self._tabela()

    def _menu_fontes(self, pos):
        i = self._sel()
        if i is None:
            return
        m = QtWidgets.QMenu(self)
        m.addAction(_t("Trecho…"), self._trecho)
        a = m.addAction(_t("★ Referência"))
        a.triggered.connect(lambda: self._referencia(i))
        if self.entradas[i].trecho:
            m.addAction(_t("Esquecer trecho"), lambda: self._esquecer(i))
        m.addSeparator()
        m.addAction(_t("Mostrar na pasta"), lambda: self._explorer(self.entradas[i].fonte.caminho))
        m.addAction(_t("Tirar"), self._tirar)
        m.exec(self.tab.viewport().mapToGlobal(pos))

    def _referencia(self, i):
        for x in self.entradas:
            x.referencia = False
        self.entradas[i].referencia = True
        self._tabela()

    def _esquecer(self, i):
        self.entradas[i].trecho = None
        self._tabela()

    # ------------------------------------------------------------- comparar
    def _comparar(self):
        if self._ocupado() or not self.entradas:
            return
        try:
            comp.escolher_referencia(self.entradas)
        except core.ErroQualidade as e:
            QtWidgets.QMessageBox.information(self, NOME_APP, str(e))
            return
        probs = core.problemas_ffmpeg(self.ferr)
        if probs:
            QtWidgets.QMessageBox.warning(self, NOME_APP, probs[0])
            return
        self.res = None
        self.export = None
        ferr, entradas = self.ferr, list(self.entradas)
        opcoes = {"momentos": self.cfg.get("momentos", 16), "altura_max": self.cfg.get("altura_max", 1080),
                  "pesos": self.cfg.get("pesos") or {}}
        clipe = self.clipe.text().strip()

        def tarefa(emitir, parar):
            return comp.comparar(ferr, entradas, clipe, opcoes, parar, lambda m: emitir("msg", m),
                                 lambda x: emitir("prog", x))
        self._rodar(tarefa, self._comparado, _t("Comparando %d fonte(s)…") % len(entradas))

    def _comparado(self, res):
        self.res = res
        self._tabela()
        self._mostrar_resultado()
        self.abas.setCurrentWidget(self.aba_res)
        self._botoes()

    def _mostrar_resultado(self):
        res = self.res
        parts = res.participantes
        W = res.ordem[0]
        pW = parts[W]
        self.letra_v.setPixmap(arte.letra_pixmap(pW.letra, 40))
        ui_curto(self.venc, "★ %s · %s" % (pW.fonte.nome, core.num(res.notas[W]["total"], 1)),
                 _t("Melhor imagem: %s — %s  ·  nota %s") % (pW.letra, pW.fonte.nome, core.num(res.notas[W]["total"], 1)))
        h = []
        for a in res.avisos:
            h.append('<p style="color:#ffd43b">⚠ %s</p>' % _esc(a))
        self.letra_v.setToolTip(ui_dica("%s · %s Mb/s\n%s" % (pW.fonte.resumo(), core.num(pW.tec["bitrate"] / 1e6, 1),
                                                               pW.fonte.caminho)))
        if res.porque:
            h.append(_t("<b>✓ Contra %s</b><ul>%s</ul>") % (
                _esc(parts[res.ordem[1]].letra), "".join("<li>%s</li>" % _esc(x) for x in res.porque)))
        elif len(parts) == 1:
            h.append(_t("<p>1 fonte · veja Fichas</p>"))
        if res.contra:
            h.append(_t("<b>✗ Perde</b><ul>%s</ul>") % "".join("<li>%s</li>" % _esc(x) for x in res.contra))
        obs = pW.nat.get("observacoes") or []
        if obs:
            h.append("<b>Notas</b><ul>%s</ul>" % "".join("<li>%s</li>" % _esc(x) for x in obs))
        self.porque.setHtml("".join(h))
        # ranking
        crit = list(placar.PESOS_PADRAO)
        cols = ["#", _t("Fonte"), _t("Nota")] + [placar.NOMES[c] for c in crit] + [_t("Linhas"), _t("Vídeo"), _t("Notas")]
        self.ranking.clear()
        self.ranking.setColumnCount(len(cols))
        self.ranking.setHorizontalHeaderLabels(cols)
        for c, k in enumerate(crit):
            curto = QtWidgets.QTableWidgetItem({"resolucao": _t("Resolução"), "ruido": _t("Ruído"), "imagem": _t("Imagem"),
                                                "cores": _t("Cores")}.get(k, placar.NOMES[k]))
            curto.setToolTip("%s\n%s" % (placar.NOMES[k], placar.EXPLICA[k]))
            self.ranking.setHorizontalHeaderItem(3 + c, curto)
        self.ranking.setRowCount(len(parts))
        for r, i in enumerate(res.ordem):
            p = parts[i]
            nt = res.notas[i]
            vals = ["%dº" % (r + 1), "%s · %s" % (p.letra, p.fonte.nome), core.num(nt["total"], 1)] + \
                   [core.num(nt["criterios"][c]) for c in crit] + \
                   ["%s × %s" % (placar._tvl(p.nat.get("tvl_h")), placar._tvl(p.nat.get("tvl_v"))),
                    "%s · %s Mb/s" % (p.fonte.resumo(), core.num(p.tec["bitrate"] / 1e6, 1)),
                    " · ".join(p.nat.get("observacoes") or []) or "—"]
            for c, v in enumerate(vals):
                it = QtWidgets.QTableWidgetItem(v)
                if c == 1:
                    it.setIcon(QtGui.QIcon(arte.letra_pixmap(p.letra, 18)))
                    it.setToolTip(p.fonte.caminho)
                if c == 2 or 3 <= c < 3 + len(crit):
                    x = nt["total"] if c == 2 else nt["criterios"][crit[c - 3]]
                    it.setForeground(QtGui.QColor("#3ddc84" if x >= 80 else ("#ffd43b" if x >= 60 else "#ff5c5c")))
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if c == len(vals) - 1:
                    it.setToolTip("\n".join(p.nat.get("observacoes") or []))
                self.ranking.setItem(r, c, it)
            self.ranking.setRowHeight(r, 26)
        self.ranking.resizeColumnsToContents()
        self.ranking.setColumnWidth(1, min(360, self.ranking.columnWidth(1)))
        self.ranking.setColumnWidth(len(cols) - 1, 420)
        self.ranking.horizontalHeader().setStretchLastSection(True)
        self.lupa.mostrar(res)
        self.grafico.mostrar(res)
        self.fichas.setHtml(self._fichas_html())

    def _fichas_html(self):
        res = self.res
        css = ("<style>td{padding:3px 10px 3px 0;vertical-align:top} td:first-child{color:#8a8f98;white-space:nowrap}"
               " h3{color:#4dd0e1} .mono{font-family:Consolas,monospace}</style>")
        h = [css]
        for i in res.ordem:
            p = res.participantes[i]
            h.append(_t("<h3>%s · %s — nota %s</h3>") % (_esc(p.letra), _esc(p.fonte.nome),
                                                     core.num(res.notas[i]["total"], 1)))
            h.append(relatorio._ficha(res, i))
        return "".join(h)

    def _menu_ranking(self, pos):
        r = self.ranking.currentRow()
        if self.res is None or not (0 <= r < len(self.res.ordem)):
            return
        i = self.res.ordem[r]
        m = QtWidgets.QMenu(self)
        m.addAction(_t("Exportar…"), lambda: self._exportar(i))
        m.addAction(_t("Mostrar na pasta"), lambda: self._explorer(self.res.participantes[i].fonte.caminho))
        m.exec(self.ranking.viewport().mapToGlobal(pos))

    # ------------------------------------------------------------- saida
    def _pasta_saida(self):
        p = self.cfg.get("pasta_saida", "")
        if not p:
            p = os.path.join(os.path.expanduser("~"), "Videos", "EternalQuality")
        return p

    def _exportar(self, i=None):
        if self.res is None or self._ocupado():
            return
        i = self.res.ordem[0] if i is None else i
        p = self.res.participantes[i]
        plano = exp.como_exportar(p)
        nome = core.nome_de_arquivo_seguro(self.clipe.text().strip() or self._nome_clipe(p.fonte))
        base = QtWidgets.QFileDialog.getExistingDirectory(self, _t("Pasta de saída (será criada a subpasta \"%s\")")
                                                          % nome, self._pasta_saida())
        if not base:
            return
        self.cfg.set("pasta_saida", base)
        pasta = os.path.join(base, nome)
        copiar = False
        if plano["metodo"] == "inteiro":
            r = QtWidgets.QMessageBox.question(
                self, NOME_APP, _t("%s já é só o clipe: não há nada a cortar.\n\nCopiar o arquivo (byte a byte, com "
                "SHA-256 conferido) para a pasta de saída também?\n\n(Não = usar o arquivo onde ele está; o relatório e "
                "o JSON vão para a pasta de saída do mesmo jeito.)") % p.fonte.nome,
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No | QtWidgets.QMessageBox.Cancel,
                QtWidgets.QMessageBox.No)
            if r == QtWidgets.QMessageBox.Cancel:
                return
            copiar = r == QtWidgets.QMessageBox.Yes
        ferr, res = self.ferr, self.res
        sufixo = "" if i == res.ordem[0] else _t(" (fonte %s)") % p.letra
        if exp.recorte_possivel(p):
            self._exportar_recorte(p, pasta, nome + sufixo)
            return

        def tarefa(emitir, parar):
            emitir("msg", plano["texto"] + "…")
            out = exp.exportar(ferr, p, pasta, nome + sufixo, copiar, parar, lambda m: emitir("msg", m),
                               lambda x: emitir("prog", x))
            out["fonte"] = p.letra
            out["relatorio"] = relatorio.gravar(res, os.path.join(pasta, nome + sufixo + " - EternalQuality.html"),
                                                out)
            out["json"] = exp.gravar_proveniencia(res, os.path.join(pasta, nome + sufixo + ".eternalquality.json"),
                                                  out)
            return out
        self._rodar(tarefa, self._exportado, _t("Exportando %s…") % p.letra)

    def _referencia_curta(self, p):
        """O arquivo da referencia, se ela for uma copia que e so o clipe (para achar as bordas pelo mesmo quadro)."""
        res = self.res
        pref = res.participantes[res.referencia] if 0 <= res.referencia < len(res.participantes) else None
        if pref is None or pref is p or pref.fonte.tipo != "arquivo" or pref.fonte.duracao > 15 * 60:
            return None
        a, b = pref.trecho
        if (b - a) < 0.95 * pref.fonte.duracao:
            return None
        return pref.fonte.caminho

    def _exportar_recorte(self, p, pasta, nome):
        """1.3: achar o começo e o fim exatos, mostrar/perguntar, e gravar só o clipe."""
        ferr, res = self.ferr, self.res
        ref = self._referencia_curta(p)

        def achar(emitir, parar):
            os.makedirs(pasta, exist_ok=True)
            return bordas.preparar(ferr, p, pasta, ref, lambda m: emitir("msg", m), lambda x: emitir("prog", x),
                                   parar)

        def achou(rec):
            d = DialogoRecorte(ferr, rec, self)
            d.show()
            QtCore.QTimer.singleShot(150, d.perguntar_o_que_falta)
            if d.exec() != QtWidgets.QDialog.Accepted:
                rec.peca.apagar()
                ui_curto(self.status, _t("Cancelado"), _t("Exportação cancelada."))
                return
            modo = d.modo()

            def gravar(emitir, parar):
                try:
                    saida = exp._destino_livre(os.path.join(pasta, nome + ".mkv"))
                    out = exp.exportar_recorte(ferr, rec, saida, modo, parar, lambda m: emitir("msg", m),
                                               lambda x: emitir("prog", x))
                finally:
                    rec.peca.apagar()
                out["fonte"] = p.letra
                out["relatorio"] = relatorio.gravar(res, os.path.join(pasta, nome + " - EternalQuality.html"), out)
                out["json"] = exp.gravar_proveniencia(res, os.path.join(pasta, nome + ".eternalquality.json"), out)
                return out
            self._rodar(gravar, self._exportado, _t("Gravando o clipe de %s…") % p.letra)
        self._rodar(achar, achou, _t("Procurando o começo e o fim do clipe em %s…") % p.letra)

    def _exportado(self, out):
        self.export = out
        for l in out.get("linhas", []):
            self._log(l)
        self.status.setText(_t("Pronto: %s") % out["saida"])
        box = QtWidgets.QMessageBox(self)
        box.setWindowTitle(NOME_APP)
        box.setIcon(QtWidgets.QMessageBox.Information)
        if out.get("recodificados"):
            box.setText(_t("✓ Pronto · refaz %d q\n\n%s") % (out["recodificados"], out["saida"]))
        else:
            box.setText(_t("✓ Pronto · sem perda\n\n%s") % out["saida"])
        box.setDetailedText("\n".join(out.get("linhas", [])) + _t("\n\nRelatório e JSON em:\n") +
                            os.path.dirname(out["relatorio"]))
        b_dub = box.addButton("EternalDub", QtWidgets.QMessageBox.AcceptRole)
        b_pasta = box.addButton(_t("Pasta"), QtWidgets.QMessageBox.ActionRole)
        box.addButton(_t("Fechar"), QtWidgets.QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is b_dub:
            self._eternaldub()
        elif box.clickedButton() is b_pasta:
            self._explorer(out["saida"])

    def _eternaldub(self):
        if self.res is None:
            return
        if self.export:
            arq = self.export["saida"]
        else:
            pW = self.res.participantes[self.res.ordem[0]]
            if exp.como_exportar(pW)["metodo"] != "inteiro":
                QtWidgets.QMessageBox.information(
                    self, NOME_APP, _t("O vencedor é um trecho de um arquivo maior: exporte primeiro (sem perda) e "
                    "depois abra no EternalDub."))
                return
            arq = pW.fonte.caminho
        try:
            desc = exp.abrir_no_eternaldub(arq, self.cfg.get("eternaldub", ""))
            self._log(_t("EternalDub aberto (%s) com %s") % (desc, arq))
            self.status.setText(_t("Abrindo no EternalDub…"))
        except exp.ErroExportar as e:
            QtWidgets.QMessageBox.warning(self, NOME_APP, str(e))

    def _salvar_relatorio(self):
        if self.res is None:
            return
        nome = core.nome_de_arquivo_seguro(self.clipe.text().strip() or _t("comparação")) + " - EternalQuality.html"
        pasta = self.cfg.get("pasta_saida", "") or os.path.expanduser("~")
        cam, _ = QtWidgets.QFileDialog.getSaveFileName(self, _t("Salvar relatório"), os.path.join(pasta, nome),
                                                       _t("Página HTML (*.html)"))
        if not cam:
            return
        try:
            relatorio.gravar(self.res, cam, self.export)
            exp.gravar_proveniencia(self.res, os.path.splitext(cam)[0] + ".json", self.export)
        except OSError as e:
            QtWidgets.QMessageBox.warning(self, NOME_APP, _t("Não consegui gravar: %s") % e)
            return
        self._log(_t("Relatório: %s") % cam)
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(cam))

    def _mostrar_pasta(self):
        if self.export:
            self._explorer(self.export["saida"])
        elif self.res is not None:
            self._explorer(self.res.participantes[self.res.ordem[0]].fonte.caminho)

    @staticmethod
    def _explorer(caminho):
        if core.WINDOWS:
            import subprocess
            if os.path.isdir(caminho):
                subprocess.Popen(["explorer", os.path.normpath(caminho)])
            else:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(caminho)])
        else:
            QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(
                caminho if os.path.isdir(caminho) else os.path.dirname(caminho)))

    # ------------------------------------------------------------- opcoes / sobre
    def _pesquisa(self):
        if self.janela_pesquisa is None:
            self.janela_pesquisa = JanelaPesquisa(self)
        jp = self.janela_pesquisa
        jp.preencher_da_janela()
        jp.show()
        jp.raise_()
        jp.activateWindow()

    def _opcoes(self):
        d = DialogoOpcoes(self.cfg, self)
        if d.exec() == QtWidgets.QDialog.Accepted:
            self.ferr = self.cfg.ferramentas()
            self._atualizar_rodape()
            if self.res is not None:
                placar.calcular(self.res, self.cfg.get("pesos") or {})
                self._mostrar_resultado()
                self._tabela()

    def _sobre(self):
        QtWidgets.QMessageBox.about(
            self, NOME_APP,
            _t("<b>%s %s</b> — família EternalTools<br><br>Compara cópias do mesmo clipe (VOB, AVI, MKV, capítulo de "
            "DVD, trecho de uma live…) e aponta a melhor <b>imagem</b>: resolução real (detalhe confirmado pelas "
            "outras cópias), compressão, ruído, movimento (mesclas, pente), imagem completa (bordas, logo, "
            "proporção) e cores.<br><br>A análise só lê quadros. O clipe é gravado no quadro exato (começo e fim "
            "achados pela tela preta, silêncio, cortes e capítulos; pergunta quando não tem certeza): tudo copiado "
            "byte a byte pelo motor do EternalCut, menos os poucos quadros das pontas até o quadro-chave mais perto, "
            "recodificados na qualidade máxima. Sempre conferido.<br><br>"
            "FFmpeg: %s") % (NOME_APP, core.VERSAO, _esc(core.versao_ffmpeg(self.ferr))))

    def closeEvent(self, ev):
        if self.leitor_minis is not None:
            self.leitor_minis.finished.disconnect(self._pedir_minis)
            self.leitor_minis.parar = True
            self.leitor_minis.wait(5000)
        if self._ocupado():
            self.tarefa.parar.set()
            self.tarefa.wait(5000)
        super().closeEvent(ev)


def _esc(x):
    import html
    return html.escape(str(x))


# ----------------------------------------------------------------- autoteste
def autoteste(arquivo=None):
    """
    Gera 3 copias de um clipe de teste com o FFmpeg (boa / com blocos / ampliada de 1/4), compara e confere que a boa
    vence; exporta um trecho de MKV pelo motor do EternalCut. Escreve "AUTOTESTE OK" (ou o erro) no arquivo pedido.
    """
    linhas = []
    ok = True
    try:
        import subprocess
        ferr = core.achar_ferramentas()
        tmp = tempfile.mkdtemp(prefix="eq_autoteste_")
        os.environ.setdefault("ETERNALQUALITY_DADOS", os.path.join(tmp, "dados"))
        core.CACHE_DIR = core.Path(os.path.join(tmp, "dados", "cache"))
        fonte = "mandelbrot=s=640x480:rate=25,format=yuv420p"

        def ff(args):
            subprocess.run([ferr.ffmpeg, "-hide_banner", "-v", "error", "-y"] + args, check=True,
                           creationflags=core.CRIAR_SEM_JANELA)
        a = os.path.join(tmp, "A_boa.mkv")
        b = os.path.join(tmp, "B_blocos.mpg")
        c = os.path.join(tmp, "C_ampliada.mp4")
        ff(["-f", "lavfi", "-i", fonte, "-t", "14", "-c:v", "libx264", "-crf", "10", "-g", "25", a])
        ff(["-i", a, "-c:v", "mpeg2video", "-b:v", "500k", "-g", "12", b])
        ff(["-i", a, "-vf", "scale=320:240,scale=640:480", "-c:v", "libx264", "-crf", "12", c])
        ents = [comp.Entrada(fonte=core.sondar(ferr, x)) for x in (a, b, c)]
        res = comp.comparar(ferr, ents, "autoteste", {"momentos": 8}, msg=linhas.append)
        venc = res.participantes[res.ordem[0]].letra
        linhas.append("ranking: %s" % " > ".join(res.participantes[i].letra for i in res.ordem))
        if venc != "A":
            ok = False
            linhas.append("ERRO: o vencedor deveria ser A")
        p = res.participantes[0]
        p.trecho = (3.0, 9.0)
        out = exp.exportar(ferr, p, os.path.join(tmp, "saida"), "trecho")
        linhas += out["linhas"]
        # 1.3: bordas do clipe e gravacao no quadro exato (motor do EternalCut) com o FFmpeg instalado
        linhas.append("Recorte do clipe: " + bordas.autoteste(ferr, tmp))
        relatorio.gravar(res, os.path.join(tmp, "saida", "relatorio.html"), out)
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
        j = Janela()
        j.res = res
        j._mostrar_resultado()
        # pesquisa com IA: o .exe precisa levar o SSL (certificados do Windows) e montar o relatorio sem rede
        import ssl
        ctx = ssl.create_default_context()
        linhas.append("SSL: %s, %d certificados de AC" % (ssl.OPENSSL_VERSION, len(ctx.get_ca_certs())))
        r = pesq.Resultado(pedido={"titulo": "autoteste"}, modelo=pesq.MODELO_PADRAO,
                           texto='ok\n```json\n{"titulo": "autoteste", "releases": [{"id": "r1", "formato": "DVD"}],'
                                 ' "recomendacao": {"release": "r1"}}\n```')
        r.dados = pesq.extrair_json(r.texto)
        if "autoteste" not in pesq.relatorio_html(r) or not r.dados:
            ok = False
            linhas.append("ERRO: relatório da pesquisa")
        # capturas: uma limpa e uma "com DNR e dourada" do mesmo quadro (o .exe precisa levar o numpy/Pillow todo)
        import numpy as np
        from PIL import Image as _Im
        rng = np.random.default_rng(1)
        base = np.asarray(_Im.fromarray((40 + rng.random((18, 32, 3)) * 180).astype(np.uint8)).resize(
            (640, 360), _Im.Resampling.BICUBIC), np.float32)
        com_grao = np.clip(base + rng.normal(0, 9, base.shape[:2])[..., None], 0, 255)
        sem = np.asarray(_Im.fromarray(base.astype(np.uint8)).resize((960, 540), _Im.Resampling.BICUBIC),
                         np.float32) * np.array([1.05, 1.0, 0.8])
        ca = os.path.join(tmp, "DVD_01.png")
        cb = os.path.join(tmp, "BD_01.png")
        _Im.fromarray(com_grao.astype(np.uint8)).save(ca)
        _Im.fromarray(np.clip(sem, 0, 255).astype(np.uint8)).save(cb)
        rc = capt.comparar_capturas([capt.Captura(ca, "DVD"), capt.Captura(cb, "BD")])
        m = {e.nome: e.medidas for e in rc.edicoes}
        linhas.append("capturas: BD dnr=%s cor=%s" % (m["BD"].get("dnr"), m["BD"].get("cor")))
        if m["BD"].get("dnr") == "nenhum":
            ok = False
            linhas.append("ERRO: capturas — o DNR do BD não apareceu")
        if "waxy" not in ia_local.relevante(ia_local.texto_de_html(
                "<p>The Blu-ray looks waxy from heavy noise reduction.</p>")[1]):
            ok = False
            linhas.append("ERRO: leitura de página")
        r.capturas = rc.para_dict()
        r.recortes = list(rc.recortes)
        j._pesquisa()
        j.janela_pesquisa._mostrar(r)
        j.janela_pesquisa.close()
        j.close()
    except Exception:
        ok = False
        linhas.append(traceback.format_exc())
    texto = ("AUTOTESTE OK\n" if ok else "AUTOTESTE FALHOU\n") + "\n".join(linhas)
    if arquivo:
        with open(arquivo, "w", encoding="utf-8") as f:
            f.write(texto)
    else:
        print(texto)
    return ok


def principal():
    if "--autoteste" in sys.argv:
        resto = sys.argv[sys.argv.index("--autoteste") + 1:]
        QtWidgets.QApplication(sys.argv)
        sys.exit(0 if autoteste(resto[0] if resto else None) else 1)
    if "--gerar-icone" in sys.argv:
        QtWidgets.QApplication(sys.argv)
        pasta = os.path.dirname(os.path.abspath(__file__))
        arte.salvar_icone(os.path.join(pasta, "EternalQuality.ico"), os.path.join(pasta, "icone.png"))
        return
    if core.WINDOWS:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("EternalTools.EternalQuality")
        except Exception:
            pass
    app = QtWidgets.QApplication(sys.argv)
    app.setApplicationName(NOME_APP)
    app.setStyleSheet(ESTILO)
    app.setWindowIcon(arte.icone())

    def gancho(tipo, valor, tb):
        texto = "".join(traceback.format_exception(tipo, valor, tb))
        box = QtWidgets.QMessageBox(QtWidgets.QMessageBox.Critical, NOME_APP, _t("Erro inesperado: %s") % valor)
        box.setDetailedText(texto)
        box.exec()
    sys.excepthook = gancho
    j = Janela()
    tela_cheia_eternaltools(j)
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args:
        QtCore.QTimer.singleShot(200, lambda: j.adicionar(args))
    sys.exit(app.exec())



def tela_cheia_eternaltools(janela, atalho=True):
    r"""Abre a janela em tela cheia, como todos os apps EternalTools: sem a barra de título e por cima da barra de
    tarefas do Windows. F11 alterna entre tela cheia e janela maximizada; Alt+F4 fecha.
    Para voltar a abrir em janela: %USERPROFILE%\.eternaltools\tela.json com {"tela_cheia": false}."""
    import json as _json
    from pathlib import Path as _Path
    from PySide6.QtCore import Qt as _Qt
    from PySide6.QtGui import QKeySequence as _Seq, QShortcut as _Atalho
    try:
        cfg = _json.loads((_Path.home() / ".eternaltools" / "tela.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    if atalho:
        def alternar():
            if janela.isFullScreen():
                janela.showMaximized()
            else:
                janela.showFullScreen()
        a = _Atalho(_Seq("F11"), janela)
        a.setContext(_Qt.ShortcutContext.ApplicationShortcut)
        a.activated.connect(alternar)
        janela._atalho_tela_cheia = a
    if isinstance(cfg, dict) and cfg.get("tela_cheia") is False:
        janela.show()
    else:
        janela.showFullScreen()


if __name__ == "__main__":
    principal()
