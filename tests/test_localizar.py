# -*- coding: utf-8 -*-
import unittest

import EternalQuality_core as core
import EternalQuality_localizar as loc
from tests import midia


class TestLocalizar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = core.achar_ferramentas()
        cls.ref = core.sondar(cls.f, midia.gerar("boa.mkv"))
        cls.ar = core.area_ativa(cls.f, cls.ref, 0, cls.ref.duracao, n=6)

    def _loc(self, nome):
        alvo = core.sondar(self.f, midia.gerar(nome))
        aa = core.area_ativa(self.f, alvo, 0, alvo.duracao, n=6)
        return loc.localizar(self.f, self.ref, (0.0, self.ref.duracao), self.ar, alvo, aa), alvo

    def test_clipe_dentro_de_arquivo_longo_mkv(self):
        m, alvo = self._loc("longa.mkv")
        t0, t1 = m.trecho_alvo
        self.assertAlmostEqual(t0, 20.0, delta=0.045)      # ao quadro (40 ms)
        self.assertAlmostEqual(t1, 32.0, delta=0.1)
        self.assertAlmostEqual(m.a, 1.0, delta=0.002)
        self.assertGreater(m.cobertura, 0.9)
        self.assertFalse(m.outra_edicao)

    def test_clipe_dentro_de_mpeg_ps(self):
        m, alvo = self._loc("longa.mpg")
        self.assertAlmostEqual(m.trecho_alvo[0], 20.0, delta=0.045)

    def test_velocidade_pal(self):
        m, alvo = self._loc("pal.mkv")
        self.assertAlmostEqual(m.a, 24.0 / 25.0, delta=0.002)
        self.assertIn("PAL", m.velocidade)
        self.assertGreater(m.cobertura, 0.85)

    def test_outra_coisa_nao_bate(self):
        m, alvo = self._loc("outra_a.mkv")
        self.assertLess(m.cobertura, 0.3)


if __name__ == "__main__":
    unittest.main()
