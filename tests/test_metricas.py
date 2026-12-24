# -*- coding: utf-8 -*-
import unittest

import numpy as np

import EternalQuality_core as core
import EternalQuality_metricas as met
from tests import midia


def quadros(f, nome, ts):
    fo = core.sondar(f, midia.gerar(nome))
    return fo, [core.ler_quadros(f, fo, t, 1, tempos=False)[0][0] for t in ts]


class TestMetricas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = core.achar_ferramentas()
        cls.ts = [1.0, 3.5, 6.0, 8.5, 11.0]

    def _blocos(self, nome):
        fo, qs = quadros(self.f, nome, self.ts)
        area = (0, 0, fo.video.largura, fo.video.altura)
        pc = sum(met.perfis_blocos(q, area)[0] for q in qs)
        return met.nota_blocos(pc)

    def test_blocos(self):
        boa, ruim = self._blocos("boa.mkv"), self._blocos("blocos.mpg")
        self.assertLess(boa, 0.2)
        self.assertGreater(ruim, 0.3)
        self.assertGreater(ruim, 2.5 * boa)

    def test_bloco_mediana_ignora_borda_na_grade(self):
        p = np.ones(400)
        p[[39, 79, 119]] = 50.0          # tres bordas fortes que caem na grade (um logo)
        self.assertLess(met.nota_blocos(p), 0.05)

    def test_registro_subpixel(self):
        fo, qs = quadros(self.f, "boa.mkv", [2.0, 5.0, 8.0])
        W, H = 640, 480
        g0 = (1.0, 0.0, 1.0, 0.0)
        refs = [met.reamostrar(*met._pad(q), g0, W, H) for q in qs]
        verdade = (0.985, 3.4, 1.012, -2.7)
        # a "fonte" e a mesma imagem vista com outra escala/posicao
        srcs = []
        for r in refs:
            inv = (1 / verdade[0], -verdade[1] / verdade[0], 1 / verdade[2], -verdade[3] / verdade[2])
            srcs.append(met._pad(met.reamostrar(*met._pad(r), inv, W, H)))
        g, c = met.registrar(refs, srcs, g0, W, H)
        self.assertAlmostEqual(g[0], verdade[0], delta=0.002)
        self.assertAlmostEqual(g[1], verdade[1], delta=0.3)
        self.assertAlmostEqual(g[3], verdade[3], delta=0.3)
        self.assertGreater(c, 0.9)

    def test_cadencia_repetidos_e_mesclas(self):
        rng = np.random.default_rng(1)
        base = [rng.integers(0, 255, (60, 80)).astype(np.uint8) for _ in range(30)]
        # 25 -> 30 qps repetindo 1 de cada 5
        rep = []
        for i, q in enumerate(base):
            rep.append(q)
            if i % 5 == 4:
                rep.append(q)
        r = met.analisar_cadencia(np.stack(rep), 30.0)
        self.assertAlmostEqual(r["repetidos"], 6 / 35.0, delta=0.03)
        # mescla: cada 2º quadro e a media dos vizinhos
        mes = []
        for i in range(0, len(base) - 1):
            mes.append(base[i])
            mes.append(((base[i].astype(np.float32) + base[i + 1]) / 2).astype(np.uint8))
        r = met.analisar_cadencia(np.stack(mes), 50.0)
        self.assertGreater(r["mesclados"], 0.35)
        r = met.analisar_cadencia(np.stack(base), 25.0)
        self.assertLess(r["mesclados"], 0.05)

    def test_padrao_herdado_de_ampliacao(self):
        # degrau a cada 15 px (blocos 8x8 de um SD ampliado 1,875x), fora da grade 8
        p = np.ones(1900)
        p[np.arange(7, 1900, 15)] += 1.0
        h = met.padrao_herdado(p)
        self.assertIsNotNone(h)
        self.assertAlmostEqual(h[0], 15.0, delta=0.3)
        self.assertIsNone(met.padrao_herdado(np.ones(1900) + 0.01 * np.random.default_rng(2).random(1900)))


if __name__ == "__main__":
    unittest.main()
