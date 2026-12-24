# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_bordas.py - onde o clipe COMECA e TERMINA, no quadro exato (1.3).

Na 1.2, o clipe saia de um DVD copiando celulas inteiras do disco: quando o clipe encostava em duas celulas, vinha
junto o comeco do clipe seguinte (no a-ha: 8 min 56 s em vez de ~4 min). Agora:

  1. PECA DE TRABALHO: um pedaco pequeno (o clipe +-12 s), copiado sem perda:
       * DVD: pelos setores, achando o horario pelo relogio (SCR) que todo pacote de 2048 bytes do VOB traz - sem
         ler o disco inteiro e sem depender das celulas;
       * MPEG-PS grande (.vob/.mpg): o mesmo, por bytes;
       * MKV/MP4/TS longos (lives): o motor do EternalCut copia o trecho (pacotes, sem recodificar).
  2. LEITURA: a leitura de quadros e som do EternalCut (EternalCut_anuncios.ler_arquivo: brilho, diferenca entre
     quadros, som de 10 em 10 ms, lista de pacotes) + uma assinatura de cada quadro nas janelas das bordas (a mesma
     ideia da sincronia pela imagem do EternalFanEdit: 48x27 em cinza, sem a media, normalizada).
  3. CANDIDATOS a cada borda:
       * tela preta com silencio entre os clipes (o mais comum em DVDs de clipes) - o clipe comeca no 1o quadro com
         imagem depois dela (o fade-in entra inteiro) e termina no ultimo antes dela;
       * so tela preta (sem silencio), corte seco de imagem (com ou sem queda do som);
       * a marca de capitulo do DVD/MKV (sozinha vale pouco: nao e raro ela estar uns quadros fora);
       * o mesmo quadro de uma copia de referencia que e so o clipe (quando a comparacao tem uma).
     O SOM manda tambem: se a musica comeca sobre a tela preta (introducao) ou continua depois da imagem acabar, a
     borda vai ate onde o som vai - nunca se corta o comeco ou o fim da musica nem a voz.
  4. CERTEZA: alta (tela preta + silencio, perto da marca/estimativa, sem rival), media ou baixa. Na baixa o
     programa PERGUNTA, mostrando os quadros (a janela mostra os quadros de qualquer jeito antes de gravar).

O corte em si (EternalQuality_exportar.exportar_recorte) usa a emenda do EternalCut: tudo entre os quadros-chave e
copiado byte a byte; so os quadros do comeco ate o 1o quadro-chave (e os B do fim que dependem do clipe seguinte) sao
recodificados, no MPEG-2 no quantizador 1 (~50 dB, o mais perto de sem perda que o MPEG-2 chega).
"""
from __future__ import annotations

import math
import os
import shutil
import tempfile
from dataclasses import dataclass, field

import numpy as np

import EternalQuality_core as core
import EternalCut_core as ec
import EternalCut_anuncios as eca
from EternalQuality_idioma import _t

MARGEM_PECA = 12.0         # s de folga em volta do clipe na peca de trabalho
JANELA = 10.0              # s em volta de cada borda estimada onde os candidatos sao procurados
JANELA_MARCA = 25.0        # s: uma marca de capitulo ate aqui da estimativa estica a janela ate ela
SILENCIO_DB = -50.0
LADO_SIG = (96, 54)        # leitura das janelas (a assinatura e 48x27, media de 2x2)
LIMIAR_CORTE = 15.0        # salto de brilho medio (0-255) entre quadros para contar como corte de cena
PECA_ARQUIVO_MIN = 1.5e9   # MPEG-PS acima disso vira peca de trabalho (abaixo, le o arquivo direto)
PECA_DURACAO_MIN = 15 * 60  # MKV/MP4/TS acima disso: peca pelo EternalCut


class ErroBordas(core.ErroQualidade):
    pass


# ----------------------------------------------------------------- dados
@dataclass
class Candidato:
    t: float                    # horario (na peca) do quadro: 1o do clipe (inicio) ou ultimo do clipe (fim)
    tipo: str                   # preto_silencio | preto | corte | capitulo | referencia | estimativa
    nota: float = 0.0
    motivo: str = ""


@dataclass
class Borda:
    lado: str                   # "inicio" | "fim"
    t: float                    # quadro escolhido (1o do clipe / ultimo do clipe), horario na peca
    confianca: str = "baixa"    # alta | media | baixa
    motivo: str = ""
    candidatos: list = field(default_factory=list)
    manual: bool = False        # escolhido pela pessoa

    def perguntar(self):
        return self.confianca == "baixa" and not self.manual


@dataclass
class Peca:
    caminho: str                # arquivo lido (a peca temporaria ou o proprio arquivo)
    temporario: bool
    filme: object               # EternalCut_core.Filme
    an: object = None           # EternalCut_anuncios.Analise
    desloc: float = 0.0         # horario na peca = horario na fonte + desloc
    descricao: str = ""
    # 1.4.1: a peca comeca (termina) numa descontinuidade de horario do DVD (celula com o relogio recomecando):
    # ali e o comeco (fim) da gravacao, como o comeco/fim de um arquivo
    limites: tuple = (False, False)

    def da_fonte(self, t):
        return t + self.desloc

    def na_fonte(self, t):
        return t - self.desloc

    def apagar(self):
        if self.temporario:
            try:
                os.remove(self.caminho)
            except OSError:
                pass


@dataclass
class Recorte:
    """O clipe achado numa fonte: a peca de trabalho e as duas bordas."""
    fonte: object
    peca: Peca
    inicio: Borda
    fim: Borda
    fps: float
    avisos: list = field(default_factory=list)

    @property
    def quadros_t(self):
        return self.peca.an.quadros_t

    def indice(self, t):
        q = self.quadros_t
        i = int(np.searchsorted(q, t - 0.5 / self.fps))
        return max(0, min(len(q) - 1, i))

    def S(self):
        """Horario (na peca) do 1o quadro do clipe."""
        return float(self.quadros_t[self.indice(self.inicio.t)])

    def E(self):
        """Horario (na peca) do 1o quadro DEPOIS do clipe (fim exclusivo)."""
        return float(self.quadros_t[self.indice(self.fim.t)]) + 1.0 / self.fps

    def n_quadros(self):
        return self.indice(self.fim.t) - self.indice(self.inicio.t) + 1

    def duracao(self):
        return self.n_quadros() / self.fps

    def precisa_perguntar(self):
        return self.inicio.perguntar() or self.fim.perguntar()


# ----------------------------------------------------------------- ferramentas do EternalCut
def ferr_ec(ferr):
    return ec.Ferramentas(ffmpeg=ferr.ffmpeg, ffprobe=ferr.ffprobe)


_PASSTHROUGH = {}


def passthrough(ferr):
    """["-fps_mode", "passthrough"] (FFmpeg 5.1+) ou ["-vsync", "passthrough"] (mais velhos)."""
    if ferr.ffmpeg not in _PASSTHROUGH:
        try:
            v = ec.versao_ffmpeg(ferr_ec(ferr))
            import re as _re
            m = _re.search(r"(\d+)\.(\d+)", v or "")
            novo = (not m) or (int(m.group(1)), int(m.group(2))) >= (5, 1)
        except Exception:
            novo = True
        _PASSTHROUGH[ferr.ffmpeg] = ["-fps_mode", "passthrough"] if novo else ["-vsync", "passthrough"]
    return list(_PASSTHROUGH[ferr.ffmpeg])


# ----------------------------------------------------------------- relogio dos pacotes (SCR)
class ArquivoVirtual:
    """Varios pedacos de arquivos [(caminho, ini, fim)] lidos como um arquivo so (os VOB de um titulo de DVD)."""

    def __init__(self, faixas):
        self.faixas = list(faixas)
        self.tamanho = sum(b - a for _, a, b in self.faixas)
        self._abertos = {}

    def ler(self, pos, n):
        out, base = [], 0
        for c, a, b in self.faixas:
            tam = b - a
            if pos < base + tam and pos + n > base:
                ini = max(pos, base) - base
                fim = min(pos + n, base + tam) - base
                fh = self._abertos.get(c)
                if fh is None:
                    fh = self._abertos[c] = open(c, "rb")
                fh.seek(a + ini)
                out.append(fh.read(fim - ini))
            base += tam
        return b"".join(out)

    def sub_faixas(self, ini, fim):
        """Bytes virtuais [ini, fim) -> [(caminho, a, b)] nos arquivos de verdade."""
        out, base = [], 0
        for c, a, b in self.faixas:
            tam = b - a
            x0, x1 = max(ini, base), min(fim, base + tam)
            if x0 < x1:
                out.append((c, a + x0 - base, a + x1 - base))
            base += tam
        return out

    def fechar(self):
        for fh in self._abertos.values():
            try:
                fh.close()
            except OSError:
                pass
        self._abertos = {}


def _scr(d, j):
    """SCR (s) do cabecalho de pacote MPEG-2 (00 00 01 BA) que comeca em d[j]; None se nao for MPEG-2."""
    if j + 10 > len(d) or (d[j + 4] >> 6) != 1:
        return None
    b = d[j + 4:j + 10]
    base = (((b[0] >> 3) & 7) << 30) | ((b[0] & 3) << 28) | (b[1] << 20) | (((b[2] >> 3) & 0x1F) << 15) | \
        ((b[2] & 3) << 13) | (b[3] << 5) | (b[4] >> 3)
    return base / 90000.0


def scr_em(arq, pos, busca=1 << 16):
    """(posicao, SCR) do 1o cabecalho de pacote em `pos` ou depois (ate `busca` bytes). None se nao achar."""
    d = arq.ler(pos, busca)
    j = 0
    while True:
        j = d.find(b"\x00\x00\x01\xba", j)
        if j < 0:
            return None
        s = _scr(d, j)
        if s is not None:
            return pos + j, s
        j += 4


def posicao_do_horario(arq, alvo, lo=0, hi=None, passo=2048):
    """
    Posicao (multipla de `passo`) do ultimo pacote com SCR <= alvo, por busca binaria (o SCR cresce dentro de um
    trecho sem descontinuidade de horario). Le poucos KB por passo: acha um ponto num VOB de 1 GB em ~20 leituras.
    """
    hi = arq.tamanho if hi is None else hi
    a, b = lo // passo, max(lo // passo, (hi - 1) // passo)
    r0 = scr_em(arq, a * passo)
    if r0 is None or r0[1] > alvo:
        return a * passo
    while b - a > 1:
        m = (a + b) // 2
        r = scr_em(arq, m * passo)
        if r is None or r[1] > alvo:
            b = m
        else:
            a = m
    return a * passo


# ----------------------------------------------------------------- peca de trabalho
def _eh_mpegps(fonte):
    fmt = (fonte.formato or "").lower()
    ext = os.path.splitext(fonte.caminho)[1].lower()
    return any(x in fmt for x in ("mpeg", "vob")) and "ts" not in fmt.split(",") or ext in (".vob", ".mpg", ".mpeg")


def pedaco_do_clipe(pedacos, a, b):
    """
    O pedaco (trecho continuo, sem descontinuidade de horario) onde esta o clipe [a, b]: o que tem mais do clipe.
    Num DVD de clipes em que cada clipe e uma celula com o relogio recomecando (a-ha 2010), a estimativa e a celula
    inteira; com a margem, as pontas caem nas celulas vizinhas - ate a 1.4 o programa escolhia entre essas duas
    (e pegava o clipe seguinte). Sem sobreposicao (estimativa num buraco), o mais perto.
    """
    def dentro(p):
        return min(b, p.t1) - max(a, p.t0)
    melhor = max(pedacos, key=dentro)
    if dentro(melhor) > 0:
        return melhor
    return min(pedacos, key=lambda p: min(abs(a - p.t1), abs(b - p.t0), abs(a - p.t0)))


def preparar_peca(ferr, fonte, a, b, pasta, msg=None, prog=None, cancelar=None):
    """
    A peca de trabalho com o trecho [a, b] da fonte (horarios da fonte) + MARGEM_PECA de cada lado, sem perda.
    Devolve Peca (com o Filme do EternalCut, ainda sem a leitura).
    """
    msg = msg or (lambda *_: None)
    fe = ferr_ec(ferr)
    os.makedirs(pasta, exist_ok=True)
    a0, b0 = max(0.0, a - MARGEM_PECA), min(fonte.duracao, b + MARGEM_PECA)
    if fonte.tipo == "dvd":
        ped = pedaco_do_clipe(fonte.pedacos, a, b)
        limites = (a0 < ped.t0 - 1e-6, b0 > ped.t1 + 1e-6)
        a0, b0 = max(a0, ped.t0), min(b0, ped.t1)
        t = fonte.dvd_titulo
        faixas = []
        for t0, t1, fx in t.pedacos():
            if abs(t0 - ped.t0) < 1e-3:
                for s0, s1 in fx:
                    faixas += t.faixas_bytes(s0, s1)
        if not faixas:
            raise ErroBordas(_t("Não achei os setores do título %d do DVD para o trecho.") % t.numero)
        arq = ArquivoVirtual(faixas)
        try:
            pts = lambda x: ped.inicio_pts + (x - ped.t0)       # noqa: E731
            ini = posicao_do_horario(arq, pts(a0) - 1.0)
            fim = posicao_do_horario(arq, pts(b0) + 1.0) + 2048 * 64
            fim = min(arq.tamanho, max(fim, ini + 2048))
            partes = arq.sub_faixas(ini, fim)
        finally:
            arq.fechar()
        saida = os.path.join(pasta, ".eternalquality-peca-%s.VOB" % fonte.chave)
        msg(_t("Copiando um pedaço do DVD em volta do clipe (%s, sem perda)...") % core.tamanho_legivel(fim - ini))
        _copiar(partes, saida, cancelar, prog)
        filme = ec.sondar(saida, fe)
        # LPCM do DVD: o som e desembalado da celula original (comeca alinhado; mesmos horarios da peca), nao do
        # comeco da peca, que pode cair no meio de um bloco de amostras (ver EternalCut_anuncios.entrada_do_audio)
        filme.origem_audio = (list(ped.entrada), ped.url)
        return Peca(saida, True, filme, desloc=ped.inicio_pts - ped.t0,
                    descricao=_t("setores %d–%d do título %d") % (ini // 2048, fim // 2048, t.numero),
                    limites=limites)
    if _eh_mpegps(fonte):
        base = fonte.inicio_arquivo or 0.0
        if fonte.tamanho >= PECA_ARQUIVO_MIN:
            arq = ArquivoVirtual([(fonte.caminho, 0, os.path.getsize(fonte.caminho))])
            try:
                ini = posicao_do_horario(arq, base + a0 - 1.0, passo=1)
                fim = min(arq.tamanho, posicao_do_horario(arq, base + b0 + 1.0, passo=1) + (1 << 17))
                r = scr_em(arq, ini)
                ini = r[0] if r else ini
            finally:
                arq.fechar()
            saida = os.path.join(pasta, ".eternalquality-peca-%s%s" % (fonte.chave,
                                                                       os.path.splitext(fonte.caminho)[1] or ".mpg"))
            msg(_t("Copiando um pedaço do arquivo em volta do clipe (%s, sem perda)...") % core.tamanho_legivel(fim - ini))
            _copiar([(fonte.caminho, ini, fim)], saida, cancelar, prog)
            return Peca(saida, True, ec.sondar(saida, fe), desloc=base, descricao="bytes %d–%d" % (ini, fim))
        return Peca(fonte.caminho, False, ec.sondar(fonte.caminho, fe), desloc=base, descricao=_t("arquivo inteiro"))
    filme = ec.sondar(fonte.caminho, fe)
    base = fonte.inicio_arquivo or 0.0
    if fonte.duracao < PECA_DURACAO_MIN:
        return Peca(fonte.caminho, False, filme, desloc=base, descricao=_t("arquivo inteiro"))
    saida = os.path.join(pasta, ".eternalquality-peca-%s.mkv" % fonte.chave)
    msg(_t("Copiando o trecho do clipe pelo motor do EternalCut (sem recodificar)..."))
    try:
        r = ec.cortar(fe, filme, base + a0, base + b0, saida, modo="anterior", msg=msg, cancelar=cancelar,
                      conferir_imagem=False)
    except ec.Cancelado:
        raise core.Cancelado()
    except (ec.ErroCorte, ec.ErroConferencia) as e:
        raise ErroBordas(_t("O motor do EternalCut não conseguiu copiar o trecho:\n%s") % e)
    novo = ec.sondar(r.saida, fe)
    v0, _ = r.inicio_fim()
    p0 = novo.video.inicio if novo.video is not None and novo.video.inicio is not None else (novo.inicio or 0.0)
    # horario na peca = horario no arquivo - v0 + p0 = horario na fonte + base - v0 + p0
    return Peca(r.saida, True, novo, desloc=base - float(v0) + float(p0), descricao=_t("trecho copiado pelo EternalCut"))


def _copiar(faixas, saida, cancelar=None, prog=None):
    total = sum(b - a for _, a, b in faixas)
    feito = 0
    try:
        with open(saida + ".parcial", "wb") as fo:
            for arq, a, b in faixas:
                with open(arq, "rb") as fi:
                    fi.seek(a)
                    resta = b - a
                    while resta > 0:
                        if cancelar is not None and cancelar.is_set():
                            raise core.Cancelado()
                        blo = fi.read(min(8 << 20, resta))
                        if not blo:
                            raise ErroBordas(_t("O arquivo %s acabou antes do esperado.") % arq)
                        fo.write(blo)
                        resta -= len(blo)
                        feito += len(blo)
                        if prog:
                            prog(feito / max(1, total))
        os.replace(saida + ".parcial", saida)
    except BaseException:
        try:
            os.remove(saida + ".parcial")
        except OSError:
            pass
        raise


def ler_peca(ferr, peca, msg=None, prog=None, cancelar=None):
    """A leitura do EternalCut (quadros, som, pacotes) da peca inteira."""
    if msg:
        msg(_t("Lendo o pedaço quadro a quadro (imagem, som e pacotes)..."))
    try:
        an = eca.ler_arquivo(ferr_ec(ferr), peca.filme, None, prog, cancelar)
    except ec.Cancelado:
        raise core.Cancelado()
    except ec.ErroCorte as e:
        raise ErroBordas(str(e))
    # O som da leitura passa por aresample=...:first_pts=0 (core.AF_HORARIOS) com -copyts: a amostra 0 e o horario
    # ZERO do arquivo (o que vem antes do 1o pacote de audio e completado com silencio), nao o 1o pacote. O
    # ler_arquivo do EternalCut 1.6.1 marca t_audio = inicio do audio (~0,5 s a mais num VOB): aqui fica certo.
    an.t_audio = 0.0
    if len(an.quadros_t) < 10:
        raise ErroBordas(_t("O pedaço do clipe quase não tem quadros (%d).") % len(an.quadros_t))
    peca.an = an
    return an


# ----------------------------------------------------------------- janelas das bordas
@dataclass
class Janela:
    t: object           # horarios dos quadros
    media: object
    dp: object
    sig: object         # (n, 48*27) normalizadas (linhas zeradas nos quadros lisos)
    liso: object
    db: object          # som de cada quadro (dBFS)
    soando: object = None   # fracao do quadro (pontos de 10 ms) com som acima do limiar de silencio
    quadros_cinza: object = None   # (n, 48, 84) os quadros pequenos sem as bordas (para o teste de preto)


def _fps(an):
    try:
        return float(eca.fps_real(an, type("V", (), {"tb": an.tb})))
    except Exception:
        return float(an.fps or 25.0)


def ler_janela(ferr, filme, an, a, b, cancelar=None):
    """Quadros de [a, b] (horarios da peca) em 96x54 cinza, com o horario exato de cada um."""
    if b < a:
        a, b = b, a
    v = filme.video
    W, H = LADO_SIG
    fd = 1.0 / float(v.fps or 25)
    tmp = tempfile.mkdtemp(prefix="eq-janela-")
    try:
        arq_q = os.path.join(tmp, "q.txt")
        ini = filme.inicio or 0.0
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-copyts"]
        if v.codec in ("mpeg2video", "mpeg1video"):
            cmd += ["-lowres", "1"]
        pre = max(ini, a - 6.0)
        if pre > ini + 0.5:
            # com -copyts o -ss precisa do -seek_timestamp 1 para ser o horario do arquivo (sem ele conta do comeco
            # do arquivo: na peca de um DVD, que comeca em 416 s, pulava para depois do fim e nao vinha quadro)
            cmd += ["-seek_timestamp", "1"] + (["-noaccurate_seek"] if ec.busca_inexata(filme) else []) + \
                ["-ss", "%.6f" % pre]
        cmd += ["-t", "%.3f" % max(1.0, b - pre + 2.0), "-i", filme.caminho,
                "-filter_complex", "[0:%d]select='between(t,%.6f,%.6f)',scale=%d:%d:flags=area,format=gray,split[x][y]"
                % (v.idx, a - fd / 3, b + fd / 3, W, H),
                "-map", "[x]"] + passthrough(ferr) + ["-f", "rawvideo", "pipe:1",
                "-map", "[y]"] + passthrough(ferr) + ["-enc_time_base", "1/90000", "-f", "framecrc", arq_q]
        partes = []
        rc, err = ec.executar(cmd, partes.append, cancelar)
        if rc != 0:
            raise ErroBordas(_t("O FFmpeg não conseguiu ler os quadros da borda:\n%s") % (err or "")[-1500:])
        buf = b"".join(partes)
        n = len(buf) // (W * H)
        q = np.frombuffer(buf[:n * W * H], np.uint8).reshape(n, H, W)
        ts = np.array([x[1] for x in eca._ler_framecrc(arq_q)], np.float64) / 90000.0
        n = min(n, len(ts))
        q, ts = q[:n], ts[:n]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if n == 0:
        z = np.zeros(0, np.float32)
        return Janela(t=np.zeros(0), media=z, dp=z, sig=np.zeros((0, (W // 2) * (H // 2)), np.float32),
                      liso=np.zeros(0, bool), db=z, soando=z)
    c = q[:, 3:-3, 6:-6].astype(np.float32)
    media = c.mean(axis=(1, 2))
    dp = c.std(axis=(1, 2))
    s = q.astype(np.float32).reshape(n, H // 2, 2, W // 2, 2).mean(axis=(2, 4)).reshape(n, -1)
    s = s - s.mean(axis=1, keepdims=True)
    nrm = np.linalg.norm(s, axis=1, keepdims=True)
    liso = dp < 4.0
    sig = np.where(nrm > 1e-3, s / np.maximum(nrm, 1e-3), 0.0)
    sig[liso] = 0.0
    fd = 1.0 / _fps(an)
    db = db_dos_quadros(an, ts, fd)
    return Janela(t=ts, media=media, dp=dp, sig=sig, liso=liso, db=db,
                  soando=fracao_com_som(an, ts, fd, _limiar_silencio(db)), quadros_cinza=c.astype(np.uint8))


def fracao_com_som(an, ts, fd, limiar):
    """Fracao de cada quadro (pontos de 10 ms) com som acima do limiar (um quadro com o som comecando no ultimo
    milissegundo nao conta como quadro com som)."""
    out = np.zeros(len(ts), np.float32)
    if an.db is None or not len(an.db):
        return out
    for k, t in enumerate(ts):
        i0 = int(round((t - an.t_audio) / eca.PASSO_DB))
        i1 = int(round((t + fd - an.t_audio) / eca.PASSO_DB))
        i0, i1 = max(0, i0), min(len(an.db), max(i1, i0 + 1))
        if i0 < i1:
            out[k] = float((an.db[i0:i1] > limiar).mean())
    return out


def db_dos_quadros(an, ts, fd):
    """Nivel do som (dBFS) durante cada quadro (a media de energia dos pontos de 10 ms dentro dele)."""
    out = np.full(len(ts), -120.0, np.float32)
    if an.db is None or not len(an.db):
        return out
    e = 10 ** (an.db.astype(np.float64) / 10.0)
    for k, t in enumerate(ts):
        i0 = int(math.floor((t - an.t_audio) / eca.PASSO_DB))
        i1 = int(math.ceil((t + fd - an.t_audio) / eca.PASSO_DB))
        i0, i1 = max(0, i0), min(len(e), max(i1, i0 + 1))
        if i0 < i1:
            out[k] = 10 * math.log10(float(e[i0:i1].mean()) + 1e-12)
    return out


# ----------------------------------------------------------------- candidatos
def _preto(j):
    """
    Quadro preto: igual ao preto de verdade desta janela (o nivel e o chiado dos quadros mais escuros e lisos). Um
    fade comeca com quadros MUITO escuros mas com desenho (no a-ha, o "TAKE ON ME" aparecendo): eles ja sao do clipe.
    Por isso o limite e relativo ao preto medido, nao um "escuro" fixo.
    """
    if not len(j.media):
        return np.zeros(0, bool)
    escuros = (j.media <= np.percentile(j.media, 5) + 1.0)
    nivel = float(np.median(j.media[escuros]))
    chiado = float(np.median(j.dp[escuros]))
    if nivel > 30.0 or chiado > 8.0:          # a janela nao tem tela preta nenhuma
        return np.zeros(len(j.media), bool)
    preto = (j.media < nivel + 1.5) & (j.dp < chiado + 0.8)
    # e sem desenho: a diferenca para o preto medio (o texto/fade fraquinho aparece aqui antes de mexer na media)
    if preto.sum() >= 2:
        ref = j.quadros_cinza[preto].mean(axis=0) if getattr(j, "quadros_cinza", None) is not None else None
        if ref is not None:
            dif = np.abs(j.quadros_cinza.astype(np.float32) - ref).mean(axis=(1, 2))
            base = float(np.median(dif[preto]))
            preto &= dif < base + 0.6
    return preto


def _limiar_silencio(db):
    alto = db[db > -90]
    if not len(alto):
        return SILENCIO_DB
    return float(min(-42.0, max(SILENCIO_DB - 10, np.percentile(alto, 75) - 30.0)))


def _corridas(m):
    """[(i0, i1)] (i1 exclusivo) das corridas de True."""
    out, i = [], 0
    n = len(m)
    while i < n:
        if m[i]:
            k = i
            while k < n and m[k]:
                k += 1
            out.append((i, k))
            i = k
        else:
            i += 1
    return out


def _juntar_corridas(cs, m_quase, tol=2):
    """Junta corridas de preto separadas por ate `tol` quadros quase pretos (ruido de VHS/DVD no meio do preto)."""
    out = []
    for c in cs:
        if out and c[0] - out[-1][1] <= tol and all(m_quase[out[-1][1]:c[0]]):
            out[-1] = (out[-1][0], c[1])
        else:
            out.append(c)
    return out


def _cortes(j, an_dif, idx_an):
    """Cortes secos de imagem (indice do 1o quadro novo) pela diferenca do EternalCut + assinatura."""
    out = []
    d = an_dif
    n = len(j.t)
    for k in range(1, n):
        i = idx_an[k]
        if i < 0 or i >= len(d):
            continue
        viz = [d[x] for x in (i - 3, i - 2, i + 2, i + 3) if 0 <= x < len(d)]
        if d[i] > LIMIAR_CORTE and d[i] > 3.0 * (max(viz) if viz else 0.0) + 5.0:
            if not (j.liso[k] or j.liso[k - 1]):
                corr = float(j.sig[k] @ j.sig[k - 1])
                if corr > 0.6:
                    continue
            out.append(k)
    return out


def _texto_t(t):
    return core.fmt_quadro(t)


MIN_MUDO = 2               # quadros seguidos sem som dentro da tela preta para contar como "silencio entre clipes"
MIN_INTRO = 2              # quadros de som sobre a tela preta para a borda ir ate o som


def candidatos_borda(j, an, lado, marcas, ref=None, borda_arquivo=False):
    """
    Candidatos de uma borda na janela j (a nota ainda sem a distancia da estimativa: ver decidir_par).
    lado "inicio": horario do 1o quadro do clipe; "fim": do ultimo. marcas = horarios de capitulo na janela.
    """
    n = len(j.t)
    fd = 1.0 / _fps(an)
    preto = _preto(j)
    quase = preto | ((j.media < np.percentile(j.media, 3) + 6) & (j.dp < np.percentile(j.dp, 3) + 3))
    som = (j.soando if j.soando is not None else (j.db > _limiar_silencio(j.db)).astype(np.float32)) >= 0.5
    corridas = _juntar_corridas([c for c in _corridas(preto)], quase)
    cands = []
    for i0, i1 in corridas:
        if i1 - i0 < 2:
            continue
        mudos = [(x0 + i0, x1 + i0) for x0, x1 in _corridas(~som[i0:i1]) if x1 - x0 >= MIN_MUDO]
        tipo = "preto_silencio" if mudos else "preto"
        base = 1.0 if mudos else 0.5
        if i1 - i0 >= 5:
            base += 0.1
        dur_preto = core.fmt_duracao((i1 - i0) * fd)
        if lado == "inicio":
            if i1 >= n:
                continue
            k = i1                                       # 1o quadro com imagem depois do preto
            # o som do clipe ja tocando sobre o preto (introducao): depois do ultimo silencio do preto
            ini_som = mudos[-1][1] if mudos else i0
            intro = k - ini_som if all(som[ini_som:k]) else 0
            if intro >= MIN_INTRO:
                k = ini_som
                motivo = _t("depois de %s de tela preta%s; a música começa %s antes da imagem (entra junto)") % (
                    dur_preto, _t(" e silêncio") if mudos else "", core.fmt_duracao(intro * fd))
            else:
                motivo = _t("depois de %s de tela preta%s") % (dur_preto, _t(" e silêncio") if mudos else _t(" (sem silêncio)"))
        else:
            if i0 <= 0:
                continue
            k = i0 - 1                                   # ultimo quadro com imagem antes do preto
            fim_som = mudos[0][0] if mudos else i1
            cauda = fim_som - i0 if all(som[i0:fim_som]) else 0
            if cauda >= MIN_INTRO:
                k = fim_som - 1
                motivo = _t("antes de %s de tela preta%s; a música continua %s depois da imagem (entra junto)") % (
                    dur_preto, _t(" e silêncio") if mudos else "", core.fmt_duracao(cauda * fd))
            else:
                motivo = _t("antes de %s de tela preta%s") % (dur_preto, _t(" e silêncio") if mudos else _t(" (sem silêncio)"))
        cands.append(Candidato(float(j.t[k]), tipo, base, motivo))
    # cortes secos
    idx_an = np.searchsorted(an.quadros_t, j.t - fd / 3)
    for k in _cortes(j, an.dif, idx_an):
        if preto[k] or preto[k - 1]:
            continue                                     # borda de tela preta: ja contada acima
        queda = bool((~som[max(0, k - 6):k + 6]).sum() >= MIN_MUDO)
        salto = abs(float(np.median(j.db[max(0, k - 12):k])) - float(np.median(j.db[k:k + 12]))) if k > 2 else 0.0
        base = 0.45 + (0.25 if queda else 0.0) + (0.1 if salto > 6 else 0.0)
        t = float(j.t[k] if lado == "inicio" else j.t[k - 1])
        motivo = _t("corte seco de imagem") + (_t(" com o som parando") if queda else
                                           (_t(" e o som muda") if salto > 6 else _t(" (o som continua)")))
        cands.append(Candidato(t, "corte", base, motivo))
    # comeco/fim do proprio arquivo (o arquivo comeca/termina no clipe)
    if borda_arquivo:
        k = 0 if lado == "inicio" else n - 1
        if borda_arquivo == "celula":
            motivo = (_t("começo da célula do DVD (o relógio do disco recomeça aqui)") if lado == "inicio" else
                      _t("fim da célula do DVD (o relógio do disco recomeça depois)"))
        else:
            motivo = _t("começo do arquivo") if lado == "inicio" else _t("fim do arquivo")
        cands.append(Candidato(float(j.t[k]), "arquivo", 0.9, motivo))
    # referencia
    if ref is not None:
        r = casar_referencia(j, ref, lado)
        if r is not None:
            k, sem = r
            cands.append(Candidato(float(j.t[k]), "referencia", 1.25,
                                   _t("o mesmo quadro da cópia de referência (semelhança %.2f)") % sem))
    # marcas de capitulo: bonus para quem esta perto; sozinhas viram candidato fraco
    for m in marcas:
        km = int(np.argmin(np.abs(j.t - m)))
        if lado == "fim":
            km = max(0, km - 1)
        perto_m = False
        for c in cands:
            d = abs(c.t - j.t[km])
            if d <= 1.0:
                c.nota += 0.25
                c.motivo += _t("; bate com a marca de capítulo")
                perto_m = True
            elif d <= 3.0:
                c.nota += 0.1
        if not perto_m:
            cands.append(Candidato(float(j.t[km]), "capitulo", 0.3,
                                   _t("marca de capítulo do disco (sem tela preta nem corte perto)")))
    cands.sort(key=lambda c: -c.nota)
    unicos = []
    for c in cands:
        if all(abs(c.t - u.t) > fd / 2 for u in unicos):
            unicos.append(c)
    return unicos


def proximidade(t, est):
    """Bonus pela distancia da estimativa da comparacao (que costuma errar poucos segundos)."""
    return math.exp(-abs(t - est) / 3.0)


def decidir_par(c_ini, c_fim, est_a, est_b, fd):
    """
    Escolhe o PAR (comeco, fim): nota das duas bordas + perto das estimativas + duracao parecida com a estimada.
    Certeza de cada borda: quanto o melhor par ganha do melhor par com OUTRA escolha naquela borda.
    """
    est_dur = est_b - est_a
    ci = c_ini or [Candidato(est_a, "estimativa", 0.0, _t("estimativa da comparação"))]
    cf = c_fim or [Candidato(est_b, "estimativa", 0.0, _t("estimativa da comparação"))]

    def nota_par(a, b):
        if b.t <= a.t + 1.0:
            return None
        dur = b.t + fd - a.t
        erro = max(0.0, abs(dur - est_dur) - 1.0)
        return (a.nota + proximidade(a.t, est_a)) + (b.nota + proximidade(b.t, est_b)) - \
            0.6 * min(1.0, erro / max(3.0, 0.05 * est_dur))
    pares = [(nota_par(a, b), a, b) for a in ci for b in cf]
    pares = [x for x in pares if x[0] is not None]
    if not pares:
        a = max(ci, key=lambda c: c.nota + proximidade(c.t, est_a))
        return (Borda("inicio", a.t, "baixa", a.motivo, ci),
                Borda("fim", max(est_b, a.t + 2.0), "baixa", _t("não achei um fim depois do começo"), cf))
    pares.sort(key=lambda x: -x[0])
    melhor, a, b = pares[0]
    bordas = []
    for lado, esc, cs in (("inicio", a, ci), ("fim", b, cf)):
        outro = [x[0] for x in pares[1:] if abs((x[1] if lado == "inicio" else x[2]).t - esc.t) > 0.5]
        margem = melhor - (max(outro) if outro else melhor - 1.0)
        forte = esc.nota + proximidade(esc.t, est_a if lado == "inicio" else est_b)
        if esc.tipo == "referencia" or (forte >= 1.5 and margem >= 0.4 and esc.tipo in ("preto_silencio", "arquivo")):
            conf = "alta"
        elif forte >= 1.1 and margem >= 0.25:
            conf = "media"
        else:
            conf = "baixa"
        if esc.tipo == "estimativa" or (esc.tipo in ("corte", "capitulo", "preto") and esc.nota < 0.7):
            conf = "baixa"          # corte seco com o som continuando, so a marca, preto com som: a pessoa confere
        ordem = sorted(cs, key=lambda c: -(c.nota + proximidade(c.t, est_a if lado == "inicio" else est_b)))
        bordas.append(Borda(lado, esc.t, conf, esc.motivo, ordem))
    return bordas[0], bordas[1]


# ----------------------------------------------------------------- referencia (copia que e so o clipe)
@dataclass
class Referencia:
    sig_ini: object     # assinaturas dos primeiros quadros com imagem
    sig_fim: object     # dos ultimos


def referencia_de(ferr, caminho, cancelar=None, k=12):
    """Assinaturas do comeco e do fim de um arquivo que e so o clipe (tela preta das pontas fora)."""
    fe = ferr_ec(ferr)
    filme = ec.sondar(caminho, fe)
    if filme.video is None or not filme.duracao:
        return None
    ini = filme.inicio or 0.0

    class _An:
        db = np.zeros(0, np.float32)
        t_audio = 0.0
        quadros_t = np.zeros(0)
        tb = filme.video.tb
        fps = float(filme.video.fps or 25)
        pacotes = None
    a = ler_janela(ferr, filme, _An, ini, ini + min(8.0, filme.duracao / 3), cancelar)
    b = ler_janela(ferr, filme, _An, ini + max(0.0, filme.duracao - 8.0), ini + filme.duracao, cancelar)
    pa, pb = _preto(a), _preto(b)
    ia = [i for i in range(len(a.t)) if not pa[i] and not a.liso[i]]
    ib = [i for i in range(len(b.t)) if not pb[i] and not b.liso[i]]
    if len(ia) < k or len(ib) < k:
        return None
    return Referencia(sig_ini=a.sig[ia[:k]], sig_fim=b.sig[ib[-k:]])


def casar_referencia(j, ref, lado, minimo=0.9):
    """(indice, semelhanca) do quadro da janela que e o 1o (ou ultimo) quadro com imagem da referencia."""
    R = ref.sig_ini if lado == "inicio" else ref.sig_fim
    k = len(R)
    n = len(j.t)
    if n < k:
        return None
    melhor = (None, -1.0)
    for s in range(0, n - k + 1):
        v = float(np.mean(np.sum(j.sig[s:s + k] * R, axis=1)))
        if v > melhor[1]:
            melhor = (s, v)
    if melhor[0] is None or melhor[1] < minimo:
        return None
    return (melhor[0] if lado == "inicio" else melhor[0] + k - 1), melhor[1]


# ----------------------------------------------------------------- tudo
def achar_bordas(ferr, peca, est_a, est_b, marcas=(), ref=None, msg=None, cancelar=None, bordas_arquivo=(False, False)):
    """(Borda inicio, Borda fim) na peca. est_a/est_b e marcas: horarios na peca."""
    an = peca.an
    fd = 1.0 / _fps(an)
    q0, q1 = float(an.quadros_t[0]), float(an.quadros_t[-1])
    cs = []
    for lado, est, arq in (("inicio", est_a, bordas_arquivo[0]), ("fim", est_b, bordas_arquivo[1])):
        # a estimativa fora da peca (a peca parou numa descontinuidade do disco): procura na ponta da peca
        est = min(max(est, q0), q1)
        ms = [m for m in marcas if abs(m - est) <= JANELA_MARCA and q0 - fd <= m <= q1 + fd]
        a = max(q0, min([est - JANELA] + [m - 3.0 for m in ms]))
        b = min(q1, max([est + JANELA] + [m + 3.0 for m in ms]))
        if b - a < 2.0:
            a, b = max(q0, min(a, b - 2.0)), min(q1, max(b, a + 2.0))
        if msg:
            msg(_t("Procurando o %s do clipe entre %s e %s...") % (_t("começo") if lado == "inicio" else _t("fim"),
                                                               _texto_t(peca.na_fonte(a)), _texto_t(peca.na_fonte(b))))
        j = ler_janela(ferr, peca.filme, an, a, b, cancelar)
        if len(j.t) < 3:
            cs.append([])
            continue
        perto = abs(est - (q0 if lado == "inicio" else q1)) < 3.0
        cs.append(candidatos_borda(j, an, lado, ms, ref, (arq if isinstance(arq, str) else True) if arq and perto
                                   else False))
    return decidir_par(cs[0], cs[1], min(max(est_a, q0), q1), min(max(est_b, q0), q1), fd)


def preparar(ferr, p, pasta, ref_caminho=None, msg=None, prog=None, cancelar=None):
    """
    Tudo antes de gravar: peca de trabalho, leitura e as duas bordas da fonte p (Participante da comparacao, com
    p.trecho estimado). Devolve Recorte.
    """
    msg = msg or (lambda *_: None)
    f = p.fonte
    a, b = p.trecho
    etapa = (lambda x0, x1: (lambda x: prog(x0 + (x1 - x0) * x))) if prog else (lambda *_: None)
    peca = preparar_peca(ferr, f, a, b, pasta, msg, etapa(0.0, 0.35), cancelar)
    try:
        ler_peca(ferr, peca, msg, etapa(0.35, 0.8), cancelar)
        ref = None
        if ref_caminho:
            try:
                msg(_t("Lendo o começo e o fim da cópia de referência..."))
                ref = referencia_de(ferr, ref_caminho, cancelar)
            except (ErroBordas, ec.ErroCorte, OSError):
                ref = None
        marcas = []
        for c0, c1, _ in (f.capitulos or []):
            marcas += [peca.da_fonte(c0), peca.da_fonte(c1)]
        arq = ("celula" if peca.limites[0] else (not peca.temporario and a <= 3.0),
               "celula" if peca.limites[1] else (not peca.temporario and b >= f.duracao - 3.0))
        ini, fim = achar_bordas(ferr, peca, peca.da_fonte(a), peca.da_fonte(b), sorted(set(marcas)), ref, msg,
                                cancelar, arq)
        if prog:
            prog(1.0)
        r = Recorte(fonte=f, peca=peca, inicio=ini, fim=fim, fps=_fps(peca.an))
        v = peca.filme.video
        ok, motivo = eca.pode_juntar(peca.filme, peca.an)
        if not ok:
            r.avisos.append(motivo)
        if v is not None and v.codec not in eca.CODECS_EXATOS:
            r.avisos.append(_t("Vídeo %s: o corte no quadro exato não está disponível; o clipe sai do quadro-chave de "
                            "antes (sem recodificar).") % v.codec)
        return r
    except BaseException:
        peca.apagar()
        raise


# ----------------------------------------------------------------- imagens para a janela
def miniaturas(ferr, peca, i0, i1, largura=168, cancelar=None):
    """Quadros i0..i1 (indices da leitura, inclusive) em RGB (largura x altura na proporcao da tela), com horario."""
    an = peca.an
    q = an.quadros_t
    i0, i1 = max(0, i0), min(len(q) - 1, i1)
    filme = peca.filme
    v = filme.video
    dar = float(v.dar) if getattr(v, "dar", None) else (v.largura / max(1, v.altura))
    W = int(largura) // 2 * 2
    H = max(2, int(round(W / dar / 2)) * 2)
    fd = 1.0 / _fps(an)
    a, b = float(q[i0]), float(q[i1])
    tmp = tempfile.mkdtemp(prefix="eq-mini-")
    try:
        arq_q = os.path.join(tmp, "q.txt")
        ini = filme.inicio or 0.0
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-copyts"]
        pre = max(ini, a - 6.0)
        if pre > ini + 0.5:
            # com -copyts o -ss precisa do -seek_timestamp 1 para ser o horario do arquivo (sem ele conta do comeco
            # do arquivo: na peca de um DVD, que comeca em 416 s, pulava para depois do fim e nao vinha quadro)
            cmd += ["-seek_timestamp", "1"] + (["-noaccurate_seek"] if ec.busca_inexata(filme) else []) + \
                ["-ss", "%.6f" % pre]
        cmd += ["-t", "%.3f" % max(1.0, b - pre + 2.0), "-i", filme.caminho,
                "-filter_complex", "[0:%d]select='between(t,%.6f,%.6f)',scale=%d:%d:flags=bicubic,format=rgb24,"
                "split[x][y]" % (v.idx, a - fd / 3, b + fd / 3, W, H),
                "-map", "[x]"] + passthrough(ferr) + ["-f", "rawvideo", "pipe:1",
                "-map", "[y]"] + passthrough(ferr) + ["-enc_time_base", "1/90000", "-f", "framecrc", arq_q]
        partes = []
        rc, err = ec.executar(cmd, partes.append, cancelar)
        buf = b"".join(partes)
        n = len(buf) // (W * H * 3)
        ts = [x[1] / 90000.0 for x in eca._ler_framecrc(arq_q)][:n]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out = []
    for k, t in enumerate(ts):
        out.append((t, buf[k * W * H * 3:(k + 1) * W * H * 3]))
    return out, (W, H)


def nivel_som(peca, t):
    """dBFS do som durante o quadro que comeca em t."""
    return float(db_dos_quadros(peca.an, np.array([t]), 1.0 / _fps(peca.an))[0])


# ----------------------------------------------------------------- autoteste (com o FFmpeg instalado)
def autoteste(ferr, pasta=None):
    """
    Uma "compilacao" pequena como um DVD de clipes (MPEG-2 PAL entrelacado, GOP aberto com B, AC3, MPEG-PS): 4 s de
    clipe + 1 s de tela preta com silencio + 4 s de clipe. Acha as bordas do 2o clipe e grava SO ele no quadro exato,
    com a conferencia toda. Devolve um texto curto; erro = excecao. Pega mudanca de versao do FFmpeg antes de um DVD
    de 4 GB.
    """
    import EternalQuality_exportar as exp
    from types import SimpleNamespace
    tmp = tempfile.mkdtemp(prefix="eq-autoteste-bordas-", dir=pasta)
    try:
        arq = os.path.join(tmp, "comp.vob")
        filt = ("[0:v]trim=end_frame=100,setpts=N/FRAME_RATE/TB,fade=t=out:st=3.6:d=0.4[v0];"
                "[1:v]trim=end_frame=25,setpts=N/FRAME_RATE/TB[v1];"
                "[2:v]trim=end_frame=100,setpts=N/FRAME_RATE/TB,fade=t=in:st=0:d=0.32[v2];"
                "[3:a]atrim=end_sample=192000[a0];[4:a]atrim=end_sample=48000[a1];[5:a]atrim=end_sample=192000[a2];"
                "[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[vc][ac];[vc]format=yuv420p,setfield=tff,setsar=16/15[v];"
                "[ac]aformat=channel_layouts=stereo[a]")
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
               "-f", "lavfi", "-i", "testsrc2=s=720x576:r=25:d=5",
               "-f", "lavfi", "-i", "color=c=black:s=720x576:r=25:d=2",
               "-f", "lavfi", "-i", "testsrc=s=720x576:r=25:d=5",
               "-f", "lavfi", "-i", "sine=f=440:r=48000:d=5", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=2",
               "-f", "lavfi", "-i", "sine=f=660:r=48000:d=5",
               "-filter_complex", filt, "-map", "[v]", "-map", "[a]",
               "-c:v", "mpeg2video", "-b:v", "6M", "-maxrate", "9M", "-bufsize", "1835k", "-g", "12", "-bf", "2",
               "-sc_threshold", "1000000000", "-flags", "+ilme+ildct", "-aspect", "4:3",
               "-c:a", "ac3", "-b:a", "192k", "-f", "vob", arq]
        rc, err = ec.executar(cmd)
        if rc != 0:
            raise ErroBordas(_t("Não consegui gerar o vídeo de teste:\n%s") % (err or "")[-1500:])
        f = core.sondar(ferr, arq)
        r = preparar(ferr, SimpleNamespace(fonte=f, trecho=(4.6, 9.2)), tmp)
        try:
            i0, i1 = r.indice(r.inicio.t), r.indice(r.fim.t)
            # quadro 125 = 1o do 2o clipe (o 0 do fade e preto: o 1o com imagem e o 126); ultimo = 224
            if not (125 <= i0 <= 126) or i1 != 224:
                raise ErroBordas(_t("As bordas saíram erradas: quadros %d a %d (o certo é 126 a 224).") % (i0, i1))
            out = exp.exportar_recorte(ferr, r, os.path.join(tmp, "clipe.mkv"), "exato")
        finally:
            r.peca.apagar()
        return _t("clipe de %d quadros (%d recodificados) conferido") % (out["quadros"], out["recodificados"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
