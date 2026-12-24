# -*- coding: utf-8 -*-
import json
import os
import tempfile
import unittest

import EternalQuality_comparar as comp
import EternalQuality_core as core
import EternalQuality_exportar as exp
import EternalQuality_relatorio as relatorio
from tests import midia


class TestComparar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = core.achar_ferramentas()
        nomes = ["boa.mkv", "blocos.mpg", "ampliada.mp4", "logo.mkv", "esticada.mkv", "longa.mkv"]
        cls.ents = [comp.Entrada(fonte=core.sondar(cls.f, midia.gerar(n))) for n in nomes]
        cls.res = comp.comparar(cls.f, cls.ents, "Teste - Mandelbrot (2026)", {"momentos": 10})
        cls.p = {os.path.basename(p.fonte.caminho): p for p in cls.res.participantes}

    def test_boa_vence(self):
        venc = self.res.participantes[self.res.ordem[0]]
        self.assertIn(os.path.basename(venc.fonte.caminho), ("boa.mkv", "longa.mkv"))
        ultimos = [os.path.basename(self.res.participantes[i].fonte.caminho) for i in self.res.ordem[-3:]]
        self.assertIn("blocos.mpg", ultimos)
        self.assertIn("ampliada.mp4", ultimos)
        self.assertTrue(self.res.porque)

    def test_achou_o_clipe_na_longa(self):
        p = self.p["longa.mkv"]
        self.assertAlmostEqual(p.trecho[0], 20.0, delta=0.05)

    def test_logo(self):
        self.assertIsNotNone(self.p["logo.mkv"].tela.get("logo"))
        self.assertIn("superior direito", self.p["logo.mkv"].tela["logo"]["onde"])
        self.assertIsNone(self.p["boa.mkv"].tela.get("logo"))

    def test_proporcao_errada(self):
        t = self.p["esticada.mkv"].tela
        self.assertTrue(t["proporcao_errada"])
        self.assertAlmostEqual(t["dar_certa"], 4 / 3.0, delta=0.03)
        self.assertFalse(self.p["boa.mkv"].tela["proporcao_errada"])

    def test_resolucao_da_ampliada(self):
        a, b = self.p["ampliada.mp4"], self.p["boa.mkv"]
        self.assertLess(a.nat["tvl"], 0.75 * b.nat["tvl"])
        notas = {os.path.basename(p.fonte.caminho): self.res.notas[i]["criterios"]["resolucao"]
                 for i, p in enumerate(self.res.participantes)}
        self.assertLess(notas["ampliada.mp4"], 80)

    def test_blocos_e_compressao(self):
        self.assertGreater(self.p["blocos.mpg"].nat["blocos"], 0.3)
        self.assertGreater(self.p["blocos.mpg"].nat["blocos"], 2 * self.p["boa.mkv"].nat["blocos"])
        i = self.res.participantes.index(self.p["blocos.mpg"])
        self.assertLess(self.res.notas[i]["criterios"]["compressao"], 60)

    def test_relatorio_e_proveniencia(self):
        d = tempfile.mkdtemp()
        cam = relatorio.gravar(self.res, os.path.join(d, "r.html"))
        txt = open(cam, encoding="utf-8").read()
        self.assertIn('id="dados-eternalquality"', txt)
        self.assertIn("Lupa", txt)
        # 1.5: deslizador antes/depois (1o contra 2o) com as telas alinhadas
        self.assertEqual(txt.count('class="antes-depois"'), len(self.res.lupas))
        self.assertIn('type="range"', txt)
        j = exp.gravar_proveniencia(self.res, os.path.join(d, "r.json"))
        with open(j, encoding="utf-8") as f:
            dados = json.load(f)
        self.assertEqual(len(dados["fontes"]), 6)
        self.assertEqual(dados["ranking"][0], self.res.participantes[self.res.ordem[0]].letra)


class TestExportar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = core.achar_ferramentas()

    def _part(self, nome, trecho):
        import EternalQuality_localizar as loc
        import EternalQuality_metricas as met
        fo = core.sondar(self.f, nome)
        return met.Participante(fonte=fo, area=(0, 0, fo.video.largura, fo.video.altura),
                                mapa=loc.mapa_identidade(*trecho), trecho=trecho)

    def test_inteiro_nao_copia(self):
        p = self._part(midia.gerar("boa.mkv"), (0.0, midia.DUR))
        self.assertEqual(exp.como_exportar(p)["metodo"], "inteiro")
        out = exp.exportar(self.f, p, tempfile.mkdtemp(), "x")
        self.assertEqual(out["saida"], p.fonte.caminho)
        out = exp.exportar(self.f, p, tempfile.mkdtemp(), "x", copiar_inteiro=True)
        self.assertNotEqual(out["saida"], p.fonte.caminho)
        self.assertEqual(os.path.getsize(out["saida"]), os.path.getsize(p.fonte.caminho))

    def test_trecho_mkv_pelo_eternalcut(self):
        ec = exp.motor_eternalcut()
        if ec.checar_recursos(ec.Ferramentas(ffmpeg=self.f.ffmpeg, ffprobe=self.f.ffprobe)):
            self.skipTest("o motor do EternalCut pede FFmpeg 5 ou mais novo")
        p = self._part(midia.gerar("longa.mkv"), (20.0, 32.0))
        self.assertEqual(exp.como_exportar(p)["metodo"], "eternalcut")
        out = exp.exportar(self.f, p, tempfile.mkdtemp(), "clipe")
        self.assertTrue(out["saida"].endswith(".mkv"))
        fo = core.sondar(self.f, out["saida"])
        self.assertAlmostEqual(fo.duracao, 12.0, delta=1.2)
        self.assertTrue(any("idênticos" in l for l in out["linhas"]))

    def test_trecho_mpeg_ps_por_gop(self):
        p = self._part(midia.gerar("longa.mpg"), (20.0, 32.0))
        self.assertEqual(exp.como_exportar(p)["metodo"], "mpegps")
        out = exp.exportar(self.f, p, tempfile.mkdtemp(), "clipe")
        self.assertTrue(any("idênticos ao original" in l for l in out["linhas"]), out["linhas"])
        fo = core.sondar(self.f, out["saida"])
        self.assertAlmostEqual(fo.duracao, 12.0, delta=1.5)

    @unittest.skipUnless(midia.tem_dvdauthor(), "dvdauthor não instalado")
    def test_capitulo_de_dvd_por_setores(self):
        disco = midia.gerar_dvd()
        fo = core.sondar(self.f, disco)
        import EternalQuality_localizar as loc
        import EternalQuality_metricas as met
        c = fo.dvd_titulo.capitulos[1]
        m = loc.mapa_identidade(c.inicio, c.fim)
        m.capitulo = 2
        p = met.Participante(fonte=fo, area=(0, 0, 720, 576), mapa=m, trecho=(c.inicio, c.fim))
        out = exp.exportar(self.f, p, tempfile.mkdtemp(), "cap2")
        self.assertTrue(out["saida"].endswith(".VOB"))
        cel = [x for x in fo.dvd_titulo.celulas if c.inicio - 1e-3 <= x.inicio < c.fim - 1e-3]
        esperado = (cel[-1].setor1 - cel[0].setor0 + 1) * 2048
        self.assertEqual(os.path.getsize(out["saida"]), esperado)
        f2 = core.sondar(self.f, out["saida"])
        self.assertAlmostEqual(f2.duracao, midia.DUR, delta=0.6)


if __name__ == "__main__":
    unittest.main()


class TestMesmaCopiaEmDoisLugares(unittest.TestCase):
    """
    1.5.1: o mesmo arquivo salvo em dois lugares. O registro devolvia alguns centesimos/decimos de pixel de
    diferenca, a copia era reamostrada deslocada e, no deslizador da Lupa, a imagem "andava" quando a linha passava.
    """

    @classmethod
    def setUpClass(cls):
        import shutil
        cls.f = core.achar_ferramentas()
        a = midia.gerar("blocos.mpg")
        d = tempfile.mkdtemp()
        b = os.path.join(d, "a mesma copia.mpg")
        shutil.copyfile(a, b)
        cls.res = comp.comparar(cls.f, [comp.Entrada(fonte=core.sondar(cls.f, c)) for c in (a, b)], "Teste",
                                {"momentos": 8})

    def test_mesma_geometria(self):
        g = [p.tela["geo"] for p in self.res.participantes]
        self.assertEqual(g[0], g[1])

    def test_telas_alinhadas_identicas(self):
        self.assertTrue(self.res.lupas)
        for lp in self.res.lupas:
            a, b = (lp["alinhadas"][p.letra] for p in self.res.participantes)
            self.assertEqual(a, b, "a mesma copia saiu diferente no instante %s" % lp["t_ref"])
            self.assertEqual(*(lp["recortes"][p.letra] for p in self.res.participantes))

    def test_mesma_nota(self):
        self.assertAlmostEqual(self.res.notas[0]["total"], self.res.notas[1]["total"], places=6)


class TestRuidoDoRegistro(unittest.TestCase):
    def test_ruido_vira_nominal(self):
        g0 = (1.125, 0.0625, 1.0, 0.0)
        self.assertEqual(comp.geo_sem_ruido((1.125, 0.0621, 1.0, 0.0054), g0, 640, 480), g0)
        self.assertEqual(comp.geo_sem_ruido((1.1252, 0.0, 1.0002, 0.1), g0, 640, 480), g0)

    def test_deslocamento_de_verdade_fica(self):
        g0 = (1.125, 0.0625, 1.0, 0.0)
        g = (1.125, 2.06, 1.0, 0.0)                 # 2 px para o lado
        self.assertEqual(comp.geo_sem_ruido(g, g0, 640, 480), g)
        g = (1.13, 0.0625, 1.0, 0.0)                # escala diferente: 3 px na borda direita
        self.assertEqual(comp.geo_sem_ruido(g, g0, 640, 480), g)
