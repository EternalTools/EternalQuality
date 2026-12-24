# -*- coding: utf-8 -*-
"""1.3: bordas do clipe no quadro exato e gravacao so do clipe (compilacao de teste, arquivo e DVD)."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("ETERNALQUALITY_DADOS", tempfile.mkdtemp(prefix="eq_dados_"))

import EternalQuality_bordas as bd          # noqa: E402
import EternalQuality_core as core          # noqa: E402
import EternalQuality_dvd as dvd            # noqa: E402
import EternalQuality_exportar as exp       # noqa: E402
from tests import compilacao               # noqa: E402

FERR = core.achar_ferramentas()
W, H = 720, 576


def quadros(ferr, caminho, entrada=()):
    """Todos os quadros decodificados (yuv420p crus)."""
    x = subprocess.run([ferr.ffmpeg, "-v", "error"] + list(entrada) + ["-i", caminho, "-map", "0:v", "-f", "rawvideo",
                                                                      "-pix_fmt", "yuv420p", "pipe:1"],
                       capture_output=True).stdout
    n = W * H * 3 // 2
    return [x[i * n:(i + 1) * n] for i in range(len(x) // n)]


def psnr(a, b):
    a = np.frombuffer(a, np.uint8).astype(np.float64)
    b = np.frombuffer(b, np.uint8).astype(np.float64)
    m = ((a - b) ** 2).mean()
    return 99.0 if m == 0 else 10 * np.log10(255 ** 2 / m)


class TestBordas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.mkdtemp(prefix="eq_bordas_")
        cls.vob = compilacao.gerar(FERR.ffmpeg, os.path.join(cls.pasta, "comp.vob"))
        cls.f = core.sondar(FERR, cls.vob)
        cls.orig = quadros(FERR, cls.vob)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def preparar(self, a, b, fonte=None):
        r = bd.preparar(FERR, SimpleNamespace(fonte=fonte or self.f, trecho=(a, b)), self.pasta)
        self.addCleanup(r.peca.apagar)
        return r

    def bordas_q(self, r):
        return r.indice(r.inicio.t), r.indice(r.fim.t)

    def test_preto_e_silencio(self):
        r = self.preparar(9.0, 17.6)               # estimativa grosseira (a comparacao erra uns decimos)
        self.assertEqual(self.bordas_q(r), compilacao.BORDAS["clipe2"])
        self.assertEqual(r.inicio.confianca, "alta")
        self.assertEqual(r.fim.confianca, "alta")
        self.assertFalse(r.precisa_perguntar())
        self.assertIn("tela preta e silêncio", r.inicio.motivo)

    def test_introducao_sobre_o_preto_e_corte_seco(self):
        r = self.preparar(17.9, 26.4)
        self.assertEqual(self.bordas_q(r), compilacao.BORDAS["clipe3"])
        self.assertIn("a música começa", r.inicio.motivo)          # nao corta o comeco da musica
        self.assertEqual(r.fim.confianca, "baixa")                  # corte seco com o som continuando: pergunta
        self.assertTrue(r.precisa_perguntar())
        tipos = [c.tipo for c in r.fim.candidatos]
        self.assertIn("corte", tipos)

    def test_fim_do_arquivo(self):
        r = self.preparar(25.8, 34.0)
        self.assertEqual(self.bordas_q(r), compilacao.BORDAS["clipe4"])
        self.assertEqual(r.fim.confianca, "alta")
        self.assertEqual(r.fim.candidatos[0].tipo, "arquivo")

    def test_estimativa_longe(self):
        # a comparacao errou 4 s para cada lado: o par de bordas certo ainda ganha (duracao e preto + silencio)
        r = self.preparar(13.0, 21.5)
        self.assertEqual(self.bordas_q(r), compilacao.BORDAS["clipe2"])

    def conferir_saida(self, saida, i0, i1, min_db=40.0):
        novo = quadros(FERR, saida)
        self.assertEqual(len(novo), i1 - i0 + 1)
        ps = [psnr(novo[k], self.orig[i0 + k]) for k in range(len(novo))]
        self.assertGreaterEqual(min(ps), min_db)
        # nada dos vizinhos: o 1o e o ultimo nao sao o quadro de antes/depois
        self.assertLess(psnr(novo[0], self.orig[i0 - 1]), min(ps[0], 99) if ps[0] < 99 else 98)
        return ps

    def test_gravar_so_o_clipe(self):
        r = self.preparar(9.0, 17.6)
        saida = os.path.join(self.pasta, "clipe2.mkv")
        out = exp.exportar_recorte(FERR, r, saida, "exato")
        ps = self.conferir_saida(saida, *compilacao.BORDAS["clipe2"])
        self.assertGreater(sum(1 for x in ps if x == 99.0), 180)     # quase tudo byte a byte
        self.assertEqual(out["quadros"], 199)
        self.assertLessEqual(out["recodificados"], 14)                 # so ate o quadro-chave mais perto
        self.assertTrue(any("idênticos" in l for l in out["linhas"]))
        # o som vai junto e dura o mesmo que a imagem
        d = subprocess.run([FERR.ffprobe, "-v", "error", "-select_streams", "a", "-show_entries",
                            "packet=pts_time,duration_time", "-of", "csv=p=0", saida], capture_output=True,
                           text=True).stdout.split()
        a0 = float(d[0].split(",")[0])
        a1 = float(d[-1].split(",")[0]) + float(d[-1].split(",")[1])
        self.assertAlmostEqual(a1 - a0, 199 / 25, delta=0.07)

    def test_sem_recodificar(self):
        r = self.preparar(9.0, 17.6)
        saida = os.path.join(self.pasta, "clipe2-copia.mkv")
        out = exp.exportar_recorte(FERR, r, saida, "copia")
        self.assertEqual(out["recodificados"], 0)
        n = len(quadros(FERR, saida))
        self.assertGreaterEqual(n, 199)
        self.assertLessEqual(n, 199 + 2 * 14)

    def test_quadro_escolhido_a_mao(self):
        r = self.preparar(17.9, 26.4)
        r.fim.t = float(r.quadros_t[r.indice(r.fim.t) - 5])          # a pessoa tirou 5 quadros do fim
        r.fim.manual = True
        self.assertFalse(r.fim.perguntar())
        saida = os.path.join(self.pasta, "clipe3.mkv")
        exp.exportar_recorte(FERR, r, saida, "exato")
        self.assertEqual(len(quadros(FERR, saida)), 649 - 5 - 435 + 1)

    def test_dvd_com_celula_no_meio_do_clipe(self):
        """O caso do a-ha: a celula do DVD termina NO MEIO do clipe 2. A 1.2 copiava as celulas inteiras (os clipes
        vizinhos vinham junto); a 1.3 grava so o clipe."""
        pasta = os.path.join(self.pasta, "DVD", "VIDEO_TS")
        os.makedirs(pasta, exist_ok=True)
        vob = os.path.join(pasta, "VTS_01_1.VOB")
        if not os.path.exists(vob):
            shutil.copy(self.vob, vob)
            open(os.path.join(pasta, "VIDEO_TS.IFO"), "wb").close()      # so para a pasta parecer um DVD
        tam = os.path.getsize(vob)
        setores = tam // dvd.SETOR
        arq = bd.ArquivoVirtual([(vob, 0, tam)])
        meio = bd.posicao_do_horario(arq, 13.5) // dvd.SETOR        # a celula 1 vai ate ~13 s (meio do clipe 2)
        arq.fechar()
        dur = 34.0
        c1 = dvd.Celula(n=1, inicio=0.0, duracao=13.0, setor0=0, setor1=meio - 1, stc=True)
        c2 = dvd.Celula(n=2, inicio=13.0, duracao=dur - 13.0, setor0=meio, setor1=setores - 1)
        tit = dvd.Titulo(numero=1, vts=1, ttn=1, pasta=pasta, duracao=dur, fps=25.0,
                         capitulos=[dvd.Capitulo(1, 0.0, 13.0, [1]), dvd.Capitulo(2, 13.0, dur - 13.0, [2])],
                         celulas=[c1, c2], vobs=[(vob, tam)], padrao="PAL", aspecto="4:3")
        velho = dvd.ler_titulos
        dvd.ler_titulos = lambda caminho: [tit]
        try:
            f = core.sondar(FERR, pasta)
        finally:
            dvd.ler_titulos = velho
        self.assertEqual(f.tipo, "dvd")
        # a 1.2: celulas inteiras que tocam o trecho = as duas = o arquivo todo
        self.assertEqual(len(dvd.celulas_do_trecho(tit, 9.2, 17.2)), 2)
        r = self.preparar(9.0 - 0.53, 17.6 - 0.53, fonte=f)        # tempo do titulo (comeca no 1o quadro)
        self.assertTrue(r.peca.temporario)
        self.assertLess(os.path.getsize(r.peca.caminho), tam)
        saida = os.path.join(self.pasta, "clipe2-dvd.mkv")
        out = exp.exportar_recorte(FERR, r, saida, "exato")
        self.conferir_saida(saida, *compilacao.BORDAS["clipe2"])
        self.assertIn("título 1 do DVD", out["linhas"][0])

    def test_relogio_dos_pacotes(self):
        arq = bd.ArquivoVirtual([(self.vob, 0, os.path.getsize(self.vob))])
        try:
            ultimo = 0.0
            for alvo in (2.0, 10.0, 20.0, 30.0):
                pos = bd.posicao_do_horario(arq, alvo)
                self.assertEqual(pos % 2048, 0)
                p, scr = bd.scr_em(arq, pos)
                self.assertLessEqual(scr, alvo)
                self.assertGreater(scr, alvo - 1.0)
                self.assertGreater(pos, ultimo)
                ultimo = pos
        finally:
            arq.fechar()


class TestDVDUmaCelulaPorClipe(unittest.TestCase):
    """
    1.4.1: o caso do a-ha 2010 (D:\\A-HA 2010): cada clipe e uma celula do DVD com o relogio recomecando (descontinuidade
    de horario) e a estimativa do clipe e a celula inteira. Com a margem de 12 s, as pontas da peca caiam nas celulas
    vizinhas, a 1.4 escolhia entre ELAS (pegava o clipe seguinte) e o FFmpeg recebia "-t" negativo:
    "O FFmpeg não conseguiu ler os quadros da borda: -t value must be non-negative".
    """
    CLIPES = [("testsrc2=s=720x576:r=25", 440), ("smptehdbars=s=720x576:r=25,drawbox=x='mod(t*90,600)':y=200:w=100:"
                                                  "h=160:c=yellow:t=fill", 660),
              ("mandelbrot=s=720x576:r=25:maxiter=60", 880)]
    N = 750         # 30 s por clipe: a estimativa fica mais de 12 s fora da peca errada (como no disco de verdade)
    AUDIO = ["-c:a", "ac3", "-b:a", "192k"]

    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.mkdtemp(prefix="eq_dvd_celulas_")
        dvdp = os.path.join(cls.pasta, "DVD", "VIDEO_TS")
        os.makedirs(dvdp)
        cls.vobs = []
        for i, (src, f) in enumerate(cls.CLIPES):
            arq = os.path.join(cls.pasta, "c%d.vob" % i)
            subprocess.run([FERR.ffmpeg, "-hide_banner", "-v", "error", "-y", "-f", "lavfi", "-i",
                            src + ",trim=end_frame=%d,setpts=N/FRAME_RATE/TB,format=yuv420p" % cls.N,
                            "-f", "lavfi", "-i", "sine=f=%d:r=48000:d=%f" % (f, cls.N / 25),
                            "-vf", "setfield=tff,setsar=16/15", "-c:v", "mpeg2video", "-b:v", "6M", "-maxrate", "9M",
                            "-bufsize", "1835k", "-g", "12", "-bf", "2", "-flags", "+ilme+ildct", "-aspect", "4:3",
                            "-ac", "2", *cls.AUDIO, "-f", "vob", arq], check=True)
            cls.vobs.append(arq)
        vob = os.path.join(dvdp, "VTS_01_1.VOB")
        celulas, setor, t = [], 0, 0.0
        with open(vob, "wb") as fo:
            for i, arq in enumerate(cls.vobs):
                with open(arq, "rb") as fi:
                    d = fi.read()
                assert len(d) % dvd.SETOR == 0
                fo.write(d)
                n = len(d) // dvd.SETOR
                celulas.append(dvd.Celula(n=i + 1, inicio=t, duracao=cls.N / 25, setor0=setor, setor1=setor + n - 1,
                                          stc=True))
                setor += n
                t += cls.N / 25
        open(os.path.join(dvdp, "VIDEO_TS.IFO"), "wb").close()
        cls.tit = dvd.Titulo(numero=1, vts=1, ttn=1, pasta=dvdp, duracao=t, fps=25.0,
                             capitulos=[dvd.Capitulo(i + 1, c.inicio, c.duracao, [i + 1]) for i, c in enumerate(celulas)],
                             celulas=celulas, vobs=[(vob, os.path.getsize(vob))], padrao="PAL", aspecto="4:3")
        velho = dvd.ler_titulos
        dvd.ler_titulos = lambda caminho: [cls.tit]
        try:
            cls.f = core.sondar(FERR, dvdp)
        finally:
            dvd.ler_titulos = velho

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def test_pedaco_do_clipe(self):
        # as pontas com margem caem nas celulas 1 e 3; o clipe e a celula 2
        self.assertEqual(len(self.f.pedacos), 3)
        d = self.N / 25
        p = bd.pedaco_do_clipe(self.f.pedacos, d, 2 * d)
        self.assertAlmostEqual(p.t0, d)
        self.assertAlmostEqual(p.t1, 2 * d)
        # estimativa um pouco para o lado: ainda a celula com mais do clipe
        self.assertAlmostEqual(bd.pedaco_do_clipe(self.f.pedacos, d + 1.5, 2 * d + 1.0).t0, d)

    def test_gravar_a_celula_do_meio(self):
        d = self.N / 25
        r = bd.preparar(FERR, SimpleNamespace(fonte=self.f, trecho=(d, 2 * d)), self.pasta)
        self.addCleanup(r.peca.apagar)
        self.assertEqual(r.peca.limites, (True, True))
        self.assertEqual(r.indice(r.inicio.t), 0)
        self.assertEqual(r.indice(r.fim.t), self.N - 1)
        self.assertIn("célula", r.inicio.motivo)
        saida = os.path.join(self.pasta, "clipe-do-meio.mkv")
        out = exp.exportar_recorte(FERR, r, saida, "exato")
        self.assertEqual(out["quadros"], self.N)
        novo = quadros(FERR, saida)
        orig = quadros(FERR, self.vobs[1])
        self.assertEqual(len(novo), len(orig))
        ps = [psnr(a, b) for a, b in zip(novo, orig)]
        self.assertGreaterEqual(min(ps), 40.0)
        self.assertGreater(sum(1 for x in ps if x == 99.0), self.N - 20)       # so as pontas recodificadas
        # nada do clipe seguinte nem do anterior
        seguinte = quadros(FERR, self.vobs[2])
        self.assertLess(psnr(novo[-1], seguinte[0]), 20.0)


class TestDVDComLPCM(TestDVDUmaCelulaPorClipe):
    """
    1.4.1: o mesmo DVD, com o som em LPCM (pcm_dvd), como o a-ha 2010. A 1.4 parava em "O FFmpeg não conseguiu
    separar o som (faixa 1): No wav codec tag found for codec pcm_dvd" (o Matroska nao guarda pcm_dvd).
    O som vai como PCM comum: as mesmas amostras do disco, bit a bit, nos dois modos.
    """
    AUDIO = ["-c:a", "pcm_dvd"]

    def amostras(self, caminho, extra=()):
        return subprocess.run([FERR.ffmpeg, "-v", "error"] + list(extra) + ["-i", caminho, "-map", "0:a",
                               "-f", "s16le", "pipe:1"], capture_output=True).stdout

    PCM = "pcm_s16le"

    def conferir_som(self, saida):
        """O som do arquivo novo e PCM comum com as MESMAS amostras do VOB do clipe 2 (decodificado do comeco)."""
        x = subprocess.run([FERR.ffprobe, "-v", "error", "-select_streams", "a", "-show_entries",
                            "stream=codec_name", "-of", "csv=p=0", saida], capture_output=True, text=True).stdout
        self.assertEqual(x.strip().strip(","), self.PCM)
        a = self.amostras(saida)
        orig = self.amostras(self.vobs[1])
        self.assertGreater(len(a), 48000 * 20)
        meio = a[len(a) // 2:len(a) // 2 + 48000 * 4 * 4]          # 4 s do meio, iguaizinhos no original
        self.assertTrue(meio in orig, "o som não tem as mesmas amostras do disco")

    def test_gravar_a_celula_do_meio(self):
        super().test_gravar_a_celula_do_meio()
        self.conferir_som(os.path.join(self.pasta, "clipe-do-meio.mkv"))

    def test_so_copia(self):
        d = self.N / 25
        r = bd.preparar(FERR, SimpleNamespace(fonte=self.f, trecho=(d, 2 * d)), self.pasta)
        self.addCleanup(r.peca.apagar)
        saida = os.path.join(self.pasta, "clipe-do-meio-copia.mkv")
        out = exp.exportar_recorte(FERR, r, saida, "copia")
        self.assertEqual(out["recodificados"], 0)
        self.conferir_som(saida)
        self.assertTrue(any("idênticos" in l or "amostras" in l for l in out["linhas"]), out["linhas"])

    def test_motor_do_eternalcut(self):
        """
        O corte comum do motor do EternalCut (core.cortar, o que o EternalCut usa) num .m2ts com LPCM de Blu-ray
        (pcm_bluray), 16 e 24 bits: MKV com o som em PCM comum, conferido pacote a pacote pelas amostras.
        """
        import EternalCut_core as ecc
        from fractions import Fraction
        fe = bd.ferr_ec(FERR)
        for fmt, pcm, conv in (("s16", "pcm_s16le", "s16le"), ("s32", "pcm_s24le", "s32le")):
            m2ts = os.path.join(self.pasta, "bd_%s.m2ts" % fmt)
            subprocess.run([FERR.ffmpeg, "-v", "error", "-y", "-f", "lavfi", "-i",
                            "testsrc2=s=720x480:r=30000/1001:d=14", "-f", "lavfi", "-i",
                            "sine=f=440:r=48000:d=14", "-c:v", "mpeg2video", "-b:v", "8M", "-g", "15", "-bf", "2",
                            "-c:a", "pcm_bluray", "-sample_fmt", fmt, "-f", "mpegts", "-mpegts_m2ts_mode", "1", m2ts],
                           check=True)
            filme = ecc.sondar(m2ts, fe)
            self.assertEqual(ecc.pcm_para_mkv(filme.audios[0]), pcm)
            saida = os.path.join(self.pasta, "bd_%s.mkv" % fmt)
            r = ecc.cortar(fe, filme, Fraction(4), Fraction(10), saida, "anterior")
            self.assertTrue(any("mesmas amostras" in l or "same samples" in l for l in r.linhas), r.linhas)
            novo = ecc.sondar(saida, fe)
            self.assertEqual(novo.audios[0].codec, pcm)

            def am(c):
                return subprocess.run([FERR.ffmpeg, "-v", "error", "-i", c, "-map", "0:a", "-c:a", "pcm_s32le",
                                       "-f", "s32le", "pipe:1"], capture_output=True).stdout
            a, o = am(saida), am(m2ts)
            self.assertTrue(a[len(a) // 3:len(a) // 3 + 48000 * 4 * 2] in o, "amostras diferentes")


class TestDVDComLPCM24Mono(TestDVDComLPCM):
    """
    LPCM de 24 bits mono: os blocos de amostras ficam divididos entre os pacotes e o FFmpeg so decodifica certo
    comecando do inicio do fluxo. A peca comeca no meio da celula: o som tem de ser desembalado da celula original
    (Fonte.pedaco), senao vira ruido - e a conferencia nao veria (compararia a peca com ela mesma).
    """
    AUDIO = ["-c:a", "pcm_dvd", "-sample_fmt", "s32", "-ac", "1"]
    PCM = "pcm_s24le"

    def amostras(self, caminho, extra=()):
        return subprocess.run([FERR.ffmpeg, "-v", "error"] + list(extra) + ["-i", caminho, "-map", "0:a",
                               "-c:a", "pcm_s32le", "-f", "s32le", "pipe:1"], capture_output=True).stdout

    def test_motor_do_eternalcut(self):
        pass                                     # (ja coberto em TestDVDComLPCM)


class TestLPCMNoMeioDaCelula(unittest.TestCase):
    """
    O caso perigoso do LPCM de 24 bits: a celula do DVD tem varios clipes e a peca comeca NO MEIO dela. Decodificado
    do comeco da peca, o som vira ruido (o FFmpeg perde o passo dos blocos de amostras). Tem de sair igual ao disco
    decodificado do comeco.
    """

    @classmethod
    def setUpClass(cls):
        cls.pasta = tempfile.mkdtemp(prefix="eq_lpcm_meio_")
        dvdp = os.path.join(cls.pasta, "DVD", "VIDEO_TS")
        os.makedirs(dvdp)
        cls.vob = compilacao.gerar(FERR.ffmpeg, os.path.join(dvdp, "VTS_01_1.VOB"),
                                   audio=("-c:a", "pcm_dvd", "-sample_fmt", "s32"), canais="mono")
        open(os.path.join(dvdp, "VIDEO_TS.IFO"), "wb").close()
        tam = os.path.getsize(cls.vob)
        dur = 34.0
        cel = dvd.Celula(n=1, inicio=0.0, duracao=dur, setor0=0, setor1=tam // dvd.SETOR - 1, stc=True)
        tit = dvd.Titulo(numero=1, vts=1, ttn=1, pasta=dvdp, duracao=dur, fps=25.0,
                         capitulos=[dvd.Capitulo(1, 0.0, dur, [1])], celulas=[cel], vobs=[(cls.vob, tam)],
                         padrao="PAL", aspecto="4:3")
        velho = dvd.ler_titulos
        dvd.ler_titulos = lambda caminho: [tit]
        try:
            cls.f = core.sondar(FERR, dvdp)
        finally:
            dvd.ler_titulos = velho

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def amostras(self, caminho, extra=()):
        return subprocess.run([FERR.ffmpeg, "-v", "error"] + list(extra) + ["-i", caminho, "-map", "0:a",
                               "-c:a", "pcm_s32le", "-f", "s32le", "pipe:1"], capture_output=True).stdout

    def test_clipe3_som_igual_ao_disco(self):
        r = bd.preparar(FERR, SimpleNamespace(fonte=self.f, trecho=(17.9 - 0.53, 26.4 - 0.53)), self.pasta)
        self.addCleanup(r.peca.apagar)
        self.assertTrue(r.peca.temporario)
        # a peca comeca no meio do fluxo: decodificada do comeco dela, o som ja nao bate com o disco (o problema)
        orig = self.amostras(self.vob)
        peca = self.amostras(r.peca.caminho)
        bloco = peca[len(peca) // 2:len(peca) // 2 + 48000 * 4]
        self.assertFalse(bloco in orig, "(o teste precisa de uma peca desalinhada)")
        for modo in ("exato", "copia"):
            saida = os.path.join(self.pasta, "clipe3-%s.mkv" % modo)
            exp.exportar_recorte(FERR, r, saida, modo)
            a = self.amostras(saida)
            self.assertGreater(len(a), 48000 * 4 * 5)
            self.assertTrue(a[len(a) // 2:len(a) // 2 + 48000 * 4] in orig, "%s: o som virou ruído" % modo)


class TestJanelasDasBordas(unittest.TestCase):
    """As janelas do recorte (offscreen)."""

    @classmethod
    def setUpClass(cls):
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
        from PySide6 import QtWidgets
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        cls.pasta = tempfile.mkdtemp(prefix="eq_bordas_gui_")
        cls.vob = compilacao.gerar(FERR.ffmpeg, os.path.join(cls.pasta, "comp.vob"))
        cls.f = core.sondar(FERR, cls.vob)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.pasta, ignore_errors=True)

    def test_dialogos(self):
        import EternalQuality_gui as gui
        r = bd.preparar(FERR, SimpleNamespace(fonte=self.f, trecho=(17.9, 26.4)), self.pasta)
        self.addCleanup(r.peca.apagar)
        d = gui.DialogoRecorte(FERR, r)
        d.show()
        self.app.processEvents()
        self.assertIn("215 quadros", d.titulo.toolTip())
        self.assertEqual(d.modo(), "exato")
        q = gui.DialogoQuadros(FERR, r, "fim", True, d)
        q.show()
        self.app.processEvents()
        self.assertEqual(len(q.quadros), 24)
        q._clicou(0)
        t = q.tempo()
        self.assertLess(t, r.fim.t)
        q._ir(q.centro + 24)
        self.assertEqual(len(q.quadros), 24)
        q.close()
        d.close()
        q.deleteLater()
        d.deleteLater()
        self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
