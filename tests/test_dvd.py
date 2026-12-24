# -*- coding: utf-8 -*-
import os
import tempfile
import unittest

import EternalQuality_core as core
import EternalQuality_dvd as dvd
from tests import midia


class TestIFO(unittest.TestCase):
    def test_bcd(self):
        t, fps = dvd.tempo_bcd(bytes([0x00, 0x04, 0x37, 0x40 | 0x04]))    # 0:04:37 + 4 quadros a 25 qps
        self.assertAlmostEqual(t, 277.16)
        self.assertEqual(fps, 25.0)
        t, fps = dvd.tempo_bcd(bytes([0x01, 0x00, 0x00, 0xC0 | 0x15]))   # 1:00:00 + 15 quadros a 29,97
        self.assertAlmostEqual(t, 3600 + 15 / (30000 / 1001.0))

    def test_faixas_entre_vobs(self):
        d = tempfile.mkdtemp()
        vobs = []
        for k, tam in enumerate((10 * dvd.SETOR, 10 * dvd.SETOR, 5 * dvd.SETOR)):
            c = os.path.join(d, "VTS_01_%d.VOB" % (k + 1))
            with open(c, "wb") as f:
                f.write(bytes([k]) * tam)
            vobs.append((c, tam))
        t = dvd.Titulo(numero=1, vts=1, ttn=1, pasta=d, duracao=1, fps=25, capitulos=[], celulas=[], vobs=vobs)
        fx = t.faixas_bytes(8, 21)
        self.assertEqual([(os.path.basename(a), b, c) for a, b, c in fx],
                         [("VTS_01_1.VOB", 8 * 2048, 10 * 2048), ("VTS_01_2.VOB", 0, 10 * 2048),
                          ("VTS_01_3.VOB", 0, 2 * 2048)])
        self.assertTrue(dvd.url_subfile(fx).startswith("concat:subfile,,start,16384,end,20480,,:"))
        with self.assertRaises(dvd.ErroDVD):
            t.faixas_bytes(20, 40)

    @unittest.skipUnless(midia.tem_dvdauthor(), "dvdauthor não instalado")
    def test_dvd_de_verdade(self):
        f = core.achar_ferramentas()
        disco = midia.gerar_dvd()
        ts = dvd.ler_titulos(disco)
        self.assertEqual(len(ts), 1)
        t = ts[0]
        self.assertEqual((t.padrao, t.aspecto, len(t.capitulos)), ("PAL", "4:3", 3))
        self.assertAlmostEqual(t.capitulos[1].inicio, 20.0, delta=0.1)
        self.assertAlmostEqual(t.capitulos[1].duracao, midia.DUR, delta=0.1)
        fo = core.sondar(f, os.path.join(disco, "VIDEO_TS"))
        self.assertEqual(fo.tipo, "dvd")
        self.assertEqual(len(fo.capitulos), 3)
        # leitura pelos setores: o quadro no meio do capitulo 2 e o do clipe
        q, ts_ = core.ler_quadros(f, fo, 26.0, 1)
        self.assertAlmostEqual(ts_[0], 26.0, delta=0.05)
        # tambem aceita o IFO e um VOB do titulo
        fo2 = core.sondar(f, os.path.join(disco, "VIDEO_TS", "VTS_01_0.IFO"))
        self.assertEqual(fo2.tipo, "dvd")


class TestIFOReal(unittest.TestCase):
    """IFO de verdade (a-ha Video Collection DVD1), se estiver na pasta tests/dados."""
    PASTA = os.path.join(os.path.dirname(__file__), "dados", "aha_dvd1")

    @unittest.skipUnless(os.path.isfile(os.path.join(os.path.dirname(__file__), "dados", "aha_dvd1",
                                                     "VTS_01_0.IFO")), "IFO real ausente")
    def test_capitulo_3_the_sun_always_shines(self):
        d = tempfile.mkdtemp()
        vt = os.path.join(d, "VIDEO_TS")
        os.makedirs(vt)
        import shutil
        for n in ("VIDEO_TS.IFO", "VTS_01_0.IFO"):
            shutil.copy(os.path.join(self.PASTA, n), vt)
        for k, tam in enumerate((1073565696, 1073565696, 1073565696, 462002176)):
            with open(os.path.join(vt, "VTS_01_%d.VOB" % (k + 1)), "wb") as f:
                f.truncate(tam)
        t = dvd.ler_titulos(d)[0]
        self.assertEqual(len(t.capitulos), 19)
        c3 = t.capitulos[2]
        self.assertAlmostEqual(c3.inicio, 429.16, delta=0.05)
        self.assertAlmostEqual(c3.duracao, 277.24, delta=0.05)
        self.assertEqual(dvd.setores_do_trecho(t, c3.inicio, c3.fim), [(162253, 272412)])


if __name__ == "__main__":
    unittest.main()
