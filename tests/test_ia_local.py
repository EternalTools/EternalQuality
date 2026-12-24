# -*- coding: utf-8 -*-
"""IA local (Ollama) e capturas: servidor falso do Ollama + pagina falsa; capturas sinteticas com defeitos conhecidos."""
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("ETERNALQUALITY_DADOS", tempfile.mkdtemp(prefix="eq_dados_"))

import EternalQuality_capturas as capt      # noqa: E402
import EternalQuality_core as core          # noqa: E402
import EternalQuality_ia_local as ia        # noqa: E402
import EternalQuality_pesquisa as pesq      # noqa: E402
from tests import capturas_falsas           # noqa: E402

RESPOSTA = {
    "titulo": "Le fatiche di Ercole", "ano": "1958", "resumo": "O DVD francês tem a imagem mais natural.",
    "recomendacao": {"release": "r2", "por_que": "sem DNR, cor natural, quadro completo", "confianca": "média"},
    "releases": [
        {"id": "r1", "formato": "Blu-ray", "pais": "Japão", "dnr": "forte", "cor": "dourada", "veredito": "evitar",
         "fontes": [1, 7]},
        {"id": "r2", "formato": "DVD", "pais": "França", "dnr": "nenhum", "veredito": "melhor", "nota_imagem": 7,
         "fontes": [1]}],
    "lacunas": "Sem dados do DVD italiano.",
    "fontes": [{"n": 9, "url": "https://inventado.example"}]}

PAGINA = ("<html><head><title>Peplum review</title><script>var x=1;</script></head><body><nav>menu menu</nav>"
          "<p>Some unrelated intro about the cast and the plot of the movie, long enough to be a paragraph.</p>"
          "<p>The Japanese Blu-ray shows extreme noise reduction: skin looks waxy and the grain is completely "
          "scrubbed, with a golden filter on top of everything.</p>"
          "<p>The French DVD has natural grain and colours, and it is not cropped on the left side.</p>"
          + "<p>Lorem ipsum filler paragraph number %d that talks about nothing relevant at all here.</p>" * 0
          + "</body></html>")


class Falso(http.server.BaseHTTPRequestHandler):
    pedidos = []
    modelos = ["qwen3-vl:4b"]
    pagina_codigo = 200

    def log_message(self, *a):
        pass

    def _enviar(self, codigo, corpo, tipo="application/json"):
        dados = corpo if isinstance(corpo, bytes) else corpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("content-type", tipo)
        self.send_header("content-length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_GET(self):
        if self.path == "/api/version":
            return self._enviar(200, json.dumps({"version": "0.40.16"}))
        if self.path == "/api/tags":
            return self._enviar(200, json.dumps({"models": [{"name": m, "model": m} for m in Falso.modelos]}))
        if self.path == "/review":
            return self._enviar(Falso.pagina_codigo, PAGINA, "text/html; charset=utf-8")
        return self._enviar(404, "{}")

    def do_POST(self):
        tam = int(self.headers.get("content-length") or 0)
        corpo = json.loads(self.rfile.read(tam).decode("utf-8"))
        Falso.pedidos.append((self.path, corpo))
        if self.path == "/api/pull":
            linhas = [{"status": "pulling manifest"},
                      {"status": "downloading", "total": 100, "completed": 40},
                      {"status": "downloading", "total": 100, "completed": 100},
                      {"status": "success"}]
            Falso.modelos.append(corpo["model"])
            return self._enviar(200, "\n".join(json.dumps(x) for x in linhas) + "\n", "application/x-ndjson")
        if self.path == "/api/chat":
            if corpo["model"] not in Falso.modelos:
                return self._enviar(404, json.dumps({"error": "model '%s' not found" % corpo["model"]}))
            txt = json.dumps(RESPOSTA, ensure_ascii=False)
            partes = [txt[i:i + 50] for i in range(0, len(txt), 50)]
            linhas = [{"message": {"role": "assistant", "content": p}, "done": False} for p in partes]
            linhas.append({"message": {"role": "assistant", "content": ""}, "done": True, "done_reason": "stop",
                           "prompt_eval_count": 1234, "eval_count": 321})
            return self._enviar(200, "\n".join(json.dumps(x) for x in linhas) + "\n", "application/x-ndjson")
        return self._enviar(404, "{}")


class TestIALocal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Falso)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d" % cls.srv.server_address[1]

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        Falso.pedidos = []
        Falso.modelos = ["qwen3-vl:4b"]
        Falso.pagina_codigo = 200

    def test_estado_e_baixar(self):
        e = ia.estado(self.url)
        self.assertTrue(e["ok"])
        self.assertEqual(e["versao"], "0.40.16")
        self.assertTrue(ia.tem_modelo(e["modelos"], "qwen3-vl:4b"))
        self.assertFalse(ia.tem_modelo(e["modelos"], "qwen3-vl:2b"))
        prog = []
        ia.baixar_modelo("qwen3-vl:2b", self.url, lambda f, t: prog.append((f, t)))
        self.assertIn((0.4, "downloading"), prog)
        self.assertTrue(ia.tem_modelo(ia.estado(self.url)["modelos"], "qwen3-vl:2b"))
        sem = ia.estado("http://127.0.0.1:9")
        self.assertFalse(sem["ok"])
        self.assertIn("Ollama", sem["erro"])

    def test_pagina_so_o_relevante(self):
        titulo, texto = ia.baixar_pagina(self.url + "/review")
        self.assertEqual(titulo, "Peplum review")
        self.assertIn("waxy", texto)
        self.assertNotIn("var x", texto)
        self.assertNotIn("menu menu", texto)
        longos = ["paragrafo de enchimento numero %d sem nada a ver com o assunto principal" % i for i in range(400)]
        longos.insert(200, "The Blu-ray has heavy DNR and a golden colour grading compared to the DVD release.")
        r = ia.relevante(longos, limite=3000)
        self.assertIn("heavy DNR", r)
        self.assertLess(len(r), 3000)
        Falso.pagina_codigo = 403
        with self.assertRaises(ia.ErroLocal) as c:
            ia.baixar_pagina(self.url + "/review")
        self.assertIn("cole", str(c.exception))

    def test_avaliar_com_links_capturas_e_texto(self):
        pasta = tempfile.mkdtemp(prefix="eq_caps_")
        try:
            lista = capturas_falsas.gerar(pasta, n_quadros=1)
            caps = [capt.Captura(c, e) for c, e in lista if "IT" not in e]
            rc = capt.comparar_capturas(caps)
            ped = pesq.Pedido(titulo="Le fatiche di Ercole", ano="1958", observacoes="dizem que o BD tem DNR")
            pl = ia.PedidoLocal(ped, [self.url + "/review", self.url + "/nao-existe"], "Texto do fórum: DVD melhor.",
                                rc, imagens=True)
            ev = []
            res = ia.avaliar(pl, "qwen3-vl:4b", self.url, ao_evento=lambda t, d: ev.append((t, d)))
        finally:
            shutil.rmtree(pasta, ignore_errors=True)
        caminho, corpo = [p for p in Falso.pedidos if p[0] == "/api/chat"][0]
        self.assertIs(corpo["think"], False)
        self.assertEqual(corpo["format"]["type"], "object")
        self.assertEqual(corpo["options"]["num_ctx"], ia.CONTEXTO_PADRAO)
        msg = corpo["messages"][1]
        self.assertIn("MEDIDAS DO PROGRAMA", msg["content"])
        self.assertIn("DNR medido: forte", msg["content"])
        self.assertIn("[1] Peplum review", msg["content"])
        self.assertIn("waxy", msg["content"])
        self.assertIn("[2] Texto colado", msg["content"])
        self.assertEqual(len(msg["images"]), 1)
        self.assertEqual(res.modelo, "ollama:qwen3-vl:4b")
        self.assertEqual(res.dados["recomendacao"]["release"], "r2")
        # fontes: so as que demos; o numero 7 (inexistente) sai
        self.assertEqual([f["n"] for f in res.dados["fontes"]], [1, 2])
        self.assertEqual(res.dados["releases"][0]["fontes"], [1])
        self.assertEqual(res.uso, {"input_tokens": 1234, "output_tokens": 321})
        self.assertTrue(any(k == "aviso" and "nao-existe" in u for k, t, u in res.rastro))
        # guardar com as capturas e reabrir; relatorio com a tabela medida e a imagem
        res.capturas = rc.para_dict()
        res.recortes = list(rc.recortes)
        cam = pesq.gravar_resultado(res)
        r2 = pesq.abrir_resultado(cam)
        self.assertEqual(len(r2.recortes), 1)
        html = pesq.relatorio_html(r2)
        self.assertIn("Medido nas capturas", html)
        self.assertIn("data:image/png;base64,", html)
        self.assertIn("IA local qwen3-vl:4b", html)

    def test_modelo_faltando(self):
        ped = pesq.Pedido(titulo="X")
        with self.assertRaises(ia.ErroLocal) as c:
            ia.avaliar(ia.PedidoLocal(ped, [], "texto"), "qwen3-vl:8b", self.url)
        self.assertIn("Preparar", str(c.exception))


class TestCapturas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.mkdtemp(prefix="eq_caps_")
        cls.lista = capturas_falsas.gerar(cls.pasta, n_quadros=2)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def test_tres_edicoes(self):
        # ordem embaralhada: o programa acha os pares pelo conteudo
        caps = [capt.Captura(c, e) for c, e in reversed(self.lista)]
        r = capt.comparar_capturas(caps)
        self.assertEqual(r.referencia, "Blu-ray JP")
        self.assertEqual(len(r.pares), 2)
        m = {e.nome: e.medidas for e in r.edicoes}
        self.assertEqual(m["Blu-ray JP"]["dnr"], "forte")
        self.assertIn("dourado", m["Blu-ray JP"]["cor"])
        self.assertIn("mais escura", m["Blu-ray JP"]["cor"])
        self.assertAlmostEqual(m["Blu-ray JP"]["falta"]["esquerda"], 5.0, delta=0.6)
        self.assertAlmostEqual(m["Blu-ray JP"]["falta"]["baixo"], 4.0, delta=0.6)
        self.assertEqual(m["DVD FR"]["dnr"], "nenhum")
        self.assertEqual(m["DVD FR"]["enquadramento"], "completo")
        self.assertTrue(m["DVD FR"]["cor"].startswith("parecida"))
        self.assertEqual(m["DVD IT"]["dnr"], "nenhum")
        self.assertAlmostEqual(m["DVD IT"]["falta"]["cima"], 2.0, delta=0.6)
        self.assertGreater(m["Blu-ray JP"]["linhas"], 1.8 * m["DVD FR"]["linhas"])
        self.assertTrue(r.recortes and r.recortes[0][:4] == b"\x89PNG")
        self.assertIn("DNR medido: forte", capt.resumo_texto(r))

    def test_duas_edicoes_e_erros(self):
        caps = [capt.Captura(c, e) for c, e in self.lista if e != "DVD IT"]
        r = capt.comparar_capturas(caps)
        m = {e.nome: e.medidas for e in r.edicoes}
        self.assertTrue(m["DVD FR"]["cor"].startswith("diferente"))
        self.assertTrue(any("duas edições" in a for a in r.avisos))
        with self.assertRaises(core.ErroQualidade):
            capt.comparar_capturas([capt.Captura(c, "mesma") for c, e in self.lista])
        self.assertEqual(capt.edicao_pelo_nome(os.path.join("x", "Bluray JP", "01.png")), "Bluray JP")
        self.assertEqual(capt.edicao_pelo_nome(os.path.join("x", "caps", "DVD_FR_02.png")), "DVD FR")


if __name__ == "__main__":
    unittest.main()
