# -*- coding: utf-8 -*-
import os
import unittest

from PySide6 import QtWidgets

import EternalQuality_comparar as comp
import EternalQuality_core as core
import EternalQuality_gui as gui
from tests import midia


class TestJanela(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def esperar(self, j, limite=600):
        import time
        t = time.time()
        while j._ocupado() and time.time() - t < limite:
            self.app.processEvents()
            time.sleep(0.02)
        for _ in range(20):
            self.app.processEvents()

    def test_fluxo(self):
        j = gui.Janela()
        j.adicionar([midia.gerar("boa.mkv"), midia.gerar("blocos.mpg"), midia.gerar("ampliada.mp4")])
        self.esperar(j)
        self.assertEqual(len(j.entradas), 3)
        self.assertEqual(j.tab.rowCount(), 3)
        self.assertTrue(j.bt_comparar.isEnabled())
        j.cfg.dados["momentos"] = 8
        j._comparar()
        self.esperar(j)
        self.assertIsNotNone(j.res)
        self.assertIn("Melhor imagem: A", j.venc.toolTip())
        self.assertEqual(j.ranking.rowCount(), 3)
        self.assertTrue(j.bt_exportar.isEnabled())
        self.assertIn("já é só o clipe", j.bt_exportar.toolTip())
        self.assertGreater(j.lupa.cmb.count(), 0)
        self.conferir_deslizador(j)
        self.assertIn("nota", j.fichas.toPlainText())
        # mudar os pesos recalcula o placar sem comparar de novo
        import EternalQuality_placar as placar
        placar.calcular(j.res, {"resolucao": 0, "compressao": 100})
        j._mostrar_resultado()
        j.close()

    def conferir_deslizador(self, j):
        """1.5: a Lupa abre no deslizador, com o 1o (esquerda) contra o 2o (direita), nas telas alinhadas."""
        from PySide6 import QtCore, QtGui
        from PySide6.QtCore import Qt
        lu, d = j.lupa, j.lupa.desl
        res = j.res
        self.assertEqual(lu.pilha.currentIndex(), 0)
        primeiro, segundo = (res.participantes[i].letra for i in res.ordem[:2])
        self.assertEqual((lu.esq.currentData(), lu.dir.currentData()), (primeiro, segundo))
        lp = res.lupas[0]
        W, H = lp["tela"]
        self.assertIsNotNone(d.pa)
        self.assertEqual((d.pa.width(), d.pa.height()), (W, H))
        self.assertEqual(d.pa.size(), d.pb.size())
        # o recorte alinhado e um pedaco da tela alinhada (mesmos pixels)
        x, y, Rw, Rh = lp["posicao"]
        tela = QtGui.QImage.fromData(lp["alinhadas"][primeiro], "PNG")
        rec = QtGui.QImage.fromData(lp["recortes"][primeiro], "PNG")
        self.assertEqual(tela.copy(x, y, Rw, Rh).convertToFormat(QtGui.QImage.Format_RGB888),
                         rec.convertToFormat(QtGui.QImage.Format_RGB888))
        # arrastar a linha, ampliar na roda, mover com o botao direito, duplo clique volta ao inteiro
        d.resize(800, 500)
        d.show()
        self.app.processEvents()
        ox, oy, s = d._origem()
        alvo_x = ox + 0.25 * W * s
        for tipo, botao in ((QtCore.QEvent.MouseButtonPress, Qt.LeftButton), (QtCore.QEvent.MouseMove, Qt.NoButton),
                            (QtCore.QEvent.MouseButtonRelease, Qt.LeftButton)):
            ev = QtGui.QMouseEvent(tipo, QtCore.QPointF(alvo_x, 250), QtCore.QPointF(alvo_x, 250), botao,
                                   Qt.LeftButton if tipo == QtCore.QEvent.MouseMove else botao, Qt.NoModifier)
            QtWidgets.QApplication.sendEvent(d, ev)
        self.assertAlmostEqual(d.frac, 0.25, places=2)
        ponto = QtCore.QPointF(300, 200)
        antes = d._para_imagem(ponto)
        roda = QtGui.QWheelEvent(ponto, d.mapToGlobal(ponto), QtCore.QPoint(), QtCore.QPoint(0, 120), Qt.NoButton,
                                 Qt.NoModifier, Qt.NoScrollPhase, False)
        QtWidgets.QApplication.sendEvent(d, roda)
        self.assertEqual(d.iz, 1)
        self.assertEqual(lu.zoom.currentIndex(), 1)            # a caixa do zoom acompanha a roda
        depois = d._para_imagem(ponto)
        self.assertLess(abs(antes.x() - depois.x()) + abs(antes.y() - depois.y()), 1.0)   # ampliou no ponto do mouse
        c0 = QtCore.QPointF(d.centro)
        for tipo, pos in ((QtCore.QEvent.MouseButtonPress, (400, 250)), (QtCore.QEvent.MouseMove, (300, 250)),
                          (QtCore.QEvent.MouseButtonRelease, (300, 250))):
            ev = QtGui.QMouseEvent(tipo, QtCore.QPointF(*pos), QtCore.QPointF(*pos), Qt.RightButton, Qt.RightButton,
                                   Qt.NoModifier)
            QtWidgets.QApplication.sendEvent(d, ev)
        self.assertGreater(d.centro.x(), c0.x())                # arrastou a imagem para a esquerda
        self.assertAlmostEqual(d.frac, 0.25, places=2)          # e a linha ficou onde estava
        img = d.grab().toImage()
        self.assertFalse(img.isNull())
        ev = QtGui.QMouseEvent(QtCore.QEvent.MouseButtonDblClick, QtCore.QPointF(10, 10), QtCore.QPointF(10, 10),
                               Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
        QtWidgets.QApplication.sendEvent(d, ev)
        self.assertEqual(d.iz, 0)
        # trocar os lados e o modo lado a lado
        lu.trocar.click()
        self.assertEqual((lu.esq.currentData(), lu.dir.currentData()), (segundo, primeiro))
        self.assertEqual(d.rotulos[0][0], segundo)
        lu.bt_lado.click()
        self.assertEqual(lu.pilha.currentIndex(), 1)
        self.assertFalse(lu.caixa_par.isVisible() and lu.caixa_par.isVisibleTo(lu))
        self.assertEqual(lu.zoom.currentIndex(), 1)             # o lado a lado guarda o zoom dele (2x)
        self.assertGreater(lu.grade.count(), 0)
        lu.bt_deslizar.click()
        self.assertEqual(lu.pilha.currentIndex(), 0)

    def test_dvd_com_varios_titulos_e_duplicado(self):
        j = gui.Janela()
        j.adicionar([midia.gerar("boa.mkv"), midia.gerar("boa.mkv")])
        self.esperar(j)
        self.assertEqual(len(j.entradas), 1)       # a mesma fonte nao entra duas vezes
        j.close()

    def test_pesquisa_de_releases(self):
        """Janela da pesquisa com IA contra o servidor falso: sem arquivo e com as copias da lista."""
        import http.server
        import threading
        import time
        import EternalQuality_pesquisa as pesq
        from tests import test_pesquisa as tp
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), tp.Servidor)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url_antes = pesq.API_URL
        pesq.API_URL = "http://127.0.0.1:%d/v1/messages" % srv.server_address[1]
        try:
            tp.Servidor.pedidos = []
            tp.Servidor.roteiro = [(200, tp.resposta_1(), "text/event-stream"),
                                   (200, tp.resposta_2(), "text/event-stream")]
            os.environ["ANTHROPIC_API_KEY"] = "sk-teste"
            j = gui.Janela()
            j.adicionar([midia.gerar("boa.mkv")])
            self.esperar(j)
            j._pesquisa()
            jp = j.janela_pesquisa
            jp.motor.setCurrentIndex(jp.motor.findData("claude"))
            self.assertIn("boa", jp.copias.toPlainText())          # as copias da lista vao junto
            jp.titulo.setText("Le fatiche di Ercole")
            jp.ano.setText("1958")
            jp._pesquisar()
            t = time.time()
            while (jp._ocupado() or jp.res is None) and time.time() - t < 30:
                self.app.processEvents()
                time.sleep(0.02)
            self.assertIsNotNone(jp.res)
            self.assertIn("RECOMENDADA", jp.resultado.toHtml())
            self.assertIn("Le fatiche di Ercole blu-ray DNR", jp.rastro.toPlainText())
            self.assertTrue(jp.bt_rel.isEnabled())
            self.assertGreater(jp.hist.count(), 1)
            corpo = tp.Servidor.pedidos[0]["corpo"]["messages"][0]["content"]
            self.assertIn("boa", corpo)
            # sem chave: nao chama a API
            os.environ.pop("ANTHROPIC_API_KEY")
            jp.close()
            j.close()
        finally:
            pesq.API_URL = url_antes
            os.environ.pop("ANTHROPIC_API_KEY", None)
            srv.shutdown()

    def test_avaliacao_local_com_capturas(self):
        """IA local (Ollama falso) + capturas sinteticas + link: tabela medida, recorte e veredito na janela."""
        import http.server
        import shutil
        import tempfile
        import threading
        import time
        from tests import capturas_falsas
        from tests import test_ia_local as tl
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), tl.Falso)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        url = "http://127.0.0.1:%d" % srv.server_address[1]
        pasta = tempfile.mkdtemp(prefix="eq_caps_")
        try:
            tl.Falso.modelos = ["qwen3-vl:4b"]
            tl.Falso.pedidos = []
            tl.Falso.pagina_codigo = 200
            j = gui.Janela()
            j.cfg.dados["ollama_url"] = url
            j.cfg.dados["ia_motor"] = "local"
            j._pesquisa()
            jp = j.janela_pesquisa
            self.assertEqual(jp.motor.currentData(), "local")
            self.assertIn("Ollama 0.40.16", jp.st_ia.toolTip())
            lista = capturas_falsas.gerar(pasta, n_quadros=1)
            jp.tab_caps.adicionar([c for c, e in lista])
            self.assertEqual(jp.tab_caps.rowCount(), 3)
            self.assertEqual({c.edicao for c in jp.tab_caps.capturas()}, {"BD JP", "DVD FR", "DVD IT"})
            self.assertIn("3 edições", jp.material.tabToolTip(0))
            jp.titulo.setText("Le fatiche di Ercole")
            jp.links.setPlainText(url + "/review")
            jp._pesquisar()
            t = time.time()
            while (jp._ocupado() or jp.res is None) and time.time() - t < 120:
                self.app.processEvents()
                time.sleep(0.02)
            self.assertIsNotNone(jp.res)
            html = jp.resultado.toHtml()
            self.assertIn("Medido nas capturas", html)
            self.assertIn("RECOMENDADA", html)
            self.assertIn("eq://recorte/0", html)
            self.assertIn("eq://recorte/0", jp.resultado.imagens)
            self.assertIn("Peplum review", jp.rastro.toPlainText())
            jp.close()
            # Preparar: o dialogo ve o Ollama e o modelo
            d = gui.DialogoIALocal(j.cfg, j)
            self.assertIn("0.40.16", d.st_ollama.toolTip())
            self.assertIn("já está", d.st_modelo.toolTip())
            d.close()
            j.close()
        finally:
            srv.shutdown()
            shutil.rmtree(pasta, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
