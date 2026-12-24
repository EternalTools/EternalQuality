# SPDX-License-Identifier: MIT
# EternalCut - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalCut — tirar as propagandas de gravacoes de TV (1.2)
=========================================================

Um show (ou filme) gravado da TV vem com os intervalos comerciais no meio. Aqui o EternalCut:

  1. ACHA os intervalos, por sincronia (as tecnicas do EternalDub):
     * uma passada so pelo arquivo le, ao mesmo tempo, a imagem pequena (para achar os cortes de cena), o som
       (8 kHz, para achar os silencios) e a lista de pacotes do video;
     * os comerciais tem duracao padrao (15, 30, 45, 60 s, contados em quadros) e entre um e outro ha um corte de
       imagem com silencio: uma cadeia de cortes com essas distancias exatas e um intervalo (o show nao tem isso);
     * o mesmo comercial passa mais de uma vez: a "impressao digital" do som (pares de picos do espectrograma,
       como o Shazam) acha os trechos repetidos e confirma o intervalo;
     * um trecho sozinho entre dois cortes com silencio, bem mais claro que o resto, fica como "provavel";
     * a fronteira e afinada no CAMPO: TV entrelacada troca de imagem entre um campo e outro. Se o quadro tem um
       campo do show e outro do comercial, so o campo do show fica.
  2. GRAVA o show sem os intervalos, num MKV, com o video no quadro exato:
     * todo pacote de video entre um quadro-chave e outro e COPIADO byte a byte (nada recodificado);
     * so os quadros entre o comeco exato do show e o proximo quadro-chave (no maximo ~0,5 s em cada emenda) e os
       ate 2 quadros B do fim que dependem de um quadro do comercial sao recodificados (MPEG-2 na qualidade
       maxima, q 1, ~50 dB); no modo "sem recodificar" nada e recodificado e podem sobrar ate ~0,5 s de comercial;
     * o audio (AC3...) e copiado pacote por pacote, no lugar exato de cada trecho (mesmo deslocamento que o video);
  3. CONFERE: cada pacote copiado e identico ao do arquivo (MD5), os quadros copiados em volta de cada emenda
     decodificam identicos aos do arquivo, os recodificados ficam acima de 40 dB e no lugar certo, a linha do
     tempo do video e continua e cada pacote de audio esta no horario do arquivo menos o deslocamento do seu trecho.

O video MPEG-2 (DVD, gravador de DVD, TV digital japonesa) e o caso deste modulo.
"""
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field, asdict
from fractions import Fraction

import numpy as np

import EternalCut_core as core
from EternalQuality_idioma import VIRGULA, _t

VERSAO_ANUNCIOS = "1.6.1"

# ----------------------------------------------------------------- parametros da deteccao
SR = 8000                   # som da analise: mono 8 kHz
PASSO_DB = 0.01             # nivel do som a cada 10 ms
SILENCIO_DB = -50.0         # abaixo disto e silencio (dBFS)
LADO_IMG = (180, 120)       # imagem da analise (o MPEG-2 decodifica em 1/4 do tamanho com -lowres 2)
DURACOES_CM = (15.0, 30.0, 45.0, 60.0)   # duracoes padrao dos comerciais
TOL_GRADE = 0.25            # s: folga na distancia entre os cortes de uma cadeia
TOL_PAR = 0.07              # s: cadeia de um comercial so precisa ser bem mais exata
MIN_SIL = 12                # pontos de 10 ms em silencio perto do corte (0,12 s)
SIL_FORTE = 40              # 0,4 s: corte com silencio "forte"
LIMIAR_CORTE = 15.0         # salto minimo de brilho (0-255) entre quadros para contar como corte: num video com
                            # barras pretas dos lados e imagem suave (SD ampliado para 1080p) um comercial que comeca
                            # escuro dava so 23,8 (o limite era 25 e o 1o comercial do intervalo ficava de fora)
CODECS_EXATOS = {"mpeg2video", "mpeg1video", "h264"}   # onde o corte no quadro exato (recodificacao curta) e feito
# formato do video elementar (saida do FFmpeg na hora de gravar / entrada do FFmpeg que grava o MKV)
_ES_SAIDA = {"mpeg2video": "mpeg2video", "mpeg1video": "mpeg1video", "h264": "h264"}
_ES_ENTRADA = {"mpeg2video": "mpegvideo", "mpeg1video": "mpegvideo", "h264": "h264"}


SEM_PTS = -(1 << 62)         # pacote sem horario no arquivo (comum em MPEG-PS: o PTS e opcional)


class ErroAnuncios(core.ErroCorte):
    pass


# ----------------------------------------------------------------- dados
@dataclass
class Bloco:
    """Um intervalo comercial: de `ini` (1o quadro com propaganda) ate `fim` (1o quadro que ja e do show), em s."""
    ini: float
    fim: float
    certeza: str = "certo"          # "certo" | "provavel" | "duvida" | "manual"
    motivo: str = ""
    ativo: bool = True
    meio_ini: bool = False          # o 1o quadro tem um campo do show (o de cima) e o de baixo ja e propaganda
    meio_fim: bool = False          # o quadro `fim` tem o campo de cima ainda da propaganda
    alerta: str = ""                # o que a releitura da fronteira achou de estranho (vazio = confirmada)
    pecas: list = field(default_factory=list)   # horarios dos cortes entre os comerciais
    tipo: str = "propaganda"        # 1.6: "propaganda" | "fora" (noticiario, vinheta do canal, patrocinio: fora do show)
    sub: str = ""                   # 1.6: no "fora": "encerramento" | "patrocinio" | "noticiario" (TIPOS_FORA)

    def duracao(self):
        return self.fim - self.ini


@dataclass
class Analise:
    caminho: str
    duracao: float
    fps: float
    quadros_t: object = None        # inicio de cada quadro decodificado (s), ordem de exibicao
    lum: object = None              # brilho medio de cada quadro (0-255)
    dif: object = None              # diferenca para o quadro anterior
    dif_suave: object = None        # 1.6.1: a mesma diferenca em blocos de 4x4 (o chuvisco de VHS/TV some; o movimento fica)
    db: object = None               # nivel do som a cada 10 ms (dBFS)
    t_audio: float = 0.0            # horario da 1a amostra do som da analise
    pacotes: object = None          # (n, 5): dts, pts, dur, tamanho, chave (90 kHz / unidades do fluxo), ordem do arquivo
    tb: Fraction = Fraction(1, 90000)
    blocos: list = field(default_factory=list)
    repeticoes: list = field(default_factory=list)   # [(a, b, deslocamento)]
    cortes: list = field(default_factory=list)       # [(t, silencio)]

    def ativos(self):
        return [b for b in self.blocos if b.ativo]


# ----------------------------------------------------------------- passada unica pelo arquivo
def _texto_err(b):
    return b.decode("utf-8", "replace") if isinstance(b, bytes) else str(b)


def media_blocos(c, lado=4):
    """
    1.6.1: media de cada bloco lado x lado das imagens c (n, h, w). O chuvisco de uma gravacao de VHS/TV (que muda a
    cada quadro) se cancela na media; o movimento de verdade (gente, camera, luz) continua. Para "parado ou mexendo".
    """
    n, h, w = c.shape
    h, w = (h // lado) * lado, (w // lado) * lado
    return c[:, :h, :w].reshape(n, h // lado, lado, w // lado, lado).mean(axis=(2, 4))


def ler_arquivo(ferr, filme, msg=None, prog=None, cancelar=None):
    """
    Uma passada pelo arquivo (com -copyts: horarios do proprio arquivo):
      * imagem 180x120 cinza de cada quadro decodificado (-lowres 2 no MPEG-2: 4x mais rapido) -> brilho e diferenca;
      * o horario de cada quadro decodificado (framecrc da imagem pequena, base 1/90000);
      * a lista de pacotes do video (framecrc da copia: dts, pts, duracao, tamanho, chave), na ordem do arquivo;
      * o som em mono 8 kHz, pelos horarios (AF_HORARIOS): a amostra 0 e o horario do 1o pacote de audio.
    """
    v = filme.video
    if v is None:
        raise ErroAnuncios(_t("O arquivo não tem vídeo."))
    a = filme.audios[0] if filme.audios else None
    for f in filme.audios:
        if f.disposicao.get("default"):
            a = f
            break
    tmp = tempfile.mkdtemp(prefix="eternalcut-tv-")
    try:
        arq_q = os.path.join(tmp, "quadros.txt")
        arq_p = os.path.join(tmp, "pacotes.txt")
        arq_a = os.path.join(tmp, "audio.raw")
        W, H = LADO_IMG
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-copyts"]
        if v.codec in ("mpeg2video", "mpeg1video", "mjpeg"):
            cmd += ["-lowres", "2"]                  # decodifica em 1/4 do tamanho: 4x mais rapido
        elif v.codec in ("h264", "hevc"):
            cmd += ["-skip_loop_filter", "all"]      # so para a analise (brilho e cortes): bem mais rapido
        cmd += ["-i", filme.caminho,
                "-filter_complex", "[0:%d]scale=%d:%d:flags=area,format=gray,split[a][b]" % (v.idx, W, H),
                "-map", "[a]", "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1",
                "-map", "[b]", "-fps_mode", "passthrough", "-enc_time_base", "1/90000", "-f", "framecrc", arq_q,
                "-map", "0:%d" % v.idx, "-c", "copy"] + _bsf_es(v) + ["-f", "framecrc", arq_p]
        if a is not None:
            cmd += ["-map", "0:%d" % a.idx, "-af", core.AF_HORARIOS, "-ac", "1", "-ar", str(SR),
                    "-c:a", "pcm_s16le", "-f", "s16le", arq_a]
        tam = W * H
        x0, x1, y0, y1 = int(W * 0.06), int(W * 0.94), int(H * 0.06), int(H * 0.90)   # sem as bordas (ruido de VHS)
        lum, std, dif, dif_s = [], [], [], []
        estado = {"buf": b"", "ant": None, "ant_s": None, "n": 0, "ult": time.monotonic()}
        total = max(1, int((filme.duracao or 1) * float(v.fps or 30)))

        def ao_ler(dados):
            buf = estado["buf"] + dados
            n = len(buf) // tam
            if n:
                qs = np.frombuffer(buf[:n * tam], np.uint8).reshape(n, H, W)[:, y0:y1, x0:x1]
                estado["buf"] = buf[n * tam:]
                c = qs.astype(np.float32)
                lum.append(c.mean(axis=(1, 2)))
                std.append(c.std(axis=(1, 2)))
                peq = c[:, ::3, ::3]
                ant = estado["ant"] if estado["ant"] is not None else peq[:1]
                d = np.abs(np.diff(np.concatenate([ant, peq]), axis=0)).mean(axis=(1, 2))
                if estado["ant"] is None:
                    d[0] = 0.0
                dif.append(d)
                estado["ant"] = peq[-1:]
                blo = media_blocos(c)
                ant_s = estado["ant_s"] if estado["ant_s"] is not None else blo[:1]
                ds = np.abs(np.diff(np.concatenate([ant_s, blo]), axis=0)).mean(axis=(1, 2))
                if estado["ant_s"] is None:
                    ds[0] = 0.0
                dif_s.append(ds)
                estado["ant_s"] = blo[-1:]
                estado["n"] += n
                agora = time.monotonic()
                if prog and agora - estado["ult"] > 0.3:
                    estado["ult"] = agora
                    prog(min(0.99, estado["n"] / total))
            else:
                estado["buf"] = buf
        if msg:
            msg(_t("Lendo o arquivo inteiro (imagem pequena, som e lista de pacotes)..."))
        rc, err = core.executar(cmd, ao_ler, cancelar, bloco=1 << 20)
        if rc != 0:
            raise ErroAnuncios(_t("O FFmpeg não conseguiu ler o arquivo:\n%s") % err.strip()[-2000:])
        quadros = _ler_framecrc(arq_q)
        pacotes = _ler_framecrc(arq_p)
        an = Analise(caminho=filme.caminho, duracao=float(filme.duracao or 0), fps=float(v.fps or 29.97))
        lum = np.concatenate(lum) if lum else np.zeros(0)
        dif = np.concatenate(dif) if dif else np.zeros(0)
        dif_s = np.concatenate(dif_s) if dif_s else np.zeros(0)
        n = min(len(lum), len(quadros))
        an.quadros_t = np.array([q[1] for q in quadros[:n]], np.float64) / 90000.0
        an.lum, an.dif = lum[:n].astype(np.float32), dif[:n].astype(np.float32)
        an.dif_suave = dif_s[:n].astype(np.float32)
        an.tb = v.tb
        an.pacotes = np.array([(p[0], p[1], p[2], p[3], 1 if p[4] else 0) for p in pacotes], np.int64) \
            if pacotes else np.zeros((0, 5), np.int64)
        if len(an.pacotes) and (an.pacotes[:, 1] <= SEM_PTS).any():
            n_sem = int((an.pacotes[:, 1] <= SEM_PTS).sum())
            if msg:
                msg(_t("  %d quadros do vídeo não têm horário no arquivo (normal em MPEG-PS): lendo o tipo de cada "
                    "quadro para completar...") % n_sem)
            exib = _com_orfaos(an.pacotes, _tipos_exibidos(ferr, filme, cancelar))
            if not _completar_pts(an.pacotes, exib):
                raise ErroAnuncios(_t("Não consegui descobrir o horário de todos os quadros deste arquivo (%d sem "
                                   "horário). Tente remuxar antes para MKV (sem recodificar).") % n_sem)
        if a is not None and os.path.isfile(arq_a):
            x = np.fromfile(arq_a, "<i2").astype(np.float32) / 32768.0
            m = len(x) // 80
            e = np.sqrt(np.mean(x[:m * 80].reshape(-1, 80) ** 2, axis=1))
            an.db = (20 * np.log10(e + 1e-6)).astype(np.float32)
            an.t_audio = float(a.inicio or 0.0)
            an.audio8k = x
        else:
            an.db = np.zeros(0, np.float32)
            an.audio8k = np.zeros(0, np.float32)
        return an
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _bsf_es(v):
    """
    O video elementar (o que vai byte a byte para o arquivo novo) do H.264/HEVC e no formato Annex B, com os
    parametros (SPS/PPS) dentro do fluxo: a lista de pacotes da analise passa pelo mesmo filtro, para os tamanhos
    baterem com o fluxo lido na hora de gravar.
    """
    if v.codec == "h264":
        return ["-bsf:v", "h264_mp4toannexb"]
    if v.codec == "hevc":
        return ["-bsf:v", "hevc_mp4toannexb"]
    return []


def _tipos_exibidos(ferr, filme, cancelar=None):
    """[(pts, tipo)] de cada quadro decodificado, na ordem de exibicao (tipo 'I', 'P' ou 'B'), pelo showinfo."""
    v = filme.video
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "info", "-copyts"]
    if v.codec in ("mpeg2video", "mpeg1video"):
        cmd += ["-lowres", "2"]
    cmd += ["-i", filme.caminho, "-map", "0:%d" % v.idx, "-an", "-sn", "-dn", "-vf", "scale=16:16,showinfo",
            "-fps_mode", "passthrough", "-f", "null", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                         creationflags=core.CRIAR_SEM_JANELA)
    out = []
    rx = re.compile(rb"\bpts:\s*(-?\d+).*?\btype:([IPB?])")
    try:
        for linha in p.stderr:
            if cancelar is not None and cancelar.is_set():
                raise core.Cancelado()
            m = rx.search(linha)
            if m:
                out.append((int(m.group(1)), m.group(2).decode()))
    finally:
        if p.poll() is None:
            core.matar(p)
        p.wait()
        p.stderr.close()
    return out


def _com_orfaos(pacotes, exibidos):
    """
    O arquivo comeca num GOP aberto (a peca de trabalho, um trecho copiado do meio): os quadros B logo depois do 1o
    quadro-chave dependem de um quadro de antes do comeco e o decodificador os descarta. Eles tem horario no arquivo;
    voltam para a lista como B (antes do 1o quadro mostrado).
    """
    if not exibidos:
        return exibidos
    vistos = set(p for p, _ in exibidos)
    p0 = min(p for p, _ in exibidos)
    orfaos = [int(x[1]) for x in pacotes[:12] if x[1] > SEM_PTS and int(x[1]) not in vistos and int(x[1]) < p0]
    return sorted([(p, "B") for p in orfaos] + list(exibidos)) if orfaos else exibidos


def _completar_pts(pacotes, exibidos):
    """
    Completa o pts dos pacotes que vieram sem horario. As ancoras (I e P) aparecem na mesma ordem em que estao no
    arquivo, e os quadros B tambem: andando pelos pacotes, um pacote sem horario e o proximo quadro B se esse B
    aparece antes da ultima ancora ja lida; senao e a proxima ancora. Devolve False se algo nao bater.
    """
    anc = [p for p, t in exibidos if t in "IP"]
    bs = [p for p, t in exibidos if t == "B"]
    if len(anc) + len(bs) != len(pacotes):
        return False
    pa = pb = 0
    ultima = -(1 << 63)
    for i in range(len(pacotes)):
        p = int(pacotes[i, 1])
        if p > SEM_PTS:
            if pa < len(anc) and anc[pa] == p:
                pa += 1
                ultima = p
            elif pb < len(bs) and bs[pb] == p:
                pb += 1
            else:
                return False
        elif pb < len(bs) and bs[pb] < ultima:
            pacotes[i, 1] = bs[pb]
            pb += 1
        elif pa < len(anc):
            pacotes[i, 1] = anc[pa]
            ultima = anc[pa]
            pa += 1
        else:
            return False
    return pa == len(anc) and pb == len(bs)


def _ler_framecrc(caminho):
    """[(dts, pts, dur, tamanho, chave)] de um framecrc (horarios na base 1/90000 do arquivo)."""
    out = []
    with open(caminho, "r", encoding="utf-8", errors="replace") as f:
        for l in f:
            if l.startswith("#"):
                continue
            c = [x.strip() for x in l.split(",")]
            if len(c) < 6:
                continue
            try:
                dts = int(c[1]) if c[1] not in ("", "N/A") else SEM_PTS
                pts = int(c[2]) if c[2] not in ("", "N/A") else SEM_PTS
                out.append((max(dts, SEM_PTS), max(pts, SEM_PTS), int(c[3]), int(c[4]),
                            not any(x.startswith("F=") and int(x[2:], 16) & 1 == 0 for x in c[6:])))
            except ValueError:
                continue
    return out


# ----------------------------------------------------------------- som: silencio e repeticoes
def nivel(an, a, b):
    """Niveis (dB, 10 ms) de [a, b) s."""
    i0 = max(0, int(round((a - an.t_audio) / PASSO_DB)))
    i1 = max(i0, int(round((b - an.t_audio) / PASSO_DB)))
    return an.db[i0:i1]


def _maximo_vizinhos(S, r):
    """O maior valor no quadrado de (2r+1) x (2r+1) em volta de cada ponto (como maximum_filter, so com numpy)."""
    from numpy.lib.stride_tricks import sliding_window_view as janela
    out = np.empty_like(S)
    lado = np.pad(S, ((0, 0), (r, r)), mode="edge")
    for i in range(0, len(S), 8192):
        a, b = max(0, i - r), min(len(S), i + 8192 + r)
        bloco = janela(lado[a:b], 2 * r + 1, axis=1).max(axis=-1)
        bloco = np.pad(bloco, ((r, r), (0, 0)), mode="edge")
        m = janela(bloco, 2 * r + 1, axis=0).max(axis=-1)
        out[i:min(len(S), i + 8192)] = m[i - a:i - a + min(8192, len(S) - i)]
    return out


def repeticoes(an, min_s=6.0, cancelar=None):
    """
    Trechos de som que aparecem duas (ou mais) vezes no arquivo, a mais de 60 s de distancia: o mesmo comercial
    passando de novo. "Impressao digital" do som: picos do espectrograma (8 kHz, janelas de 64 ms) em pares, com o
    tempo entre eles (como o Shazam); um par igual em dois lugares vota no deslocamento entre eles. Devolve
    [(a, b, deslocamento)] em s (o trecho [a, b) aparece de novo em [a + d, b + d)).
    """
    x = getattr(an, "audio8k", None)
    if x is None or len(x) < SR * 120:
        return []
    N, H = 512, 256
    n = (len(x) - N) // H
    w = np.hanning(N).astype(np.float32)
    S = np.empty((n, 192), np.float32)
    for i in range(0, n, 16384):
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        j = min(n, i + 16384)
        idx = np.arange(N)[None, :] + H * np.arange(i, j)[:, None]
        S[i:j] = np.log(np.abs(np.fft.rfft(x[idx] * w, axis=1))[:, 8:200] + 1e-6)
    pk = (S == _maximo_vizinhos(S, 7)) & (S > np.percentile(S, 70))
    tt, ff = np.nonzero(pk)
    o = np.argsort(tt, kind="stable")
    tt, ff = tt[o], ff[o]
    hs, ts = [], []
    for i in range(len(tt)):
        c, j = 0, i + 1
        while j < len(tt) and tt[j] - tt[i] <= 32 and c < 4:
            dt = tt[j] - tt[i]
            if dt >= 1 and abs(int(ff[j]) - int(ff[i])) <= 40:
                hs.append((int(ff[i]) << 16) | ((int(ff[j]) - int(ff[i]) + 64) << 8) | int(dt))
                ts.append(int(tt[i]))
                c += 1
            j += 1
    if not hs:
        return []
    hs, ts = np.array(hs, np.int64), np.array(ts, np.int64)
    o = np.argsort(hs, kind="stable")
    hs, ts = hs[o], ts[o]
    cortes = np.nonzero(np.diff(hs))[0] + 1
    fps = SR / H
    longe = int(60 * fps)
    votos = {}
    for g in np.split(ts, cortes):
        if 2 <= len(g) <= 12:
            g = np.sort(g)
            for i in range(len(g)):
                for j in range(i + 1, len(g)):
                    d = int(g[j] - g[i])
                    if d > longe:
                        chave = (d // 2, int(g[i] / fps // 2))
                        votos[chave] = votos.get(chave, 0) + 1
    por_d = {}
    for (d, b), v in votos.items():
        if v >= 6:
            por_d.setdefault(d, []).append(b)
    res = []
    for d, bs in por_d.items():
        bs = sorted(bs)
        ini = ant = bs[0]
        for b in bs[1:] + [10 ** 9]:
            if b - ant > 2:
                if (ant - ini + 1) * 2 >= min_s:
                    res.append((ini * 2.0 + an.t_audio, ant * 2.0 + 2 + an.t_audio, d * 2 / fps))
                ini = b
            ant = b
    return sorted(res)


# ----------------------------------------------------------------- cortes e intervalos
def cortes_com_silencio(an):
    """
    Cortes de imagem (a diferenca para o quadro anterior salta, bem acima dos vizinhos) com silencio perto
    (de 0,7 s antes a 0,9 s depois): as fronteiras possiveis entre show e comercial, e entre um comercial e outro.
    """
    d = an.dif
    if len(d) < 10:
        return []
    # a troca pode cair entre os dois campos de um quadro: ai o salto aparece em 2 quadros seguidos (o misturado e
    # o seguinte). Por isso o vizinho de 1 quadro nao conta; so os de 2 e 3 quadros (uma fusao dura mais que isso).
    viz = np.maximum.reduce([np.roll(d, k) for k in (-3, -2, 2, 3)])
    corte = (d > LIMIAR_CORTE) & (d > 3 * viz + 5)
    out = []
    for i in np.nonzero(corte)[0]:
        if i == 0:
            continue
        t = float(an.quadros_t[i])
        s = int((nivel(an, t - 0.7, t + 0.9) < SILENCIO_DB).sum())
        if s >= MIN_SIL:
            out.append((t, s))
    # dois quadros seguidos com salto: fica o primeiro (o afinamento no campo decide depois entre os dois)
    lim = []
    for t, s in out:
        if lim and t - lim[-1][0] < 2.5 / an.fps:
            lim[-1] = (lim[-1][0], max(s, lim[-1][1]))
            continue
        lim.append((t, s))
    return lim


def _na_grade(dist):
    """k se dist e a duracao de k comerciais padrao (em quadros NTSC ou PAL), senao 0. Devolve (duracao, erro)."""
    melhor = (0.0, 9e9)
    for dur in DURACOES_CM:
        for fator in (1.0, 1000.0 / 1001.0):
            e = abs(dist - dur * fator)
            if e < melhor[1]:
                melhor = (dur, e)
    return melhor


def _luz(an, a, b):
    i0, i1 = np.searchsorted(an.quadros_t, [a + 0.2, b - 0.2])
    return float(np.median(an.lum[i0:i1])) if i1 > i0 else 0.0


def detectar(an, cancelar=None, msg=None):
    """Os intervalos comerciais (Bloco) a partir da passada pelo arquivo."""
    cortes = cortes_com_silencio(an)
    an.cortes = cortes
    if msg:
        msg(_t("  %d cortes de imagem com silêncio.") % len(cortes))
    an.repeticoes = repeticoes(an, cancelar=cancelar)
    if msg and an.repeticoes:
        msg(_t("  %d trechos de som que passam de novo mais adiante (comerciais repetidos).") % len(an.repeticoes))
    C = [c[0] for c in cortes]
    sil = {c[0]: c[1] for c in cortes}
    n = len(C)
    luz_show = float(np.median(an.lum)) if len(an.lum) else 0.0
    claro = max(90.0, 1.8 * luz_show)
    # 1) cadeias de comerciais: cortes a 15/30/45/60 s um do outro
    best, prev, erro = [0.0] * n, [-1] * n, [0.0] * n
    for j in range(n):
        for i in range(j - 1, -1, -1):
            dist = C[j] - C[i]
            if dist > 61.5:
                break
            dur, e = _na_grade(dist)
            if e <= TOL_GRADE:
                v = best[i] + dur
                if v > best[j]:
                    best[j], prev[j], erro[j] = v, i, e
    usados, cadeias = set(), []
    for j in sorted(range(n), key=lambda j: -best[j]):
        if best[j] <= 0 or j in usados:
            continue
        cad, k = [j], j
        while prev[k] >= 0:
            k = prev[k]
            cad.append(k)
        cad = cad[::-1]
        if any(c in usados for c in cad):
            continue
        pts = [C[c] for c in cad]
        ok = len(cad) >= 3
        if not ok and len(cad) == 2:
            e = _na_grade(pts[1] - pts[0])[1]
            ok = e <= TOL_PAR and sil[pts[0]] >= SIL_FORTE and sil[pts[1]] >= SIL_FORTE and \
                _luz(an, pts[0], pts[1]) >= claro
        if ok:
            usados.update(cad)
            cadeias.append(pts)
    blocos = []
    for pts in sorted(cadeias):
        n_cm = len(pts) - 1
        blocos.append(Bloco(ini=pts[0], fim=pts[-1], certeza="certo", pecas=list(pts),
                            motivo=_t("%d comercia%s de duração padrão (%s)") % (
                                n_cm, _t("l") if n_cm == 1 else _t("is"),
                                " + ".join("%g s" % _na_grade(b - a)[0] for a, b in zip(pts, pts[1:])))))
    # 2) comercial repetido: o trecho que se repete, com corte+silencio forte nas duas pontas
    fortes = [c for c in C if sil[c] >= SIL_FORTE]
    for a, b, d in an.repeticoes:
        for (x, y) in ((a, b), (a + d, b + d)):
            ini = [c for c in fortes if x - 1.5 <= c <= x + 1.0]
            fim = [c for c in fortes if y - 1.0 <= c <= y + 1.5]
            if ini and fim and 5 <= fim[-1] - ini[0] <= 65:
                blocos.append(Bloco(ini=ini[0], fim=fim[-1], certeza="certo", pecas=[ini[0], fim[-1]],
                                    motivo=_t("o mesmo som passa de novo em %s") % core.fmt_tempo(
                                        x + (d if x == a else -d))))
    certos = _juntar(blocos)
    for b in certos:
        b.pecas = sorted(set(b.pecas) | {c for c in C if b.ini < c < b.fim})
        b.motivo = _descrever(b)
    # 3) trecho entre dois cortes com silencio forte, de 14 a 65 s, bem mais claro que o show:
    #    * longe dos intervalos achados -> "provavel" (marcado: um comercial fora da grade, sozinho);
    #    * a menos de 30 s de um intervalo: nada (se fosse um comercial de duracao padrao ja estaria na cadeia;
    #      costuma ser o show, a vinheta do patrocinador ou o jornal).
    #    Tambem vira "duvida" (desmarcado) o pedaco de 10 a 31 s logo depois de um intervalo, ate o proximo corte com
    #    silencio forte: um comercial cortado pela emissora (fora da grade) costuma ser isso.
    def encosta(x, y):
        # perto de um intervalo (30 s): um comercial avulso costuma ficar longe dos intervalos
        return any(abs(x - b.fim) <= 30.0 or abs(y - b.ini) <= 30.0 or abs(x - b.ini) <= 30.0
                   or abs(y - b.fim) <= 30.0 for b in certos)

    extras = []
    for x, y in zip(fortes, fortes[1:]):
        if any(x < b.fim - 1.0 and y > b.ini + 1.0 for b in certos):
            continue
        if 14.0 <= y - x <= 65.0 and _luz(an, x, y) >= claro and not encosta(x, y):
            extras.append(Bloco(ini=x, fim=y, certeza="provavel", pecas=[x, y],
                                motivo=_t("trecho sozinho entre dois cortes com silêncio, bem mais claro que o show")))
    for b in certos:
        fins = [y for y in fortes if 10.0 <= y - b.fim <= 31.0]
        if fins and not any(o is not b and b.fim - 1.0 <= o.ini <= fins[0] for o in certos):
            # dos cortes possiveis, o que deixa a duracao mais perto de 15 ou 30 s (a emissora apara a ponta)
            y = min(fins, key=lambda y: min(abs(y - b.fim - 15.0), abs(y - b.fim - 30.0)))
            extras.append(Bloco(ini=b.fim, fim=y, certeza="duvida", ativo=False, pecas=[b.fim, y],
                                motivo=_t("pedaço logo depois de um intervalo, fora da duração padrão: confira")))
    extras = [e for e in extras if not any(e.ini < o.fim - 1.0 and e.fim > o.ini + 1.0 for o in extras if o is not e
                                           and o.certeza == "provavel" and e.certeza == "duvida")]
    blocos = certos + extras
    blocos = sorted(blocos, key=lambda b: b.ini)
    # 4) pontas do arquivo: um intervalo a menos de 20 s do fim (ou do comeco) vai ate a ponta
    if len(an.quadros_t):
        t0, t1 = float(an.quadros_t[0]), float(an.quadros_t[-1]) + 1.0 / an.fps
        for bl in blocos:
            if bl.certeza != "certo":
                continue
            if t1 - bl.fim < 20.0 and not any(o.ini >= bl.fim and o.certeza == "certo" for o in blocos):
                bl.fim = t1
                bl.motivo += _t("; vai até o fim do arquivo")
            if bl.ini - t0 < 20.0 and not any(o.fim <= bl.ini and o.certeza == "certo" for o in blocos):
                bl.ini = t0
                bl.motivo += _t("; desde o começo do arquivo")
    # 5) 1.6: o que nao e o show (noticiario, vinheta, patrocinio): os pedacos "provavel"/"duvida" que ficam
    #    dentro de um trecho fora do show sao trocados por ele
    fora = fora_do_show(an, blocos, msg)
    if fora:
        blocos = [b for b in blocos if b.certeza == "certo" or b.tipo != "propaganda" or
                  not any(b.ini < f.fim - 0.5 and b.fim > f.ini + 0.5 for f in fora)]
        blocos = sorted(blocos + fora, key=lambda b: b.ini)
    an.blocos = blocos
    return blocos


def _descrever(b):
    """'4 comerciais (3 × 30 s + 1 × 60 s)'; e 'o mesmo som passa de novo em ...' quando for o caso."""
    durs, acum = [], 0.0
    for x, y in zip(b.pecas, b.pecas[1:]):
        acum += y - x
        dur, e = _na_grade(acum)
        if e <= 0.3:
            durs.append(dur)
            acum = 0.0
    partes = []
    for d in sorted(set(durs)):
        partes.append("%d × %g s" % (durs.count(d), d))
    if acum > 0.5:
        partes.append((_t("%.1f s fora da duração padrão") % acum).replace(".", VIRGULA))
    texto = _t("%d comercia%s (%s)") % (len(durs), _t("l") if len(durs) == 1 else _t("is"), " + ".join(partes)) if durs else \
        _t("intervalo")
    rep = re.search(r"o mesmo som passa de novo em [0-9:.]+", b.motivo)
    if rep:
        texto += "; " + rep.group(0)
    return texto


def _juntar(blocos):
    """Junta blocos que se sobrepoem ou encostam (menos de 1 s entre eles); 'certo' vence 'provavel'."""
    blocos = sorted(blocos, key=lambda b: (b.ini, -b.fim))
    out = []
    for b in blocos:
        if out and b.ini <= out[-1].fim + 1.0:
            o = out[-1]
            if b.fim > o.fim:
                o.fim = b.fim
            o.pecas = sorted(set(o.pecas) | set(b.pecas))
            if b.certeza == "certo" and o.certeza != "certo":
                o.certeza = "certo"
            if b.motivo and b.motivo not in o.motivo:
                o.motivo += "; " + b.motivo
            continue
        out.append(b)
    return out


# ----------------------------------------------------------------- 1.6: so o show (fora do show)
FORA_JANELA = 3              # s: mediana de +-3 janelas de 1 s
FORA_MIN_S = 8.0             # um trecho fora do show tem pelo menos isto
FORA_JUNTAR_S = 15.0         # dois trechos fora do show com menos que isto entre eles viram um
FORA_PONTA_S = 30.0          # perto do comeco/fim do arquivo (o programa abre e fecha)
FORA_ENCOSTA_S = 5.0         # encostado num intervalo comercial
FORA_VOLTA_S = 20.0          # ate quanto a borda do lado do show pode voltar (a musica acabando, o fade)
FORA_MEIO_MIN_S = 20.0       # no meio do show, so um trecho longo e com cara de fala (um noticiario de plantao)


def _janelas(an):
    """Por segundo: (brilho medio, movimento mediano, fala, nivel p90 em dB) do arquivo."""
    t = np.asarray(an.quadros_t, np.float64)
    if not len(t):
        return np.zeros((0, 4)), 0.0
    t0 = float(t[0])
    T = int(np.ceil(float(t[-1]) - t0)) + 1
    k = np.clip(((t - t0) // 1.0).astype(np.int64), 0, T - 1)
    L = np.full(T, np.nan)
    D = np.full(T, np.nan)
    ordem = np.argsort(k, kind="stable")
    ks, ini = np.unique(k[ordem], return_index=True)
    fim = list(ini[1:]) + [len(ordem)]
    dif_an = an.dif_suave if getattr(an, "dif_suave", None) is not None else an.dif
    lum, dif = np.asarray(an.lum, np.float64)[ordem], np.asarray(dif_an, np.float64)[ordem]
    for j, a, b in zip(ks, ini, fim):
        L[j] = lum[a:b].mean()
        D[j] = np.median(dif[a:b])
    P = np.full(T, np.nan)
    N = np.full(T, np.nan)
    db = np.asarray(an.db, np.float64)
    if len(db):
        for j in range(T):
            x = nivel(an, t0 + j - 1.0, t0 + j + 2.0)
            if len(x) >= 50:
                p90 = float(np.percentile(x, 90))
                N[j] = p90
                # fala: muitas pausas curtas entre as silabas (a musica do show quase nao tem)
                P[j] = float(np.mean(x < p90 - 15.0)) if p90 > SILENCIO_DB else 0.0
    return np.stack([L, D, P, N], axis=1), t0


def _mediana_movel(x, r):
    out = np.full(len(x), np.nan)
    for i in range(len(x)):
        s = x[max(0, i - r):i + r + 1]
        s = s[~np.isnan(s)]
        if len(s):
            out[i] = np.median(s)
    return out


TIPOS_FORA = {"encerramento": _t("vinheta / encerramento"), "patrocinio": _t("cartões de patrocínio / vinheta do canal"),
              "noticiario": _t("noticiário")}


def fora_do_show(an, blocos=None, msg=None):
    """
    1.6: os trechos que NAO sao o show, alem das propagandas: o noticiario no fim da transmissao, a vinheta do
    canal, os cartoes de patrocinio ("提供"), o "THE END" e um plantao de noticias no meio.

    O show (um concerto) e escuro e mexe muito; esses trechos sao claros (estudio, cartoes brancos, graficos) e
    quase parados. O modelo do show sai do proprio arquivo (o miolo, fora dos intervalos): um trecho fora do show
    e o que fica, por pelo menos 8 s, bem mais claro (1,8x o brilho do show) e parado (menos de 1/3 do movimento).
    Para nao pegar um pedaco do show (uma balada no escuro, o artista falando com a plateia), ele tem de:
      * estar na ponta do arquivo (o programa abre e fecha), ou encostado num intervalo comercial; ou
      * ser longo (20 s) e ter cara de fala (um plantao no meio do show).
    A borda do lado do show cai na "tela preta/parada" que separa o show do que vem depois (o fade do fim do
    programa); sem ela, num corte com silencio. Os creditos que rolam sobre a plateia em silencio ficam (sao do show).
    O trecho e dividido nos cortes com silencio e cada pedaco ganha um tipo (vinheta/encerramento, patrocinio,
    noticiario); pedacos seguidos do mesmo tipo viram um so. Devolve Blocos tipo="fora", certeza "provavel".
    """
    blocos = list(an.blocos if blocos is None else blocos)
    F, t0 = _janelas(an)
    T = len(F)
    if T < 60:
        return []
    L, D, P, N = F.T
    comerciais = [b for b in blocos if b.tipo == "propaganda" and b.certeza in ("certo", "manual")]

    def em_comercial(j):
        x = t0 + j + 0.5
        return any(b.ini - 1.0 <= x <= b.fim + 1.0 for b in comerciais)
    miolo = [j for j in range(int(T * 0.1), int(T * 0.9)) if not em_comercial(j) and not np.isnan(L[j])]
    if len(miolo) < 30:
        miolo = [j for j in range(T) if not np.isnan(L[j])]
    lm = float(np.median(L[miolo]))
    dm = float(np.median(D[miolo]))
    Ls, Ds = _mediana_movel(L, FORA_JANELA), _mediana_movel(D, FORA_JANELA)
    claro = max(55.0, 1.8 * lm)
    parado = max(1.2, 0.35 * dm)
    mexe = max(1.5 * parado, 0.6 * dm)          # isto ja e o show (mexendo de verdade), para achar a borda
    fora = (np.nan_to_num(Ds, nan=99.0) < parado) & (np.nan_to_num(Ls, nan=0.0) > claro)
    cm = np.array([em_comercial(j) for j in range(T)], bool)
    fora &= ~cm
    # zonas da "moldura" da transmissao: o que nao e show + os intervalos comerciais no meio dela, juntando buracos
    # curtos (o THE END entre os cartoes e o jornal, a tela preta entre as vinhetas)
    zona = fora | cm
    regs = []
    j = 0
    while j < T:
        if not zona[j]:
            j += 1
            continue
        a = j
        while j < T and zona[j]:
            j += 1
        if regs and a - regs[-1][1] <= FORA_JUNTAR_S:
            regs[-1][1] = j
        else:
            regs.append([a, j])
    t_ini = float(an.quadros_t[0])
    t_fim = float(an.quadros_t[-1]) + 1.0 / an.fps
    cortes = [t for t, _ in cortes_com_silencio(an)]
    out = []
    for a, b in regs:
        if int(fora[a:b].sum()) < FORA_MIN_S:
            continue                                   # so comercial (ou quase nada fora do show): nada a fazer
        x0, x1 = t0 + a, t0 + b
        no_comeco = x0 - t0 <= FORA_PONTA_S
        no_fim = t_fim - x1 <= FORA_PONTA_S
        tem_cm = bool(cm[max(0, a - int(FORA_ENCOSTA_S)):min(T, b + int(FORA_ENCOSTA_S))].any())
        fala = float(np.nanmedian(P[a:b][fora[a:b]])) if fora[a:b].any() else 0.0
        longo = int(fora[a:b].sum()) >= FORA_MEIO_MIN_S
        if not (no_comeco or no_fim or tem_cm or (longo and fala >= 0.12)):
            continue
        dentro = [c for c in comerciais if c.fim > x0 - FORA_ENCOSTA_S and c.ini < x1 + FORA_ENCOSTA_S]
        if no_comeco:
            ini = t_ini
        elif cm[a]:
            ini = min(c.ini for c in dentro) if dentro else x0
        else:
            ini = _borda_do_show(an, t0, Ds, N, lm, cortes, a, -1, mexe)
        if no_fim:
            fim = t_fim
        elif cm[b - 1]:
            fim = max(c.fim for c in dentro) if dentro else x1
        else:
            fim = _borda_do_show(an, t0, Ds, N, lm, cortes, b, +1, mexe)
        onde = _t("no fim da transmissão") if no_fim else (_t("na abertura") if no_comeco else _t("entre partes do show"))
        # tira os intervalos comerciais (eles ja estao na lista): sobram os pedacos fora do show
        livres = [[ini, fim]]
        for c in sorted(dentro, key=lambda c: c.ini):
            novo = []
            for p0, p1 in livres:
                if c.fim <= p0 or c.ini >= p1:
                    novo.append([p0, p1])
                    continue
                if c.ini > p0:
                    novo.append([p0, c.ini])
                if c.fim < p1:
                    novo.append([c.fim, p1])
            livres = novo
        for p0, p1 in livres:
            if p1 - p0 >= 1.0:
                out += _pedacos_fora(an, t0, L, N, lm, cortes, p0, p1, onde)
    if msg and out:
        msg(_t("  %d trecho(s) fora do show: %s") % (len(out), "; ".join(
            "%s → %s (%s)" % (core.fmt_tempo(b.ini), core.fmt_tempo(b.fim), TIPOS_FORA.get(b.sub, b.sub))
            for b in out)))
    return out


def _parado_escuro(an, lm):
    """Por quadro: a imagem esta preta/escura e parada (a tela que separa um programa do que vem depois)."""
    dif = an.dif_suave if getattr(an, "dif_suave", None) is not None else an.dif
    return (np.asarray(dif) < 0.45) & (np.asarray(an.lum) < max(25.0, 0.6 * lm))


def _borda_do_show(an, t0, Ds, N, lm, cortes, j, sentido, mexe=2.5):
    """
    Onde o show acaba (sentido -1: antes do trecho que comeca na janela j) ou recomeca (+1: depois do que acaba em j).
    1) Ate onde procurar: volta (ou avanca) janela a janela enquanto ja nao e o show: parado, ou mexendo em
       silencio (creditos sobre a plateia, um fade), ate FORA_VOLTA_S.
    2) Nesse espaco, a tela preta/parada mais perto do trecho (pelo menos 3 quadros): o show acaba no 1o quadro
       dela (sentido -1) / recomeca no 1o quadro depois dela (+1).
    3) Sem tela preta: o corte com silencio mais perto do trecho nesse espaco; sem ele, o comeco do trecho.
    """
    T = len(Ds)
    k = j - 1 if sentido < 0 else j
    passos = 0
    while 0 <= k < T and passos < FORA_VOLTA_S:
        if (np.nan_to_num(Ds[k], nan=0.0) >= mexe) and (np.nan_to_num(N[k], nan=-99.0) > -45.0):
            break                                     # isto ainda e o show (mexe e tem som)
        k += sentido
        passos += 1
    if sentido < 0:
        lim0, lim1 = t0 + k + 1, t0 + j + 1.0
    else:
        lim0, lim1 = t0 + j - 1.0, t0 + k
    ts = an.quadros_t
    i0, i1 = (int(x) for x in np.searchsorted(ts, [lim0, lim1]))
    pe = _parado_escuro(an, lm)[i0:i1]
    corridas = []
    i = 0
    while i < len(pe):
        if pe[i]:
            a = i
            while i < len(pe) and (pe[i] or pe[i + 1:i + 3].any()):    # o chuvisco interrompe 1-2 quadros: segue
                i += 1
            if int(pe[a:i].sum()) >= 3 and pe[a:i].mean() >= 0.75:    # tela parada de verdade, nao um fade
                corridas.append((i0 + a, i0 + i))
        else:
            i += 1
    if corridas:
        a, b = corridas[-1] if sentido < 0 else corridas[0]
        return float(ts[a]) if sentido < 0 else float(ts[min(b, len(ts) - 1)])
    perto = [c for c in cortes if lim0 <= c <= lim1]
    if perto:
        return max(perto) if sentido < 0 else min(perto)
    return _no_quadro(an, t0 + j)


def _no_quadro(an, t):
    i = int(np.searchsorted(an.quadros_t, t - 0.5 / an.fps))
    i = min(max(0, i), len(an.quadros_t) - 1)
    return float(an.quadros_t[i])


def _tipo_fora(L, N, lm):
    """
    O tipo de um pedaco fora do show, pelas janelas de 1 s dele: cartao branco (patrocinio, logotipo, THE END) e
    bem mais claro que tudo (quase branco); o resto com som (locutor, apresentador) e noticiario; sem som, vinheta.
    """
    L, N = np.nan_to_num(L), np.nan_to_num(N, nan=-99.0)
    if not len(L):
        return "encerramento"
    if float(np.median(L)) > max(190.0, 4.0 * lm):
        return "patrocinio"
    if float(np.median(N)) > -45.0:
        return "noticiario"
    return "encerramento"


def _pedacos_fora(an, t0, L, N, lm, cortes, ini, fim, onde):
    """Divide [ini, fim) nos cortes com silencio; da um tipo a cada pedaco; junta os seguidos do mesmo tipo."""
    pontos = [ini] + [c for c in cortes if ini + 2.0 < c < fim - 2.0] + [fim]
    pecas = []
    for a, b in zip(pontos[:-1], pontos[1:]):
        j0, j1 = int(np.ceil(a - t0)), int(np.floor(b - t0))
        tipo = _tipo_fora(L[j0:j1], N[j0:j1], lm) if j1 > j0 else None
        if tipo is None or (pecas and b - a < 2.0):
            tipo = pecas[-1][2] if pecas else "encerramento"
        if pecas and pecas[-1][2] == tipo:
            pecas[-1][1] = b
        else:
            pecas.append([a, b, tipo])
    out = []
    for a, b, tipo in pecas:
        j0, j1 = max(0, int(a - t0)), max(0, int(b - t0)) + 1
        n = int(round(b - a))
        if tipo == "noticiario":
            como = _t("imagem quase parada com locutor (estúdio, gráficos, cartazes)")
        elif tipo == "patrocinio":
            como = _t("cartões claros e parados (\"提供\", logotipos, \"THE END\")")
        else:
            como = _t("imagem mais clara e parada que o show, em silêncio")
        out.append(Bloco(ini=float(a), fim=float(b), certeza="provavel", tipo="fora", sub=tipo, ativo=True,
                         pecas=[float(a), float(b)],
                         motivo=_t("fora do show %s — %s (~%d s): %s") % (onde, TIPOS_FORA[tipo], n, como)))
    return out


# ----------------------------------------------------------------- afinar a fronteira no campo
def _quadros_cheios(ferr, caminho, idx_video, tempos, cancelar=None, tb=Fraction(1, 90000), fd=1 / 29.97,
                    copyts=True):
    """
    Os quadros (yuv420p, tamanho cheio) que comecam nesses horarios (s), na mesma ordem. Pula perto do trecho sem
    a busca exata (que num MPEG-PS as vezes nao devolve nada) e escolhe os quadros pelo horario de cada um (o `pts:`
    inteiro do showinfo: o pts_time tem poucas casas).
    """
    a, b = min(tempos), max(tempos)
    w_h = None
    for margem in (6.0, 20.0, 60.0):
        if a - margem > 1.0:
            ini = ["-noaccurate_seek", "-ss", "%.4f" % (a - margem), "-t", "%.4f" % (b - a + margem + 2.0)]
        else:
            ini = ["-t", "%.4f" % (b + 2.0)]
        # -t na entrada: o FFmpeg para logo depois dos quadros pedidos (o select sozinho iria ate o fim)
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "info"] + (["-copyts"] if copyts else []) + \
              ["-seek_timestamp", "1"] + ini + \
              ["-i", caminho, "-map", "0:%d" % idx_video, "-an", "-sn", "-dn",
               "-vf", "select='between(t,%.5f,%.5f)',showinfo" % (a - fd / 3, b + fd / 3),
               "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "yuv420p", "pipe:1"]
        partes = []
        rc, err = core.executar(cmd, partes.append, cancelar, bloco=1 << 20)
        dados = b"".join(partes)
        tt = [int(x) * float(tb) for x in re.findall(r"\bpts:\s*(-?\d+)", err)]
        if not tt or len(dados) % len(tt):
            continue
        n = len(dados) // len(tt)
        out = []
        for t in tempos:
            k = min(range(len(tt)), key=lambda i: abs(tt[i] - t))
            if abs(tt[k] - t) > fd / 3:
                break
            out.append(dados[k * n:(k + 1) * n])
        if len(out) == len(tempos):
            return out
    raise ErroAnuncios(_t("Não consegui decodificar os quadros em volta de %s.") % core.fmt_tempo(a))


def _campos(quadro, w, h):
    y = np.frombuffer(quadro[:w * h], np.uint8).reshape(h, w).astype(np.float32)
    cima, baixo = y[0::2], y[1::2]   # linhas pares = campo de cima, impares = campo de baixo
    return cima[::2, ::2], baixo[::2, ::2]   # cada campo em 1/4 (so para comparar)


RAIO_PERTO = 3          # quadros: onde a troca e procurada, em volta do corte achado na imagem pequena
RAIO_CONFERE = 15       # quadros: o trecho relido em tamanho cheio para confirmar que nao ha troca mais forte perto


def afinar_fronteiras(ferr, filme, an, cancelar=None, msg=None):
    """
    Para cada intervalo, rele cada fronteira em tamanho cheio (meio segundo antes e depois, quadro a quadro e campo a
    campo) e acha o momento exato da troca: o maior salto entre dois campos seguidos perto do corte achado na imagem
    pequena (3 quadros para cada lado). Se a troca foi entre os dois campos de um quadro, marca meio_ini/meio_fim.
    Depois confere o meio segundo em volta: se houver ali outro salto bem mais forte, a fronteira fica com um
    alerta (para a pessoa conferir nas miniaturas), sem mexer sozinha.
    """
    v = filme.video
    w, h = v.largura, v.altura
    fd = 1.0 / an.fps
    tff = (v.ordem_campos or "tt") in ("tt", "tb", "progressive", "unknown", "")
    n = len(an.quadros_t)
    for bl in an.blocos:
        bl.alerta = ""
        for lado in ("ini", "fim"):
            if cancelar is not None and cancelar.is_set():
                raise core.Cancelado()
            t = getattr(bl, lado)
            i = int(np.searchsorted(an.quadros_t, t - fd / 3))
            if i <= RAIO_PERTO or i >= n - RAIO_PERTO:
                continue                               # ponta do arquivo
            a, b = max(0, i - RAIO_CONFERE), min(n, i + RAIO_CONFERE)
            tempos = [float(an.quadros_t[k]) for k in range(a, b)]
            try:
                qs = _quadros_cheios(ferr, filme.caminho, v.idx, tempos, cancelar, tb=v.tb, fd=fd)
            except ErroAnuncios:
                bl.alerta = _t("não consegui reler a fronteira em tamanho cheio")
                continue
            seq = []
            if _entrelacado(v):
                for c, bx in (_campos(q, w, h) for q in qs):
                    seq += ([c, bx] if tff else [bx, c])
            else:
                # progressivo: cada quadro conta como "dois campos iguais" (a troca so pode ser entre quadros)
                for q in qs:
                    y = np.frombuffer(q[:w * h], np.uint8).reshape(h, w)[::4, ::4].astype(np.float32)
                    seq += [y, y]
            dif = np.array([float(np.mean(np.abs(seq[k + 1] - seq[k]))) for k in range(len(seq) - 1)])
            # salto k = entre o campo k e o k+1 (campo 2j = 1o campo do quadro j da janela)
            perto0 = 2 * (i - RAIO_PERTO - a) - 1
            perto1 = 2 * (i + RAIO_PERTO - a)
            perto0 = max(0, perto0)
            k = perto0 + int(np.argmax(dif[perto0:perto1]))
            quadro, entre = divmod(k + 1, 2)            # entre=1: troca no meio do quadro `quadro`
            setattr(bl, lado, tempos[quadro])
            if lado == "ini":
                bl.meio_ini = bool(entre)
            else:
                bl.meio_fim = bool(entre)
            # conferencia: algum salto bem mais forte no meio segundo em volta?
            longe = [j for j in range(len(dif)) if abs(j - k) > 2 and dif[j] > 1.5 * dif[k] and dif[j] > 20]
            if longe:
                j = max(longe, key=lambda j: dif[j])
                q2 = divmod(j + 1, 2)[0]
                bl.alerta = (bl.alerta + "; " if bl.alerta else "") + \
                    _t("no %s há uma troca de imagem mais forte %d quadro(s) %s: confira") % (
                        _t("começo") if lado == "ini" else _t("fim"), abs(q2 - quadro), _t("antes") if q2 < quadro else _t("depois"))
    return an.blocos


def bordas(an, bloco):
    """
    Os 4 quadros que mostram as fronteiras de um intervalo: [(horario, campo, rotulo)]: o ultimo do show antes, o 1o
    da propaganda, o ultimo da propaganda e o 1o do show depois. Num quadro meio a meio, cada lado e o seu campo
    (0 = o 1o no tempo).
    """
    ts = an.quadros_t
    fd = 1.0 / an.fps

    def vizinho(t, d):
        i = int(np.searchsorted(ts, t - fd / 3))
        j = min(max(0, i + d), len(ts) - 1)
        return float(ts[j])
    out = []
    if bloco.meio_ini:
        out += [(bloco.ini, 0, _t("último do show (1º campo)")), (bloco.ini, 1, _t("1º da propaganda (2º campo)"))]
    else:
        out += [(vizinho(bloco.ini, -1), 0, _t("último do show")), (bloco.ini, 0, _t("1º da propaganda"))]
    if bloco.meio_fim:
        out += [(bloco.fim, 0, _t("último da propaganda (1º campo)")), (bloco.fim, 1, _t("1º do show (2º campo)"))]
    else:
        out += [(vizinho(bloco.fim, -1), 1, _t("último da propaganda")), (bloco.fim, 0, _t("1º do show"))]
    return out


# ----------------------------------------------------------------- analise completa (com cache)
def _chave_cache(ferr, caminho):
    st = os.stat(caminho)
    base = "%s|%d|%d|tv-%s|%s" % (os.path.abspath(caminho), st.st_size, int(st.st_mtime), VERSAO_ANUNCIOS,
                                  core.identidade_ffmpeg(ferr))
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def analisar(ferr, filme, msg=None, prog=None, cancelar=None, usar_cache=True):
    """Le o arquivo, acha os intervalos e afina as fronteiras. Guarda a passada (nao os blocos) no cache."""
    msg = msg or (lambda *_: None)
    arq = core.CACHE_DIR / (_chave_cache(ferr, filme.caminho) + ".tv.npz")
    an = None
    if usar_cache and arq.is_file():
        try:
            with np.load(arq, allow_pickle=False) as z:
                an = Analise(caminho=filme.caminho, duracao=float(z["duracao"]), fps=float(z["fps"]),
                             quadros_t=z["quadros_t"], lum=z["lum"], dif=z["dif"], db=z["db"],
                             t_audio=float(z["t_audio"]), pacotes=z["pacotes"], dif_suave=z["dif_suave"])
                an.audio8k = z["audio8k"].astype(np.float32) / 32768.0
                an.tb = filme.video.tb
            msg(_t("Arquivo já lido antes (cache)."))
        except Exception:
            an = None
    if an is None:
        an = ler_arquivo(ferr, filme, msg, (lambda x: prog(x * 0.8)) if prog else None, cancelar)
        try:
            core.CACHE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = str(arq) + ".parcial.npz"
            np.savez(tmp, duracao=an.duracao, fps=an.fps, quadros_t=an.quadros_t, lum=an.lum, dif=an.dif, db=an.db,
                     dif_suave=an.dif_suave if an.dif_suave is not None else an.dif,
                     t_audio=an.t_audio, pacotes=an.pacotes,
                     audio8k=(np.clip(an.audio8k, -1, 1) * 32767).astype(np.int16))
            os.replace(tmp, arq)
        except Exception:
            pass
    msg(_t("Procurando os intervalos comerciais..."))
    detectar(an, cancelar, msg)
    if prog:
        prog(0.9)
    msg(_t("Afinando cada fronteira no quadro (e no campo) exato..."))
    afinar_fronteiras(ferr, filme, an, cancelar, msg)
    if prog:
        prog(1.0)
    return an


# ----------------------------------------------------------------- trechos do show
def trechos_do_show(an, blocos=None, inicio=None, fim=None):
    """
    Os trechos que ficam (o complemento dos intervalos ativos), como [(ini, fim, meio_ini, meio_fim)]:
    ini = 1o quadro do trecho; fim = 1o quadro fora; meio_ini = o 1o quadro so vale pelo campo de baixo;
    meio_fim = o quadro `fim` ainda tem o campo de cima do show (entra, so com esse campo).
    """
    blocos = sorted(an.ativos() if blocos is None else blocos, key=lambda b: b.ini)
    t0 = float(an.quadros_t[0]) if inicio is None else inicio
    t1 = float(an.quadros_t[-1]) + 1.0 / an.fps if fim is None else fim
    out, cur, meio = [], t0, False
    for b in blocos:
        if b.fim <= cur or b.ini >= t1:
            continue
        if b.ini > cur:
            out.append((cur, b.ini, meio, b.meio_ini))
        cur, meio = b.fim, b.meio_fim
    if cur < t1:
        out.append((cur, t1, meio, False))
    return [s for s in out if s[1] - s[0] > 0.5 / an.fps or s[3]]


# =====================================================================================================================
# GRAVAR O SHOW SEM AS PROPAGANDAS (video MPEG-1/2)
# =====================================================================================================================
MODOS = {"exato": _t("Quadro exato (recodifica só o pedacinho de cada emenda)"),
         "copia": _t("Sem recodificar nada (pode sobrar até ~0,5 s de propaganda em cada emenda)")}


def tem_quadros_b(an):
    """True se o video tem quadros B (algum pacote aparece antes de um que veio antes dele no arquivo)."""
    pts = an.pacotes[:, 1] if an is not None and len(an.pacotes) else np.zeros(0)
    return bool(len(pts) > 1 and np.any(np.diff(pts) <= 0))


def pode_juntar(filme, an=None):
    """(True, "") se o EternalCut sabe gravar o show inteiro sem as propagandas; senao (False, motivo)."""
    v = filme.video
    if v is None:
        return False, _t("O arquivo não tem vídeo.")
    if v.codec not in CODECS_EXATOS:
        return False, (_t("O vídeo é %s: a emenda no quadro exato está pronta para MPEG-2 (TV, DVD, gravador de DVD) e "
                       "H.264. Use \"Mandar os trechos do show para a Lista\" e grave cada trecho.") % v.codec)
    if v.codec == "h264" and an is not None and tem_quadros_b(an):
        return False, (_t("Este H.264 tem quadros B: a emenda no quadro exato ainda só funciona em H.264 sem quadros B "
                       "(como os vídeos de celular, de captura e vários do YouTube). Use \"Mandar os trechos do show "
                       "para a Lista\" e grave cada trecho."))
    return True, ""


@dataclass
class TrechoJuncao:
    ini: float                       # s: 1o quadro do trecho no arquivo
    fim: float                       # s: fim do ultimo quadro (inicio do ultimo + 1 quadro)
    cab: list = field(default_factory=list)      # pts (ticks) dos quadros recodificados no comeco
    copia: list = field(default_factory=list)    # indices dos pacotes copiados (ordem do arquivo)
    cauda: list = field(default_factory=list)    # pts dos quadros recodificados no fim
    campo_cab: int = -1              # pts do quadro do comeco que so vale pelo 2o campo (-1 = nenhum)
    campo_cauda: int = -1            # pts do quadro do fim que so vale pelo 1o campo
    quadros: list = field(default_factory=list)  # pts de todos os quadros do trecho, na ordem de exibicao
    saida_ini: float = 0.0           # s: onde o trecho comeca no arquivo novo


@dataclass
class PlanoJuncao:
    modo: str
    fps: Fraction
    tb: Fraction
    trechos: list
    total_es: int = 0                # bytes do video do arquivo (para o andamento)
    avisos: list = field(default_factory=list)
    v0: float = 0.0                  # s: horario do 1o quadro no arquivo novo (o genpts do video elementar H.264)

    def quadros_recodificados(self):
        return sum(len(t.cab) + len(t.cauda) for t in self.trechos)

    def duracao(self):
        return sum(t.fim - t.ini for t in self.trechos)


def _tipos(pacotes):
    """Ancora (I ou P) ou B de cada pacote, pela ordem: no MPEG-2 um quadro B sempre aparece ANTES da ancora que
    veio antes dele no arquivo; uma ancora aparece depois de tudo o que veio antes."""
    pts = pacotes[:, 1].astype(np.int64)
    ant = np.concatenate([[np.iinfo(np.int64).min], np.maximum.accumulate(pts)[:-1]])
    return pts > ant


def fps_real(an, v):
    """
    Quadros por segundo de verdade, pelo intervalo entre os quadros do proprio arquivo (o mais comum). O que o
    arquivo declara pode enganar: um MP4 de 30 quadros/s exatos virava 30000/1001 e o video novo escorregava 1 quadro
    a cada 33 s.
    """
    tb = Fraction(v.tb)
    pts = np.sort(an.pacotes[:, 1]) if an is not None and len(an.pacotes) > 2 else None
    if pts is not None:
        d = np.diff(pts)
        d = d[d > 0]
        if len(d):
            vals, cont = np.unique(d, return_counts=True)
            passo = int(vals[np.argmax(cont)])
            fps = (1 / (passo * tb)).limit_denominator(1001)
            if passo < 200:
                # 1.6: base de tempo grossa (o MKV guarda o horario em milissegundos): o passo entre quadros sai
                # arredondado (33 ou 34 ms) e o mais comum dava 1000/33 = 30,3 quadros/s, o video novo escorregava.
                # A media dos passos normais (sem os buracos) e o certo; encaixa numa taxa padrao se bater.
                normais = d[d <= passo + 2]
                media = Fraction(int(normais.sum()), int(len(normais))) * tb
                fps = _taxa_padrao(1 / media) or (1 / media).limit_denominator(1001)
            return fps
    return core.fps_exato(v)


TAXAS_PADRAO = (Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001), Fraction(30),
                Fraction(50), Fraction(60000, 1001), Fraction(60), Fraction(15000, 1001), Fraction(15))


def _taxa_padrao(fps):
    """A taxa padrao (23,976, 25, 29,97, 30...) a menos de 0,03% de fps, ou None."""
    for t in TAXAS_PADRAO:
        if abs(float(fps) / float(t) - 1.0) < 3e-4:
            return t
    return None


def planejar_juncao(an, filme, trechos, modo="exato"):
    """Que pacotes copiar e que quadros recodificar, trecho por trecho (trechos de trechos_do_show)."""
    v = filme.video
    tb = Fraction(v.tb)
    P = an.pacotes
    fps = fps_real(an, v)
    pts = P[:, 1].astype(np.int64)
    chave = P[:, 4] == 1
    ancora = _tipos(P)
    ordem = np.argsort(pts, kind="stable")
    pts_ord = pts[ordem]

    def tick(t):
        """O quadro (pts em ticks) mais perto do horario t (s)."""
        x = t / float(tb)
        i = int(np.searchsorted(pts_ord, x))
        cand = [pts_ord[j] for j in (i - 1, i) if 0 <= j < len(pts_ord)]
        return int(min(cand, key=lambda p: abs(p - x)))

    plano = PlanoJuncao(modo=modo, fps=fps, tb=tb, trechos=[], total_es=int(P[:, 3].sum()))
    ultimo = int(pts_ord[-1])
    for ini, fim, mi, mf in trechos:
        S = tick(ini)
        E = tick(fim) if fim < ultimo * float(tb) else ultimo + 1
        if E <= S and not mf:
            continue
        sel = (pts_ord >= S) & (pts_ord < E)
        quadros = [int(x) for x in pts_ord[sel]]
        if mf and E <= ultimo and modo == "exato":
            quadros.append(E)
        if not quadros:
            continue
        tj = TrechoJuncao(ini=quadros[0] * float(tb), fim=quadros[-1] * float(tb) + float(1 / fps), quadros=quadros)
        if modo == "exato":
            if mi and _entrelacado(v):
                tj.campo_cab = S
            if mf and E <= ultimo and _entrelacado(v):
                tj.campo_cauda = E
            ok = chave & (pts >= S + (1 if mi else 0)) & (pts < E)
            idx_ok = np.nonzero(ok)[0]
            if len(idx_ok) == 0:
                tj.cab = list(quadros)              # trecho curto, sem quadro-chave: recodifica tudo
            else:
                a0i = int(idx_ok[np.argmin(pts[idx_ok])])
                A0 = int(pts[a0i])
                anc = np.nonzero(ancora & (pts >= A0) & (pts < E) & (np.arange(len(pts)) >= a0i))[0]
                AJ = int(pts[anc].max())
                cop = np.nonzero((np.arange(len(pts)) >= a0i) & (pts >= A0) & (pts <= AJ))[0]
                tj.copia = [int(i) for i in cop]
                tj.cab = [q for q in quadros if q < A0]
                tj.cauda = [q for q in quadros if q > AJ]
        else:
            # sem recodificar: comeca no quadro-chave de antes (ou no proprio) e termina na ancora de depois
            k = np.nonzero(chave & (pts <= S))[0]
            if len(k) == 0:
                k = np.nonzero(chave)[0]
            a0i = int(k[np.argmax(pts[k])])
            A0 = int(pts[a0i])
            fora = np.arange(len(pts)) >= a0i
            cop = list(np.nonzero(fora & (pts >= A0) & (pts < E))[0])
            ult_anc = max([int(pts[i]) for i in cop if ancora[i]] or [A0])
            if any(pts[i] > ult_anc for i in cop):
                # quadros B no fim precisam da ancora seguinte (que ja e da propaganda): ela entra tambem
                prox = np.nonzero(fora & ancora & (pts >= E))[0]
                if len(prox):
                    cop.append(int(prox[np.argmin(pts[prox])]))
            tj.copia = sorted(int(i) for i in cop)
            tj.quadros = sorted(int(pts[i]) for i in tj.copia)
            tj.ini = tj.quadros[0] * float(tb)
            tj.fim = tj.quadros[-1] * float(tb) + float(1 / fps)
        # conferencia do plano: cada quadro do trecho entra uma vez so
        exib = sorted(tj.cab) + sorted(int(pts[i]) for i in tj.copia) + sorted(tj.cauda)
        if exib != sorted(exib) or (modo == "exato" and exib != tj.quadros):
            raise ErroAnuncios(_t("Plano da emenda inconsistente em %s (aviso para o desenvolvedor).")
                               % core.fmt_tempo(tj.ini))
        tj.quadros = exib
        plano.trechos.append(tj)
    t = 0.0
    for tj in plano.trechos:
        tj.saida_ini = t
        t += tj.fim - tj.ini
    if modo == "copia":
        plano.avisos.append(_t("Sem recodificar: em cada emenda pode sobrar até meio segundo de propaganda."))
    return plano


# ----------------------------------------------------------------- recodificar os quadros das emendas
def _consertar_campos(quadro, w, h, manter_primeiro, tff=True):
    """
    Quadro entrelacado com um campo do show e outro da propaganda: o campo que nao presta vira a media das linhas
    vizinhas do campo que fica (luz e cor: no 4:2:0 entrelacado as linhas de cor tambem se alternam entre campos).
    """
    q = bytearray(quadro)
    par = 0 if (manter_primeiro == tff) else 1          # linhas do campo que fica: pares (0) ou impares (1)
    planos = [(0, w, h), (w * h, w // 2, h // 2), (w * h + (w // 2) * (h // 2), w // 2, h // 2)]
    for ini, pw, ph in planos:
        p = np.frombuffer(bytes(q[ini:ini + pw * ph]), np.uint8).reshape(ph, pw).astype(np.uint16)
        fica = p[par::2]
        if par == 0:
            prox = np.concatenate([fica[1:], fica[-1:]])
            novo = (fica + prox + 1) // 2
            p[1::2] = novo[:p[1::2].shape[0]]
        else:
            ant = np.concatenate([fica[:1], fica[:-1]])
            novo = (ant + fica + 1) // 2
            p[0::2] = novo[:p[0::2].shape[0]]
        q[ini:ini + pw * ph] = p.astype(np.uint8).tobytes()
    return bytes(q)


# Opcoes do codificador MPEG-2 da emenda, da melhor para a mais simples. O FFmpeg 8 tirou opcoes antigas da linha de
# comando (o -top, por exemplo: "Codec AVOption top ... is not a encoding option"); por isso o campo de cima primeiro
# vai pelo filtro setfield (que marca cada quadro) e as opcoes sao testadas uma vez com o FFmpeg da pessoa.
_OPCOES_MPEG2 = (
    ["-mbd", "rd", "-trellis", "2", "-intra_vlc", "1", "-dc", "10", "-alternate_scan", "1"],
    ["-mbd", "rd", "-trellis", "2", "-intra_vlc", "1", "-alternate_scan", "1"],
    ["-mbd", "rd", "-intra_vlc", "1"],
    [],
)
_opcoes_aceitas = {}


def _entrelacado(v):
    return (v.ordem_campos or "") in ("tt", "bb", "tb", "bt")


def _cmd_codificar(ferr, v, fps, n, extras=None):
    """MPEG-2 na qualidade maxima (q 1), so quadros I e P, entrelacado como o original (mesma ordem dos campos)."""
    if v.codec == "h264":
        return _cmd_codificar_h264(ferr, v, fps, n, extras)
    mpeg2 = v.codec == "mpeg2video"
    extras = _escolher_opcoes(ferr, v, fps) if extras is None else extras
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p",
           "-s", "%dx%d" % (v.largura, v.altura), "-r", "%d/%d" % (fps.numerator, fps.denominator), "-i", "pipe:0"]
    if mpeg2 and _entrelacado(v):
        cmd += ["-vf", "setfield=%s" % ("tff" if v.ordem_campos in ("tt", "tb") else "bff"),
                "-flags", "+ilme+ildct"]
    cmd += ["-c:v", v.codec, "-q:v", "1", "-qmin", "1", "-qmax", "1", "-g", str(n + 1), "-bf", "0"]
    if mpeg2:
        cmd += list(extras)
    if v.dar:
        cmd += ["-aspect", str(Fraction(v.dar).limit_denominator(100))]
    cmd += ["-f", "mpeg2video" if mpeg2 else "mpeg1video", "pipe:1"]
    return cmd


# H.264: o menor quantizador que emenda sem estragar a base copiada depois dele (armadilha 9 do FFmpeg: o qp 0 do
# x264 vira High 4:4:4 Predictive e o decodificador erra os quadros copiados depois). Perfil e nivel da base; SPS/PPS
# com outro numero (sps-id) e repetidos dentro do fluxo; so quadros I e P; um IDR no comeco.
PERFIS_X264 = {"Constrained Baseline": "baseline", "Baseline": "baseline", "Main": "main", "High": "high"}
_sps_ids = {}


def _cmd_codificar_h264(ferr, v, fps, n, extras=None):
    sps = (_sps_ids.get(id(v), 0) + 1) % 32
    params = ["sps-id=%d" % sps, "repeat-headers=1", "keyint=%d" % (n + 1), "min-keyint=1", "scenecut=0",
              "bframes=0", "psy=0", "chroma-qp-offset=-2", "aud=1"]
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-f", "rawvideo", "-pix_fmt", "yuv420p",
           "-s", "%dx%d" % (v.largura, v.altura), "-r", "%d/%d" % (fps.numerator, fps.denominator), "-i", "pipe:0",
           "-c:v", "libx264", "-qp", "1", "-preset", "medium", "-x264-params", ":".join(params)]
    perfil = PERFIS_X264.get(v.perfil or "", "high")
    cmd += ["-profile:v", perfil]
    if v.sar and float(v.sar) not in (0.0, 1.0):
        cmd += ["-vf", "setsar=%s" % str(Fraction(v.sar).limit_denominator(1000)).replace("/", ":")]
    cmd += ["-f", "h264", "pipe:1"]
    return cmd


def _sps_id_h264(ferr, filme):
    """O numero do SPS do H.264 do arquivo (o bloco recodificado usa outro, para nao confundir o decodificador)."""
    v = filme.video
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", filme.caminho, "-map", "0:%d" % v.idx,
           "-frames:v", "1", "-c", "copy", "-bsf:v", "h264_mp4toannexb", "-f", "h264", "pipe:1"]
    partes = []
    core.executar(cmd, partes.append)
    d = b"".join(partes)
    for m in re.finditer(b"\x00\x00\x01", d):
        j = m.end()
        if j < len(d) and d[j] & 31 == 7 and j + 5 <= len(d):
            bits = "".join("{:08b}".format(x) for x in d[j + 4:j + 12])    # depois do perfil, restricoes e nivel
            zeros = len(bits) - len(bits.lstrip("0"))
            return int(bits[zeros:2 * zeros + 1], 2) - 1                # ue(v)
    return 0


def _escolher_opcoes(ferr, v, fps):
    """As melhores opcoes que o FFmpeg da pessoa aceita (testa codificando 2 quadros cinza; guarda a resposta)."""
    chave = (core.identidade_ffmpeg(ferr), v.codec, v.largura, v.altura, _entrelacado(v))
    if chave in _opcoes_aceitas:
        return _opcoes_aceitas[chave]
    if v.codec == "h264":
        if not core.tem_encoder(ferr, "libx264"):
            raise ErroAnuncios(_t("Este FFmpeg não tem o libx264 (o codificador de H.264): não dá para recodificar as "
                               "emendas. Use o modo \"Sem recodificar nada\" ou instale o FFmpeg completo."))
        _opcoes_aceitas[chave] = []
        return []
    if v.codec != "mpeg2video":
        _opcoes_aceitas[chave] = []
        return []
    cinza = bytes([128]) * (v.largura * v.altura * 3 // 2) * 2
    erro = ""
    for op in _OPCOES_MPEG2:
        cmd = _cmd_codificar(ferr, v, fps, 2, extras=op)
        try:
            p = subprocess.run(cmd, input=cinza, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60,
                               creationflags=core.CRIAR_SEM_JANELA)
        except (OSError, subprocess.TimeoutExpired) as e:
            erro = str(e)
            continue
        if p.returncode == 0 and len(p.stdout) > 100:
            _opcoes_aceitas[chave] = op
            return op
        erro = _texto_err(p.stderr)
    raise ErroAnuncios(_t("O FFmpeg não conseguiu codificar MPEG-2 para as emendas:\n%s") % erro.strip()[-2000:])


def _codificar(ferr, v, fps, quadros, cancelar=None):
    """Codifica os quadros (yuv420p) e devolve o video MPEG elementar."""
    cmd = _cmd_codificar(ferr, v, fps, len(quadros))
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             creationflags=core.CRIAR_SEM_JANELA)
    except FileNotFoundError:
        raise ErroAnuncios(_t("FFmpeg não encontrado."))
    out, err = p.communicate(b"".join(quadros))
    if p.returncode != 0 or not out:
        raise ErroAnuncios(_t("O FFmpeg não conseguiu recodificar a emenda:\n%s") % _texto_err(err)[-2000:])
    return out


def _decodificar(ferr, filme, ticks, tb, cancelar=None):
    """Quadros yuv420p (tamanho cheio) com esses pts, na mesma ordem."""
    tempos = [t * float(tb) for t in ticks]
    return _quadros_cheios(ferr, filme.caminho, filme.video.idx, tempos, cancelar, tb=tb,
                           fd=float(1 / core.fps_exato(filme.video)))


def recodificar_emendas(ferr, filme, plano, msg=None, prog=None, cancelar=None):
    """{(trecho, 'cab'|'cauda'): video elementar} das emendas, ja com o campo errado consertado."""
    v = filme.video
    tff = (v.ordem_campos or "tt") in ("tt", "tb", "progressive", "unknown", "")
    if v.codec == "h264":
        _sps_ids[id(v)] = _sps_id_h264(ferr, filme)
    out = {}
    tarefas = [(j, lado) for j, tj in enumerate(plano.trechos) for lado in ("cab", "cauda") if getattr(tj, lado)]
    for n, (j, lado) in enumerate(tarefas):
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        tj = plano.trechos[j]
        ticks = getattr(tj, lado)
        quadros = _decodificar(ferr, filme, ticks, plano.tb, cancelar)
        for k, t in enumerate(ticks):
            if t == tj.campo_cab:
                quadros[k] = _consertar_campos(quadros[k], v.largura, v.altura, manter_primeiro=False, tff=tff)
            elif t == tj.campo_cauda:
                quadros[k] = _consertar_campos(quadros[k], v.largura, v.altura, manter_primeiro=True, tff=tff)
        out[(j, lado)] = _codificar(ferr, v, plano.fps, quadros, cancelar)
        if prog:
            prog((n + 1) / max(1, len(tarefas)))
    return out


# ----------------------------------------------------------------- a gravacao
_ESC = "\\,"


def _num(x):
    return ("%.9f" % x).rstrip("0").rstrip(".") if x != int(x) else "%d" % x


def _degraus(plano):
    """
    O video novo sai com horarios seguidos (quadro k em k/fps). Onde o arquivo tinha um buraco (quadros que
    faltam) ou onde um trecho termina antes de 1 quadro inteiro, o horario precisa pular: [(a partir de s, pulo s)].
    O pulo e a diferenca entre o horario que o quadro deveria ter (o do arquivo, menos o deslocamento do trecho) e o
    horario seguido; ele so muda em poucos pontos.
    """
    fd = 1.0 / float(plano.fps)
    tb = float(plano.tb)
    k, atual, out = 0, 0.0, []
    for tj in plano.trechos:
        for q in tj.quadros:
            certo = q * tb - tj.ini + tj.saida_ini
            pulo = certo - k * fd
            if abs(pulo - atual) > fd / 4:
                out.append((k * fd, pulo - atual))
                atual = pulo
            k += 1
    return out


def _bsf_video(plano):
    """Horarios do video MPEG-1/2 novo: comecando em 0 e com degraus onde o arquivo tinha buraco."""
    soma = "".join("+gte((PTS-STARTPTS)*TB%s%s)*%s" % (_ESC, _num(a - 0.25 / float(plano.fps)), _num(d))
                   for a, d in _degraus(plano))
    soma_d = soma.replace("(PTS-STARTPTS)", "(DTS-STARTPTS)")
    return "setts=pts=PTS-STARTPTS%s:dts=DTS-STARTPTS%s" % (
        ("+(0%s)/TB" % soma) if soma else "", ("+(0%s)/TB" % soma_d) if soma_d else "")


_tb_es = {}


def tb_elementar(ferr, filme, fps):
    """
    (base de tempo, horario do 1o quadro em s) que o FFmpeg da ao video elementar lido de volta com genpts (testado
    uma vez por versao do FFmpeg).
    """
    v = filme.video
    chave = (core.identidade_ffmpeg(ferr), v.codec, fps)
    if chave in _tb_es:
        return _tb_es[chave]
    tmp = tempfile.mkdtemp(prefix="eternalcut-tb-")
    try:
        es = os.path.join(tmp, "v.es")
        core.executar([ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", filme.caminho,
                       "-map", "0:%d" % v.idx, "-frames:v", "3", "-c", "copy"] + _bsf_es(v) +
                      ["-f", _ES_SAIDA[v.codec], es])
        partes = []
        core.executar([ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-fflags", "+genpts",
                       "-r", "%d/%d" % (fps.numerator, fps.denominator), "-f", _ES_ENTRADA[v.codec], "-i", es,
                       "-map", "0:0", "-c", "copy", "-f", "framecrc", "pipe:1"], partes.append)
        txt = b"".join(partes).decode("ascii", "replace")
        m = re.search(r"#tb 0: (\d+)/(\d+)", txt)
        tb = Fraction(int(m.group(1)), int(m.group(2))) if m else 1 / fps
        linhas = [l for l in txt.splitlines() if l and not l.startswith("#")]
        p0 = int(linhas[0].split(",")[2]) if linhas else 0
        tb = (tb, float(p0 * tb))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    _tb_es[chave] = tb
    return tb


def _faixas_audio(plano):
    """[(a, b, deslocamento)] em s: o audio de [a, b) do arquivo vai para o horario + deslocamento."""
    return [(tj.ini, tj.fim, tj.saida_ini - tj.ini) for tj in plano.trechos]


def _bsf_audio(plano, v0=0.0):
    meio = "(pts+duration/2)*tb"
    termos = []
    for j, (a, b, d) in enumerate(_faixas_audio(plano)):
        d += v0
        cond = "gte(%s%s%s)*lt(%s%s%s)" % (meio, _ESC, _num(a), meio, _ESC, _num(b))
        if j == 0:
            cond += "*gte(pts*tb%s%s)" % (_ESC, _num(a - 0.0005))      # nada antes do 1o quadro
        termos.append((cond, d))
    drop = "noise=drop=not(%s)" % "+".join(c for c, _ in termos)
    meio_u = "(PTS+DURATION/2)*TB"
    desl = "+".join("%s*%s" % (c.replace(meio, meio_u).replace("pts*tb", "PTS*TB"), _num(d)) for c, d in termos)
    return "%s,setts=pts=PTS+(%s)/TB:dts=DTS+(%s)/TB" % (drop, desl, desl)


def preparar_horarios(ferr, filme, plano):
    """Onde o 1o quadro do video novo fica (plano.v0) e se a linha do tempo do H.264 permite a gravacao."""
    v0 = 0.0
    if filme.video.codec == "h264":
        # H.264 elementar: o FFmpeg nao deixa mexer nos horarios dele com o setts (chegam sem horario no filtro e o
        # MKV grava 1 ms por quadro). Os horarios do genpts ja sao os certos (quadros seguidos, sem buracos: conferido
        # no plano); o audio vai para o mesmo comeco.
        if _degraus(plano):
            raise ErroAnuncios(_t("Este vídeo H.264 tem quadros com duração diferente (buracos na linha do tempo): a "
                               "gravação inteira ainda não sabe lidar com isso. Use \"Mandar os trechos do show "
                               "para a Lista\"."))
        v0 = tb_elementar(ferr, filme, plano.fps)[1]
    plano.v0 = v0
    return v0


def entrada_do_audio(filme, a):
    """
    (opcoes + "-i" + arquivo, mapa) para ler a faixa de audio `a`. LPCM de DVD com origem_audio: do arquivo ou celula
    original, que comeca alinhado (o mesmo horario dos pacotes da peca), pelo numero do fluxo no MPEG-PS.
    """
    orig = getattr(filme, "origem_audio", None)
    if orig and a.codec == "pcm_dvd" and a.id_trilha is not None:
        entrada, url = orig
        return list(entrada) + ["-i", url], "0:i:%d" % a.id_trilha
    return ["-i", filme.caminho], "0:%d" % a.idx


def audios_do_show(ferr, filme, plano, pasta, msg=None, prog=None, cancelar=None):
    """
    Cada faixa de audio do show, ja sem as propagandas e com os horarios do arquivo novo, num MKA temporario (uma
    leitura so do arquivo, pacotes copiados). Feito ANTES da gravacao, separado, porque o FFmpeg 7+ (o 9 do usuario)
    decide a ordem em que le as entradas pelos horarios de ANTES dos filtros de pacotes: com o audio sendo deslocado
    pelo setts na propria gravacao, ele segurou o audio inteiro e gravou tudo depois do video (no arquivo de 5 GB
    o 1o pacote de audio ficou na posicao 5,12 GB): o VLC e o Kodi tocavam sem som.
    """
    saidas = []
    for i, a in enumerate(filme.audios):
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        if msg:
            msg(_t("Separando o som do show (faixa %d de %d)...") % (i + 1, len(filme.audios)))
        arq = os.path.join(pasta, "audio%d.mka" % i)
        # LPCM de DVD/Blu-ray: o Matroska nao guarda como esta; vai como PCM comum (as mesmas amostras, bit a bit,
        # pacote por pacote no mesmo horario: o filtro de pacotes age igual)
        pcm = core.pcm_para_mkv(a)
        entrada, mapa = entrada_do_audio(filme, a) if pcm else (["-i", filme.caminho], "0:%d" % a.idx)
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-copyts"] + entrada + [
               "-map", mapa, "-c", "copy"] + (["-c:a", pcm] if pcm else []) + [
               "-bsf:a", _bsf_audio(plano, plano.v0), "-avoid_negative_ts", "disabled", "-f", "matroska", arq]
        rc, err = core.executar(cmd, cancelar=cancelar)
        if rc != 0 or not os.path.isfile(arq):
            raise ErroAnuncios(_t("O FFmpeg não conseguiu separar o som (faixa %d):\n%s") % (i + 1, err.strip()[-2000:]))
        saidas.append(arq)
        if prog:
            prog((i + 1) / max(1, len(filme.audios)))
    return saidas


def comando_juntar(ferr, filme, plano, saida, audios_mka):
    """
    Dois FFmpeg em fila:
      A) recebe o video elementar pela entrada padrao (horarios pelo genpts) e o devolve num Matroska pela saida
         padrao, com horarios de verdade em milissegundos;
      B) junta esse video (Matroska pela entrada padrao) com o som ja pronto (MKA) e grava o arquivo.
    Por que nao um FFmpeg so: no FFmpeg 7+ (o 9 do usuario), com o video elementar cru numa entrada e o som noutra, o
    FFmpeg misturava mal as faixas (no teste, o som ficava 50 s atras da imagem dentro do arquivo; no show de 5 GB, o
    som inteiro foi gravado depois do video e o VLC e o Kodi tocavam sem som). Com horarios de verdade nas duas
    entradas ele mistura direito.
    """
    fps = plano.fps
    cmd_a = [ferr.ffmpeg, "-hide_banner", "-v", "error", "-y", "-copyts",
             "-fflags", "+genpts", "-r", "%d/%d" % (fps.numerator, fps.denominator),
             "-f", _ES_ENTRADA[filme.video.codec], "-i", "pipe:0", "-map", "0:0", "-c", "copy"]
    if filme.video.codec != "h264":
        cmd_a += ["-bsf:v", _bsf_video(plano)]
    cmd_a += ["-avoid_negative_ts", "disabled", "-f", "matroska", "pipe:1"]
    cmd_b = [ferr.ffmpeg, "-hide_banner", "-v", "error", "-y", "-copyts", "-f", "matroska", "-i", "pipe:0"]
    for arq in audios_mka:
        cmd_b += ["-i", arq]
    cmd_b += ["-map", "0:0"]
    for k in range(len(audios_mka)):
        cmd_b += ["-map", "%d:0" % (k + 1)]
    cmd_b += ["-c", "copy", "-disposition:v:0", "default"]
    for i, a in enumerate(filme.audios[:len(audios_mka)]):
        if a.idioma:
            cmd_b += ["-metadata:s:a:%d" % i, "language=" + a.idioma]
        cmd_b += ["-disposition:a:%d" % i, "default" if i == 0 else "0"]
    cmd_b += ["-max_muxing_queue_size", "100000", "-avoid_negative_ts", "disabled",
              "-metadata", "ETERNALCUT_FONTE=" + os.path.basename(filme.caminho),
              "-metadata", "ETERNALCUT_VERSAO=" + core.VERSAO_NUCLEO,
              "-metadata", "ETERNALCUT_PROPAGANDAS=" + ";".join(
                  "%s-%s" % (core.fmt_tempo(a.fim), core.fmt_tempo(b.ini))
                  for a, b in zip(plano.trechos, plano.trechos[1:])),
              "-f", "matroska", saida]
    return cmd_a, cmd_b


class _Cadeia:
    """Os dois FFmpeg de comando_juntar ligados (a saida do A e a entrada do B), com cara de um processo so."""

    def __init__(self, cmd_a, cmd_b):
        PIPE = subprocess.PIPE
        self.a = subprocess.Popen(cmd_a, stdin=PIPE, stdout=PIPE, stderr=PIPE, creationflags=core.CRIAR_SEM_JANELA)
        try:
            self.b = subprocess.Popen(cmd_b, stdin=self.a.stdout, stdout=subprocess.DEVNULL, stderr=PIPE,
                                      creationflags=core.CRIAR_SEM_JANELA)
        except BaseException:
            core.matar(self.a)
            raise
        self.a.stdout.close()                    # agora so o B le a saida do A (o fim do A chega ao B)
        self.stdin = self.a.stdin
        self._err = {"a": [], "b": []}
        self._t = [threading.Thread(target=lambda p=p, k=k: self._err[k].append(p.stderr.read()), daemon=True)
                   for k, p in (("a", self.a), ("b", self.b))]
        for t in self._t:
            t.start()

    def poll(self):
        return None if (self.a.poll() is None or self.b.poll() is None) else (self.a.returncode or self.b.returncode)

    @property
    def returncode(self):
        return self.poll()

    def wait(self, t=None):
        self.a.wait(t)
        self.b.wait(t)

    def matar(self):
        core.matar(self.a)
        core.matar(self.b)

    def erro(self):
        for t in self._t:
            t.join(5)
        txt = []
        for k in ("a", "b"):
            e = _texto_err(b"".join(self._err[k])).strip()
            if e:
                txt.append(e)
        return "\n".join(txt)[-3000:]

    def fechar(self):
        for f in (self.a.stdin, self.a.stderr, self.b.stderr):
            try:
                f.close()
            except Exception:
                pass


def _tipo_quadro(pacote):
    """1 = I, 2 = P, 3 = B (cabecalho de quadro do MPEG-1/2), 0 = nao achou."""
    j = pacote.find(b"\x00\x00\x01\x00")
    if j < 0 or j + 6 > len(pacote):
        return 0
    return (int.from_bytes(pacote[j + 4:j + 6], "big") >> 3) & 7


def gravar(ferr, filme, an, plano, saida, msg=None, prog=None, cancelar=None):
    """
    Grava o show sem as propagandas em `saida` (.mkv) e confere. Devolve as linhas da conferencia.
    O video do arquivo passa uma vez pelo programa: os pacotes escolhidos vao direto (byte a byte) para o FFmpeg
    que grava, com as emendas recodificadas no lugar certo; nada fica em arquivo temporario grande.
    """
    msg = msg or (lambda *_: None)
    etapa = core._etapas(prog)
    v = filme.video
    pasta = os.path.dirname(os.path.abspath(saida)) or "."
    core._espaco(pasta, int(plano.total_es * plano.duracao() / max(1.0, an.duracao) * 1.1))
    emendas = {}
    if plano.quadros_recodificados():
        msg(_t("Recodificando %d quadros nas emendas (%s, qualidade máxima)...") % (
            plano.quadros_recodificados(), "H.264" if v.codec == "h264" else "MPEG-2"))
        emendas = recodificar_emendas(ferr, filme, plano, msg, etapa(0, 8), cancelar)
    parcial = core.nome_parcial(saida)
    preparar_horarios(ferr, filme, plano)
    tmp_audio = tempfile.mkdtemp(prefix=".eternalcut-som-", dir=pasta)
    try:
        audios_mka = audios_do_show(ferr, filme, plano, tmp_audio, msg, etapa(8, 12), cancelar)
        return _gravar_video(ferr, filme, an, plano, saida, parcial, audios_mka, emendas, msg, etapa, cancelar)
    finally:
        shutil.rmtree(tmp_audio, ignore_errors=True)


def _gravar_video(ferr, filme, an, plano, saida, parcial, audios_mka, emendas, msg, etapa, cancelar):
    """A parte da gravacao que passa o video do arquivo pelo programa (ver gravar)."""
    v = filme.video
    prog_itens = []
    for j, tj in enumerate(plano.trechos):
        if (j, "cab") in emendas:
            prog_itens.append(("r", emendas[(j, "cab")]))
        if tj.copia:
            prog_itens.append(("c", set(tj.copia), max(tj.copia)))
        if (j, "cauda") in emendas:
            prog_itens.append(("r", emendas[(j, "cauda")]))
    tamanhos = an.pacotes[:, 3].astype(np.int64)
    ancora = _tipos(an.pacotes)
    cmd_a, cmd_b = comando_juntar(ferr, filme, plano, parcial, audios_mka)
    cmd_es = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", filme.caminho, "-map", "0:%d" % v.idx,
              "-c", "copy"] + _bsf_es(v) + ["-f", _ES_SAIDA[v.codec], "pipe:1"]
    msg(_t("Gravando o show sem as propagandas (vídeo copiado byte a byte)..."))
    try:
        mux = _Cadeia(cmd_a, cmd_b)
    except FileNotFoundError:
        raise ErroAnuncios(_t("FFmpeg não encontrado."))
    md5_copiados = []
    est = {"i": 0, "buf": bytearray(), "item": 0, "lidos": 0, "ult": 0.0, "fim": False, "tipo_ruim": None}
    andamento = etapa(12, 80)
    total = max(1, int(tamanhos.sum()))
    para = threading.Event()

    def escrever(b):
        mux.stdin.write(b)

    def avancar_r():
        while est["item"] < len(prog_itens) and prog_itens[est["item"]][0] == "r":
            escrever(prog_itens[est["item"]][1])
            est["item"] += 1
        if est["item"] >= len(prog_itens):
            est["fim"] = True
            para.set()

    avancar_r()

    def ao_ler(dados):
        if est["fim"]:
            return
        buf = est["buf"]
        buf += dados
        pos = 0
        n = len(tamanhos)
        while est["i"] < n and len(buf) - pos >= tamanhos[est["i"]]:
            i = est["i"]
            t = int(tamanhos[i])
            item = prog_itens[est["item"]] if est["item"] < len(prog_itens) else None
            if item is not None and item[0] == "c" and i in item[1]:
                pac = bytes(buf[pos:pos + t])
                tq = _tipo_quadro(pac) if v.codec in ("mpeg2video", "mpeg1video") else 0
                if tq in (1, 2, 3) and (tq != 3) != bool(ancora[i]) and est["tipo_ruim"] is None:
                    est["tipo_ruim"] = i
                escrever(pac)
                md5_copiados.append(hashlib.md5(pac).hexdigest())
                if i == item[2]:
                    est["item"] += 1
                    avancar_r()
            pos += t
            est["i"] += 1
            if est["fim"]:
                break
        del buf[:pos]
        est["lidos"] += pos
        agora = time.monotonic()
        if andamento and agora - est["ult"] > 0.3:
            est["ult"] = agora
            andamento(est["lidos"] / total)

    cancelar_es = _Ou(cancelar, para)
    try:
        try:
            rc, err = core.executar(cmd_es, ao_ler, cancelar_es, bloco=1 << 20)
        except core.Cancelado:
            if not est["fim"]:
                raise
            rc, err = 0, ""
        except OSError:                       # o FFmpeg que grava parou no meio (disco cheio, erro...)
            try:
                mux.wait(10)
            except Exception:
                pass
            raise ErroAnuncios(_t("O FFmpeg que grava o arquivo parou no meio:\n%s") % mux.erro())
        if rc != 0 and not est["fim"]:
            raise ErroAnuncios(_t("O FFmpeg não conseguiu ler o vídeo do arquivo:\n%s") % err.strip()[-2000:])
        if not est["fim"]:
            raise ErroAnuncios(_t("O vídeo do arquivo acabou antes do esperado (%d de %d pacotes).")
                               % (est["i"], len(tamanhos)))
        if est["tipo_ruim"] is not None:
            raise ErroAnuncios(_t("O pacote %d do vídeo não tem o tipo de quadro esperado (aviso para o desenvolvedor).")
                               % est["tipo_ruim"])
        mux.stdin.close()
        while mux.poll() is None:
            if cancelar is not None and cancelar.is_set():
                mux.matar()
                raise core.Cancelado()
            time.sleep(0.2)
        if mux.returncode != 0:
            raise ErroAnuncios(_t("O FFmpeg não conseguiu gravar o arquivo:\n%s") % mux.erro())
    except BaseException:
        mux.matar()
        try:
            mux.wait(10)
        except Exception:
            pass
        try:
            os.remove(parcial)
        except OSError:
            pass
        raise
    finally:
        mux.fechar()

    def conferir():
        return conferir_juncao(ferr, filme, an, plano, parcial, emendas, md5_copiados, msg,
                               etapa(80, 100), cancelar)
    return core._entregar(parcial, saida, conferir)


class _Ou:
    """Um "Event" que esta ligado se qualquer um dos dois estiver (para o executar parar o FFmpeg)."""
    def __init__(self, a, b):
        self.a, self.b = a, b

    def is_set(self):
        return (self.a is not None and self.a.is_set()) or self.b.is_set()


# ----------------------------------------------------------------- conferencia
def _framemd5(ferr, caminho, mapa, cancelar=None, copyts=True, bsf=(), codec="copy", entrada=None):
    """
    [(dts, pts, dur, tamanho, md5)] (em s) dos pacotes do fluxo `mapa`, sem decodificar (copia). codec = um PCM
    comum: o LPCM do disco desembalado (os pacotes como ficam no arquivo novo).
    """
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error"] + (["-copyts"] if copyts else []) + \
          (list(entrada) if entrada else ["-i", caminho]) + ["-map", mapa, "-c", codec] + list(bsf) + \
          ["-f", "framemd5", "pipe:1"]
    partes = []
    rc, err = core.executar(cmd, partes.append, cancelar, bloco=1 << 20)
    if rc != 0:
        raise ErroAnuncios(_t("Não consegui ler os pacotes de %s:\n%s") % (os.path.basename(caminho), err[-1500:]))
    tb = Fraction(1, 1000)
    out = []
    for l in b"".join(partes).decode("utf-8", "replace").splitlines():
        if l.startswith("#tb"):
            tb = Fraction(l.split(":", 1)[1].strip())
            continue
        if l.startswith("#") or not l.strip():
            continue
        c = [x.strip() for x in l.split(",")]
        try:
            out.append((int(c[1]) * float(tb), int(c[2]) * float(tb), int(c[3]) * float(tb), int(c[4]), c[5]))
        except (ValueError, IndexError):
            continue
    return out


def atraso_de_intercalacao(ferr, arquivo, cancelar=None):
    """
    Le os pacotes na ordem em que estao gravados no arquivo e devolve o maior "atraso": quanto um pacote de audio
    ou video ficou atras do maior horario ja gravado antes dele. Num arquivo bem intercalado e menos de 1 s; se uma
    faixa foi gravada inteira depois da outra (o que tirou o som no VLC e no Kodi), sao minutos.
    """
    cmd = [ferr.ffprobe, "-hide_banner", "-v", "error", "-show_entries",
           "packet=stream_index,pts_time", "-of", "csv=p=0", arquivo]
    if not ferr.ffprobe:
        return 0.0
    est = {"resto": b"", "maior": None, "atraso": 0.0}

    def ler(b):
        dados = est["resto"] + b
        linhas = dados.split(b"\n")
        est["resto"] = linhas.pop()
        for l in linhas:
            c = l.strip().split(b",")
            if len(c) < 2 or c[1] in (b"", b"N/A"):
                continue
            try:
                t = float(c[1])
            except ValueError:
                continue
            if est["maior"] is None or t > est["maior"]:
                est["maior"] = t
            else:
                est["atraso"] = max(est["atraso"], est["maior"] - t)
    rc, err = core.executar(cmd, ler, cancelar, bloco=1 << 20)
    if rc != 0:
        raise ErroAnuncios(_t("Não consegui ler a ordem dos pacotes do arquivo novo:\n%s") % err[-1500:])
    return est["atraso"]


def _psnr(a, b):
    x = np.frombuffer(a, np.uint8).astype(np.float32)
    y = np.frombuffer(b, np.uint8).astype(np.float32)
    mse = float(np.mean((x - y) ** 2))
    return 99.0 if mse <= 1e-9 else 10 * math.log10(255.0 ** 2 / mse)


def conferir_juncao(ferr, filme, an, plano, arquivo, emendas, md5_copiados, msg=None, prog=None, cancelar=None):
    """
    Confere o arquivo gravado:
      1. cada pacote de video copiado e identico ao do arquivo (MD5), na ordem, e cada quadro esta no horario certo
         (o do arquivo menos o deslocamento do seu trecho; o MKV guarda milissegundos);
      2. cada pacote de audio e identico ao do arquivo, na ordem, e no horario do arquivo menos o deslocamento do
         seu trecho (o audio fica exatamente sincronizado com o video em cada trecho);
      3. os quadros em volta de cada emenda, decodificados, sao identicos aos do arquivo (os copiados) ou ficam
         acima de 40 dB (os recodificados) - isso confere tambem que cada quadro aparece na ordem certa.
    """
    msg = msg or (lambda *_: None)
    v = filme.video
    tb = float(plano.tb)
    fd = 1.0 / float(plano.fps)
    linhas = []
    P = an.pacotes
    msg(_t("Conferindo os pacotes de vídeo do arquivo novo..."))
    # H.264: o MKV guarda os NAL com o tamanho na frente; lidos de volta no formato Annex B (o mesmo do fluxo que foi
    # copiado), os pacotes copiados tem de sair byte a byte iguais
    sai_v = _framemd5(ferr, arquivo, "0:v:0", cancelar, copyts=False, bsf=_bsf_es(v))
    if prog:
        prog(0.1)
    esperado = []          # (tipo, indice do pacote no arquivo ou None, horario certo no arquivo novo)
    v0 = getattr(plano, "v0", 0.0)
    for tj in plano.trechos:
        desl = tj.saida_ini - tj.ini + v0
        esperado += [("r", None, q * tb + desl) for q in sorted(tj.cab)]
        esperado += [("c", i, int(P[i, 1]) * tb + desl) for i in tj.copia]
        esperado += [("r", None, q * tb + desl) for q in sorted(tj.cauda)]
    if len(sai_v) != len(esperado):
        raise core.ErroConferencia(_t("O vídeo novo tem %d quadros; deveria ter %d.") % (len(sai_v), len(esperado)))
    k = 0
    pior = 0.0
    for (tipo, i, certo), (dts, pts, dur, tam, md5) in zip(esperado, sai_v):
        if tipo == "c":
            if md5 != md5_copiados[k]:
                raise core.ErroConferencia(_t("O pacote de vídeo copiado %d (%s) não ficou idêntico ao do arquivo.")
                                           % (i, core.fmt_tempo(int(P[i, 1]) * tb)))
            if tam != int(P[i, 3]):
                raise core.ErroConferencia(_t("O pacote de vídeo %d mudou de tamanho.") % i)
            k += 1
        pior = max(pior, abs(pts - certo))
    if pior > 0.0011:
        raise core.ErroConferencia(_t("Um quadro do vídeo novo ficou %.1f ms fora do horário certo.") % (pior * 1000))
    msg(_t("Conferindo se o som e a imagem estão bem misturados no arquivo..."))
    atraso = atraso_de_intercalacao(ferr, arquivo, cancelar)
    if atraso > 5.0:
        raise core.ErroConferencia(
            _t("O som e a imagem ficaram mal misturados no arquivo novo (um pedaço de uma faixa foi gravado %.0f s "
            "depois do lugar). Os players (VLC, Kodi) tocariam sem som ou pulando.") % atraso)
    linhas.append(_t("Vídeo: %d quadros; %d pacotes copiados idênticos ao arquivo (MD5) e %d quadros recodificados nas "
                  "emendas; todos no horário certo (diferença máxima %.1f ms, o MKV guarda milissegundos).")
                  % (len(esperado), k, plano.quadros_recodificados(), pior * 1000))
    # audio
    faixas = [(x, y, d + v0) for x, y, d in _faixas_audio(plano)]
    for n, a in enumerate(filme.audios):
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        msg(_t("Conferindo o áudio %d...") % (n + 1))
        pcm = core.pcm_para_mkv(a)
        ent, mapa = entrada_do_audio(filme, a) if pcm else (None, "0:%d" % a.idx)
        fonte = _framemd5(ferr, filme.caminho, mapa, cancelar, copyts=True, codec=pcm or "copy", entrada=ent)
        sai_a = _framemd5(ferr, arquivo, "0:a:%d" % n, cancelar, copyts=False)
        esp = []
        for dts, pts, dur, tam, md5 in fonte:
            meio = pts + dur / 2
            for j, (x, y, d) in enumerate(faixas):
                if x <= meio < y and (j > 0 or pts >= x - 0.0005):
                    esp.append((pts + d, md5))
                    break
        if len(esp) != len(sai_a):
            raise core.ErroConferencia(_t("O áudio %d tem %d pacotes; deveria ter %d.") % (n + 1, len(sai_a), len(esp)))
        pior_a = 0.0
        for (certo, md5), (dts, pts, dur, tam, md5s) in zip(esp, sai_a):
            if md5 != md5s:
                raise core.ErroConferencia(_t("Um pacote do áudio %d não ficou idêntico ao do arquivo (em %s).")
                                           % (n + 1, core.fmt_tempo(pts)))
            pior_a = max(pior_a, abs(pts - certo))
        if pior_a > 0.0011:
            raise core.ErroConferencia(_t("Um pacote do áudio %d ficou %.1f ms fora do horário certo.")
                                       % (n + 1, pior_a * 1000))
        linhas.append(_t("Áudio %d: %d pacotes copiados idênticos ao arquivo, cada um no lugar exato (sincronia com o "
                      "vídeo igual à do arquivo em cada trecho; diferença máxima %.1f ms).") % (n + 1, len(esp),
                                                                                         pior_a * 1000))
    if prog:
        prog(0.4)
    # quadros em volta das emendas
    msg(_t("Conferindo os quadros em volta de cada emenda..."))
    tff = (v.ordem_campos or "tt") in ("tt", "tb", "progressive", "unknown", "")
    menor, iguais, total_r = 99.0, 0, 0
    for j, tj in enumerate(plano.trechos):
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        desl = tj.saida_ini - tj.ini + v0
        qs = tj.quadros
        grupos = []
        n_cab = len(tj.cab)
        grupos.append(qs[:min(len(qs), n_cab + 3)])
        n_cauda = len(tj.cauda)
        fim = qs[max(0, len(qs) - n_cauda - 3):]
        if fim and fim[0] > grupos[0][-1]:
            grupos.append(fim)
        elif fim:
            grupos[0] = sorted(set(grupos[0]) | set(fim))
        for g in grupos:
            orig = _quadros_cheios(ferr, filme.caminho, v.idx, [q * tb for q in g], cancelar, tb=plano.tb, fd=fd)
            novo = _quadros_cheios(ferr, arquivo, 0, [q * tb + desl for q in g], cancelar, tb=Fraction(1, 1000),
                                   fd=fd, copyts=True)
            for q, a_, b_ in zip(g, orig, novo):
                if q in tj.cab or q in tj.cauda:
                    if q == tj.campo_cab:
                        a_ = _consertar_campos(a_, v.largura, v.altura, False, tff)
                    elif q == tj.campo_cauda:
                        a_ = _consertar_campos(a_, v.largura, v.altura, True, tff)
                    p = _psnr(a_, b_)
                    total_r += 1
                    menor = min(menor, p)
                    if p < 38.0:
                        raise core.ErroConferencia(
                            _t("O quadro recodificado de %s ficou diferente demais do original (%.1f dB).")
                            % (core.fmt_tempo(q * tb), p))
                else:
                    if hashlib.md5(a_).digest() != hashlib.md5(b_).digest():
                        raise core.ErroConferencia(
                            _t("O quadro copiado de %s não ficou idêntico ao original depois da emenda.")
                            % core.fmt_tempo(q * tb))
                    iguais += 1
        if prog:
            prog(0.4 + 0.6 * (j + 1) / len(plano.trechos))
    linhas.append(_t("Som e imagem bem misturados no arquivo (o maior atraso entre as faixas é de %.1f s): os players "
                  "tocam os dois juntos.") % atraso)
    linhas.append(_t("Emendas: %d quadros copiados em volta delas decodificam idênticos ao arquivo%s.") % (
        iguais, (_t("; os %d recodificados ficaram a %.1f dB ou mais do original (acima de 40 dB não se vê diferença)")
                 % (total_r, menor)) if total_r else ""))
    return linhas


# ----------------------------------------------------------------- autoteste com o FFmpeg da pessoa
def autoteste(ferr, pasta=None, codec="mpeg2video"):
    """
    Grava uma "gravacao de TV" pequena (MPEG-PS: 5 s de show + 20 s de propaganda + 5 s de show, MPEG-2 entrelacado e
    AC3, como um gravador de DVD) e passa por TODO o caminho com o FFmpeg instalado: leitura, horarios que faltam,
    releitura das fronteiras, recodificacao das emendas, gravacao e conferencia. Devolve um texto curto; erro = excecao.
    Assim um FFmpeg novo que mudou alguma opcao aparece no autoteste, antes de ler um arquivo de 3 GB.
    """
    tmp = tempfile.mkdtemp(prefix="eternalcut-autoteste-tv-", dir=pasta)
    try:
        arq = os.path.join(tmp, "tv.mpg" if codec != "h264" else "tv.mp4")
        fps = "30000/1001"
        # 5 s de show + 20 s de propaganda + 5 s de show: a propaganda passa dos 10 s em que o FFmpeg ainda segura as
        # faixas para misturar, entao uma mistura ruim (som gravado longe da imagem) aparece na conferencia
        filt = ("[0:v]eq=brightness=-0.3,trim=end_frame=150,setpts=N/FRAME_RATE/TB[v0];"
                "[1:v]trim=end_frame=600,setpts=N/FRAME_RATE/TB[v1];"
                "[2:v]eq=brightness=-0.3,trim=end_frame=150,setpts=N/FRAME_RATE/TB[v2];"
                "[3:a]atrim=end_sample=240240[a0];[4:a]atrim=end_sample=960960[a1];[5:a]atrim=end_sample=240240[a2];"
                "[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[vc][a];[vc]setfield=tff[v]")
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y",
               "-f", "lavfi", "-i", "testsrc2=s=720x480:r=%s:d=6" % fps,
               "-f", "lavfi", "-i", "color=c=0xE8E070:s=720x480:r=%s:d=21" % fps,
               "-f", "lavfi", "-i", "testsrc2=s=720x480:r=%s:d=6" % fps,
               "-f", "lavfi", "-i", "sine=f=440:r=48000:d=6", "-f", "lavfi", "-i", "sine=f=880:r=48000:d=21",
               "-f", "lavfi", "-i", "sine=f=440:r=48000:d=6",
               "-filter_complex", filt, "-map", "[v]", "-map", "[a]"]
        if codec == "h264":
            cmd += ["-c:v", "libx264", "-preset", "veryfast", "-profile:v", "baseline",
                    "-x264-params", "keyint=36:min-keyint=36:scenecut=0:bframes=0", "-c:a", "aac", "-b:a", "128k",
                    arq]
        else:
            cmd += ["-c:v", "mpeg2video", "-b:v", "5M", "-maxrate", "8M", "-bufsize", "1835k", "-g", "18", "-bf",
                    "2", "-sc_threshold", "1000000000", "-flags", "+ilme+ildct",
                    "-c:a", "ac3", "-b:a", "192k", "-f", "vob", arq]
        rc, err = core.executar(cmd)
        if rc != 0:
            raise ErroAnuncios(_t("Não consegui gerar o vídeo de teste:\n%s") % err[-1500:])
        filme = core.sondar(arq, ferr)
        an = ler_arquivo(ferr, filme)
        q = an.quadros_t
        bl = Bloco(ini=float(q[150]), fim=float(q[750]), certeza="manual")
        an.blocos = [bl]
        afinar_fronteiras(ferr, filme, an)
        if abs(bl.ini - q[150]) > 1e-3 or abs(bl.fim - q[750]) > 1e-3:
            raise ErroAnuncios(_t("A releitura das fronteiras errou o quadro (%.3f / %.3f).") % (bl.ini, bl.fim))
        plano = planejar_juncao(an, filme, trechos_do_show(an), "exato")
        linhas = gravar(ferr, filme, an, plano, os.path.join(tmp, "show.mkv"))
        return _t("%d quadros recodificados; %s") % (plano.quadros_recodificados(), linhas[-1][:60])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
