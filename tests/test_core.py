# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

import numpy as np

import EternalQuality_core as core
from tests import midia


class TestTextos(unittest.TestCase):
    def test_tempo(self):
        self.assertAlmostEqual(core.ler_tempo("3:45,2"), 225.2)
        self.assertAlmostEqual(core.ler_tempo("1:02:03"), 3723.0)
        self.assertAlmostEqual(core.ler_tempo("12.5"), 12.5)
        self.assertEqual(core.fmt_tempo(225.24), "3:45,2")
        self.assertEqual(core.fmt_tempo(3723.0, False), "1:02:03")
        with self.assertRaises(ValueError):
            core.ler_tempo("")

    def test_chave_texto(self):
        # 'А-HA' com A cirilico (pasta de torrent do usuario) e 'T.V.' casam
        self.assertEqual(core.chave_texto("А-HA"), "aha")
        self.assertIn(core.chave_texto("sun always shines tv"),
                      core.chave_texto("03. The Sun Always Shines On T.V..VOB").replace("on", ""))
        self.assertEqual(core.num(1234.5, 1), "1.234,5")

    def test_procurar_fontes(self):
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "А-HA.Videografia", "sub"))
        for n in ("03 The sun always shines on TV 1985.avi", "outra coisa.avi", "sub/The Sun Always Shines On T.V..VOB",
                  "sun always shines.mp3"):
            open(os.path.join(d, "А-HA.Videografia", n), "wb").close()
        os.makedirs(os.path.join(d, "a-ha The Sun Always Shines DVD", "VIDEO_TS"))
        achados = core.procurar_fontes([d], "sun always shines tv")
        nomes = sorted(os.path.basename(a["caminho"]) for a in achados)
        self.assertEqual(nomes, ["03 The sun always shines on TV 1985.avi", "The Sun Always Shines On T.V..VOB"])
        achados = core.procurar_fontes([d], "sun always shines")
        self.assertTrue(any(a["tipo"] == "dvd" for a in achados))


class TestLeitura(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = core.achar_ferramentas()

    def test_sondar_e_assinatura_x264(self):
        fo = core.sondar(self.f, midia.gerar("boa.mkv"))
        self.assertEqual(fo.video.codec, "h264")
        self.assertEqual((fo.video.largura, fo.video.altura), (640, 480))
        self.assertAlmostEqual(fo.duracao, midia.DUR, delta=0.1)
        self.assertTrue(any("x264" in a and "CRF 12" in a for a in fo.assinaturas), fo.assinaturas)

    def test_busca_exata_no_mpeg_ps(self):
        """No MPEG-PS a busca do FFmpeg as vezes cai depois do ponto: a leitura tem de devolver o quadro certo."""
        fo = core.sondar(self.f, midia.gerar("longa.mpg"))
        ref = core.sondar(self.f, midia.gerar("longa.mkv"))
        for t in (5.0, 21.36, 27.0, 33.52):
            q, ts = core.ler_quadros(self.f, fo, t, 1)
            q2, ts2 = core.ler_quadros(self.f, ref, t, 1)
            self.assertAlmostEqual(ts[0], t, delta=0.021)
            self.assertAlmostEqual(ts2[0], t, delta=0.021)
            c = np.corrcoef(q[0].ravel().astype(float), q2[0].ravel().astype(float))[0, 1]
            self.assertGreater(c, 0.95, "t=%s" % t)

    def test_area_ativa_com_barras(self):
        c = midia.caminho("barras.mkv")
        if not os.path.exists(c):
            midia._ff(["-i", midia.gerar("mestre.mkv"), "-vf", "scale=560:420,pad=720:576:80:78:black",
                       "-c:v", "libx264", "-crf", "16", c])
        fo = core.sondar(self.f, c)
        x0, y0, x1, y1 = core.area_ativa(self.f, fo, 0, fo.duracao, n=8)
        self.assertLessEqual(abs(x0 - 80), 2)
        self.assertLessEqual(abs(y0 - 78), 2)
        self.assertLessEqual(abs(x1 - 640), 2)
        self.assertLessEqual(abs(y1 - 498), 2)

    def test_amostrar_um_a_cada_meio_segundo(self):
        fo = core.sondar(self.f, midia.gerar("boa.mkv"))
        q, ts = core.amostrar(self.f, fo, 0, fo.duracao, 0.5, vf=core.cadeia(escala=(32, 24)), tamanho=(32, 24))
        self.assertEqual(q.shape[1:], (24, 32))
        # a 25 qps nao ha quadro em 0,5 s: o espacamento alterna 0,48/0,52, com media exata de 0,5
        self.assertAlmostEqual((ts[-1] - ts[0]) / (len(ts) - 1), 0.5, delta=0.005)
        self.assertLessEqual(max(np.diff(ts)), 0.52 + 1e-6)
        self.assertGreaterEqual(len(ts), int(midia.DUR / 0.5) - 1)

    def test_pacotes_bitrate(self):
        fo = core.sondar(self.f, midia.gerar("blocos.mpg"))
        pk = core.pacotes_video(self.f, fo, 0, fo.duracao)
        total = os.path.getsize(fo.caminho) * 8 / fo.duracao
        self.assertAlmostEqual(pk["bitrate"] / total, 1.0, delta=0.12)
        self.assertAlmostEqual(pk["gop"], 12 / 25.0, delta=0.05)


if __name__ == "__main__":
    unittest.main()
