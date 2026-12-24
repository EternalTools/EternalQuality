# -*- coding: utf-8 -*-
"""Pesquisa de releases com IA: cliente da API testado contra um servidor falso (SSE), sem internet nem chave real."""
import http.server
import json
import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("ETERNALQUALITY_DADOS", tempfile.mkdtemp(prefix="eq_dados_"))

import EternalQuality_core as core          # noqa: E402
import EternalQuality_pesquisa as pesq      # noqa: E402

VEREDITO = {
    "titulo": "Hércules", "titulo_original": "Le fatiche di Ercole", "ano": 1958, "tipo": "filme",
    "resumo": "O Blu-ray japonês tem DNR forte; o DVD francês é a melhor imagem.",
    "recomendacao": {"release": "r2", "por_que": "sem DNR nem filtro dourado", "alternativa": "r1",
                     "confianca": "média", "observacao": ""},
    "releases": [
        {"id": "r1", "formato": "Blu-ray", "pais": "Japão", "selo": "IVC", "ano_lancamento": 2019,
         "dnr": "forte", "realce_bordas": "desconhecido", "cor": "alterada (filtro dourado)",
         "enquadramento": "cortado (esquerda e embaixo)", "compressao": "boa", "nota_imagem": 4,
         "pontos_fortes": ["versão mais completa"], "pontos_fracos": ["pele de cera"], "veredito": "evitar",
         "fontes": [1]},
        {"id": "r2", "formato": "DVD", "pais": "França", "selo": "?", "dnr": "nenhum", "cor": "fiel",
         "enquadramento": "completo", "compressao": "regular", "nota_imagem": 7, "veredito": "melhor",
         "fontes": [1, 2]}],
    "sobre_minhas_copias": "Seu DVD PAL com 5 áudios parece a edição russa/francesa.",
    "fontes": [{"n": 1, "titulo": "Peplum TV", "url": "https://peplumtv.example/hercules", "tipo": "análise",
                "o_que_diz": "glow e DNR"},
               {"n": 2, "titulo": "Fórum", "url": "https://forum.example/t/1", "tipo": "fórum", "o_que_diz": "DVD"}],
    "lacunas": "Não achei o EAN do DVD italiano.",
}


def sse(eventos):
    out = []
    for tipo, d in eventos:
        d = dict(d)
        d["type"] = tipo
        out.append("event: %s\ndata: %s\n\n" % (tipo, json.dumps(d)))
    return "".join(out).encode("utf-8")


def resposta_1():
    """Busca + resultado + pause_turn (a API para no meio da busca longa)."""
    q = json.dumps({"query": "Le fatiche di Ercole blu-ray DNR"})
    return sse([
        ("message_start", {"message": {"id": "msg_1", "type": "message", "role": "assistant", "content": [],
                                       "usage": {"input_tokens": 1000, "output_tokens": 1}}}),
        ("content_block_start", {"index": 0, "content_block": {"type": "text", "text": ""}}),
        ("content_block_delta", {"index": 0, "delta": {"type": "text_delta", "text": "Vou pesquisar."}}),
        ("content_block_stop", {"index": 0}),
        ("content_block_start", {"index": 1, "content_block": {"type": "server_tool_use", "id": "srvtoolu_1",
                                                               "name": "web_search", "input": {}}}),
        ("content_block_delta", {"index": 1, "delta": {"type": "input_json_delta", "partial_json": q[:15]}}),
        ("content_block_delta", {"index": 1, "delta": {"type": "input_json_delta", "partial_json": q[15:]}}),
        ("content_block_stop", {"index": 1}),
        ("content_block_start", {"index": 2, "content_block": {
            "type": "web_search_tool_result", "tool_use_id": "srvtoolu_1",
            "content": [{"type": "web_search_result", "url": "https://peplumtv.example/hercules",
                         "title": "Peplum TV review", "encrypted_content": "ENC123", "page_age": "2019"}]}}),
        ("content_block_stop", {"index": 2}),
        ("ping", {}),
        ("message_delta", {"delta": {"stop_reason": "pause_turn"},
                           "usage": {"output_tokens": 50, "server_tool_use": {"web_search_requests": 1}}}),
        ("message_stop", {}),
    ])


def resposta_2():
    """Leitura de pagina + texto com citacao + JSON final."""
    u = json.dumps({"url": "https://peplumtv.example/hercules"})
    final = "\n\n```json\n" + json.dumps(VEREDITO, ensure_ascii=False) + "\n```"
    return sse([
        ("message_start", {"message": {"id": "msg_2", "usage": {"input_tokens": 3000, "output_tokens": 1}}}),
        ("content_block_start", {"index": 0, "content_block": {"type": "server_tool_use", "id": "srvtoolu_2",
                                                               "name": "web_fetch", "input": {}}}),
        ("content_block_delta", {"index": 0, "delta": {"type": "input_json_delta", "partial_json": u}}),
        ("content_block_stop", {"index": 0}),
        ("content_block_start", {"index": 1, "content_block": {
            "type": "web_fetch_tool_result", "tool_use_id": "srvtoolu_2",
            "content": {"type": "web_fetch_result", "url": "https://peplumtv.example/hercules",
                        "content": {"type": "document", "title": "Peplum TV review",
                                    "source": {"type": "text", "media_type": "text/plain", "data": "..."}}}}}),
        ("content_block_stop", {"index": 1}),
        ("content_block_start", {"index": 2, "content_block": {"type": "text", "text": "", "citations": []}}),
        ("content_block_delta", {"index": 2, "delta": {"type": "citations_delta", "citation": {
            "type": "web_search_result_location", "url": "https://peplumtv.example/hercules",
            "title": "Peplum TV review", "encrypted_index": "x", "cited_text": "super smooth, almost fake"}}}),
        ("content_block_delta", {"index": 2, "delta": {"type": "text_delta", "text": "O Blu-ray tem DNR forte."}}),
        ("content_block_stop", {"index": 2}),
        ("content_block_start", {"index": 3, "content_block": {"type": "text", "text": ""}}),
        ("content_block_delta", {"index": 3, "delta": {"type": "text_delta", "text": final[:40]}}),
        ("content_block_delta", {"index": 3, "delta": {"type": "text_delta", "text": final[40:]}}),
        ("content_block_stop", {"index": 3}),
        ("message_delta", {"delta": {"stop_reason": "end_turn"},
                           "usage": {"output_tokens": 900, "server_tool_use": {"web_search_requests": 0,
                                                                               "web_fetch_requests": 1}}}),
        ("message_stop", {}),
    ])


class Servidor(http.server.BaseHTTPRequestHandler):
    roteiro = []          # lista de (codigo, corpo_bytes, content_type)
    pedidos = []

    def log_message(self, *a):
        pass

    def _responder(self):
        tam = int(self.headers.get("content-length") or 0)
        corpo = json.loads(self.rfile.read(tam).decode("utf-8")) if tam else None
        Servidor.pedidos.append({"caminho": self.path, "corpo": corpo, "chave": self.headers.get("x-api-key"),
                                 "versao": self.headers.get("anthropic-version")})
        codigo, dados, tipo = Servidor.roteiro.pop(0)
        self.send_response(codigo)
        self.send_header("content-type", tipo)
        self.send_header("content-length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    do_POST = _responder
    do_GET = _responder


def erro(codigo, msg, tipo="invalid_request_error"):
    return (codigo, json.dumps({"type": "error", "error": {"type": tipo, "message": msg}}).encode(), "application/json")


class TestPesquisa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Servidor)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        pesq.API_URL = "http://127.0.0.1:%d/v1/messages" % cls.srv.server_address[1]
        pesq.ESPERA_BASE = 0.05

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        Servidor.roteiro = []
        Servidor.pedidos = []
        os.environ.pop("ANTHROPIC_API_KEY", None)

    def pedido(self):
        return pesq.Pedido(titulo="Le fatiche di Ercole", ano="1958", tipo="filme",
                           observacoes="dizem que o Blu-ray tem DNR exagerado",
                           minhas_copias="- DVD-Video PAL 16:9, áudios: AC3 2.0 ru, AC3 2.0 it")

    def test_pesquisa_completa_com_pause_turn(self):
        Servidor.roteiro = [(200, resposta_1(), "text/event-stream"), (200, resposta_2(), "text/event-stream")]
        eventos = []
        res = pesq.pesquisar(self.pedido(), "sk-teste", ao_evento=lambda t, d: eventos.append((t, d)))
        self.assertEqual(len(Servidor.pedidos), 2)
        p1, p2 = Servidor.pedidos[0]["corpo"], Servidor.pedidos[1]["corpo"]
        self.assertEqual(Servidor.pedidos[0]["chave"], "sk-teste")
        self.assertEqual(Servidor.pedidos[0]["versao"], "2023-06-01")
        self.assertTrue(p1["stream"])
        self.assertEqual([t["type"] for t in p1["tools"]], ["web_search_20260318", "web_fetch_20260318"])
        self.assertIn("Le fatiche di Ercole", p1["messages"][0]["content"])
        self.assertIn("AC3 2.0 it", p1["messages"][0]["content"])
        # a continuacao devolve a mensagem do assistente como veio (com o resultado criptografado da busca)
        assist = p2["messages"][1]
        self.assertEqual(assist["role"], "assistant")
        tipos = [b["type"] for b in assist["content"]]
        self.assertEqual(tipos, ["text", "server_tool_use", "web_search_tool_result"])
        self.assertEqual(assist["content"][1]["input"], {"query": "Le fatiche di Ercole blu-ray DNR"})
        self.assertEqual(assist["content"][2]["content"][0]["encrypted_content"], "ENC123")
        # resultado
        self.assertEqual(res.buscas, 1)
        self.assertEqual(res.leituras, 1)
        self.assertEqual(res.dados["recomendacao"]["release"], "r2")
        self.assertEqual(res.uso["input_tokens"], 4000)
        self.assertEqual(res.uso["server_tool_use"]["web_search_requests"], 1)
        self.assertIn(("Peplum TV review", "https://peplumtv.example/hercules", "super smooth, almost fake"),
                      res.citacoes)
        self.assertIn(("busca", "Le fatiche di Ercole blu-ray DNR"), eventos)
        self.assertIn(("abrindo", "https://peplumtv.example/hercules"), eventos)
        # historico e relatorio
        cam = pesq.gravar_resultado(res)
        self.assertTrue(any(c == cam for c, _, _ in pesq.historico()))
        r2 = pesq.abrir_resultado(cam)
        self.assertEqual(r2.dados["releases"][0]["selo"], "IVC")
        html = pesq.relatorio_html(r2)
        self.assertIn("EDIÇÃO RECOMENDADA", html)
        self.assertIn("DVD · França", html)
        self.assertIn("selo ruim", html)           # DNR forte
        self.assertIn("https://forum.example/t/1", html)
        self.assertNotIn("```", html)

    def test_volta_para_ferramentas_basicas(self):
        Servidor.roteiro = [erro(400, "tools.0: Input tag 'web_search_20260318' found using 'type' does not match"),
                            (200, resposta_2(), "text/event-stream")]
        res = pesq.pesquisar(self.pedido(), "sk-teste")
        self.assertEqual([t["type"] for t in Servidor.pedidos[1]["corpo"]["tools"]],
                         ["web_search_20250305", "web_fetch_20250910"])
        self.assertEqual(res.ferramentas, "web_search_20250305 + web_fetch_20250910")
        self.assertIsNotNone(res.dados)

    def test_tenta_de_novo_quando_sobrecarregada(self):
        Servidor.roteiro = [erro(529, "Overloaded", "overloaded_error"), erro(429, "rate", "rate_limit_error"),
                            (200, resposta_2(), "text/event-stream")]
        res = pesq.pesquisar(self.pedido(), "sk-teste")
        self.assertEqual(len(Servidor.pedidos), 3)
        self.assertIsNotNone(res.dados)
        self.assertTrue(any(k == "aviso" for k, _, _ in res.rastro))

    def test_chave_recusada(self):
        Servidor.roteiro = [erro(401, "invalid x-api-key", "authentication_error")]
        with self.assertRaises(pesq.ErroPesquisa) as c:
            pesq.pesquisar(self.pedido(), "sk-errada")
        self.assertIn("401", str(c.exception))
        with self.assertRaises(pesq.ErroPesquisa):
            pesq.pesquisar(self.pedido(), "")

    def test_testar_chave(self):
        Servidor.roteiro = [(200, json.dumps({"data": [{"id": "claude-sonnet-5-5"}]}).encode(), "application/json")]
        ok, txt = pesq.testar_chave("sk-teste")
        self.assertTrue(ok)
        self.assertIn("claude-sonnet-5-5", txt)
        self.assertTrue(Servidor.pedidos[0]["caminho"].startswith("/v1/models"))

    def test_cancelar(self):
        Servidor.roteiro = [(200, resposta_1(), "text/event-stream")]
        ev = threading.Event()
        ev.set()
        with self.assertRaises(core.Cancelado):
            pesq.pesquisar(self.pedido(), "sk-teste", cancelar=ev)

    def test_extrair_json(self):
        self.assertEqual(pesq.extrair_json('texto\n```json\n{"a": 1,}\n```'), {"a": 1})
        self.assertEqual(pesq.extrair_json('```json\n{"a":1}\n```\n e depois ```json\n{"b":2}\n```'), {"b": 2})
        self.assertEqual(pesq.extrair_json('sem bloco {"c": [1, 2]} fim'), {"c": [1, 2]})
        self.assertIsNone(pesq.extrair_json("nada aqui"))
        self.assertEqual(pesq.texto_sem_json('Oi.\n```json\n{"a":1}\n```'), "Oi.")

    def test_tmdb_e_mensagem(self):
        self.assertEqual(pesq.id_tmdb("https://www.themoviedb.org/movie/23439-le-fatiche-di-ercole"), ("movie", 23439))
        self.assertEqual(pesq.id_tmdb("https://www.themoviedb.org/tv/1399?language=pt"), ("tv", 1399))
        self.assertEqual(pesq.id_tmdb("tmdb:23439"), ("movie", 23439))
        self.assertIsNone(pesq.id_tmdb("Hercules 1958"))
        p = pesq.Pedido(titulo="https://www.themoviedb.org/movie/23439", tmdb={"titulo_original": "Le fatiche di Ercole",
                                                                              "imdb": "tt0051739"})
        m = pesq.mensagem_do_pedido(p)
        self.assertIn("https://www.themoviedb.org/movie/23439", m)
        self.assertIn("https://www.imdb.com/title/tt0051739/", m)

    def test_segredo_guardado_fora_do_config(self):
        pesq.gravar_chave("sk-ant-api03-abcdefghijklmnop")
        self.assertEqual(pesq.ler_chave(), "sk-ant-api03-abcdefghijklmnop")
        os.environ["ANTHROPIC_API_KEY"] = "sk-da-variavel"
        self.assertEqual(pesq.ler_chave(), "sk-da-variavel")
        os.environ.pop("ANTHROPIC_API_KEY")
        pesq.gravar_chave("")
        self.assertEqual(pesq.ler_chave(), "")
        self.assertEqual(pesq.chave_mascarada("sk-ant-api03-abcdefghijklmnop"), "sk-ant-api…mnop")


if __name__ == "__main__":
    unittest.main()
