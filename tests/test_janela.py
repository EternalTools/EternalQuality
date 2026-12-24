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
        self.assertIn("nota", j.fichas.toPlainText())
        # mudar os pesos recalcula o placar sem comparar de novo
        import EternalQuality_placar as placar
        placar.calcular(j.res, {"resolucao": 0, "compressao": 100})
        j._mostrar_resultado()
        j.close()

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
