# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_metricas.py - o que e medido em cada fonte (e entre as fontes).

Todas as fontes sao medidas NOS MESMOS QUADROS do clipe (os horarios vem do mapa da localizacao), entao a
diferenca entre elas e a copia, nao a cena.

Por fonte (na resolucao do proprio arquivo)
  * Tecnico: codec, perfil, resolucao codificada, proporcao do pixel, qps, varredura, cores, BITRATE DO TRECHO (pela
    lista de pacotes), bits por pixel e "bits por pixel equivalentes a MPEG-2" (codecs mais novos fazem mais com
    menos bits; o fator e aproximado e esta na tabela EFICIENCIA).
  * Area util: barras pretas (letterbox/pillarbox) pela uniao do que aparece em varios quadros.
  * Blocos: diferenca entre pixels vizinhos nas bordas da grade 8x8 do codec, comparada com as outras posicoes
    (0% = sem degrau nas bordas; 20%+ = blocos visiveis). Um padrao periodico FORA da grade do codec denuncia blocos
    de uma compressao anterior que foi ampliada (indicio forte de upscale de um arquivo ja comprimido).
  * Ruido: metodo de Immerkaer (laplaciano) so nas partes lisas da imagem.
  * Espectro sem referencia: um "penhasco" no espectro (a energia cai de repente e fica num piso) = imagem
    ampliada; a frequencia do penhasco da a resolucao de origem.
  * Movimento: quadros repetidos (cadencia), quadros MESCLADOS (mistura de dois quadros: conversao PAL<->NTSC mal
    feita), entrelacamento (idet do FFmpeg): entrelacado de verdade, progressivo, telecine, ou PENTE queimado num
    arquivo progressivo.
  * Niveis: pretos esmagados e brancos estourados; saturacao.

Entre as fontes (numa tela comum, depois de alinhar a geometria)
  * REGISTRO: escala e deslocamento de cada fonte (Gauss-Newton em piramide, com ganho/brilho), na resolucao da
    maior fonte (ate 1080 linhas). Da: quanto da imagem cada fonte mostra (uma corta as laterais, outra nao) e se a
    PROPORCAO declarada no arquivo esta errada (ex.: AVI 720x576 com pixel quadrado = 5:4 em vez de 4:3).
  * DETALHE VERDADEIRO por faixa de frequencia (em linhas de TV por altura da imagem): o espectro cruzado entre as
    fontes separa o que e da cena (aparece nas outras copias) do que e ruido/artefato (so aquela copia tem). Com 3
    ou mais fontes, usa o "chapeu de tres cantos" (|G_ij||G_ik|/|G_jk|); sempre, o limite inferior |G_ij|^2/P_j
    com a melhor parceira. Detalhe que nenhuma outra fonte tem fica como "nao verificavel" (pode ser real - um
    scan novo do filme - ou inventado - IA).
  * Logo/marca d'agua: bordas que ficam paradas na tela em quase todos os quadros so naquela fonte.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

import EternalQuality_core as core
from EternalQuality_idioma import _t

# Fator aproximado "quanto este codec rende por bit, comparado ao MPEG-2" (so para dar uma ideia; a imagem
# medida e o que decide).
EFICIENCIA = {"mpeg2video": 1.0, "mpeg1video": 0.8, "mpeg4": 1.35, "msmpeg4v3": 1.15, "msmpeg4v2": 1.05,
              "msmpeg4v1": 1.0, "wmv1": 1.05, "wmv2": 1.15, "wmv3": 1.6, "vc1": 1.7, "h263": 1.05,
              "flv1": 1.05, "h264": 2.0, "hevc": 2.8, "vp8": 1.8, "vp9": 2.7, "av1": 3.4, "rv40": 1.7,
              "rv30": 1.4, "theora": 1.5, "svq3": 1.5, "dvvideo": 0.45, "mjpeg": 0.35, "prores": 0.3,
              "dnxhd": 0.3, "cinepak": 0.4, "indeo5": 0.8, "indeo3": 0.5}
SEM_PERDA = {"ffv1", "huffyuv", "ffvhuff", "utvideo", "magicyuv", "rawvideo", "lagarith", "png", "qtrle",
             "zlib", "mszh", "v210", "v410", "r210", "yuv4"}

# Faixas de frequencia para o detalhe, em linhas de TV por altura da imagem (TVL/PH = 2 x ciclos por altura)
FAIXAS_TVL = (40, 80, 120, 160, 200, 240, 280, 320, 360, 400, 450, 500, 560, 640, 720, 820, 940, 1080, 1300,
              1600, 2160)


@dataclass
class Participante:
    fonte: object
    area: tuple
    mapa: object
    letra: str = "A"
    trecho: tuple = (0.0, 0.0)
    # preenchidos pela analise
    tec: dict = field(default_factory=dict)
    mov: dict = field(default_factory=dict)
    nat: dict = field(default_factory=dict)
    tela: dict = field(default_factory=dict)
    progressivo: bool = True       # conteudo progressivo (nao precisa desentrelacar para comparar)
    momentos: list = field(default_factory=list)   # quadros escolhidos (tempo na fonte)

    @property
    def nome(self):
        return self.fonte.nome


# ================================================================== tecnico
def tecnico(ferr, p, cancelar=None):
    f, v = p.fonte, p.fonte.video
    t0, t1 = p.trecho
    pk = core.pacotes_video(ferr, f, t0, t1, cancelar)
    x0, y0, x1, y1 = p.area
    aw, ah = x1 - x0, y1 - y0
    fps = v.fps_f
    br = pk["bitrate"] if pk["pacotes"] else (v.bitrate_declarado or 0)
    bpp = br / max(1.0, v.largura * v.altura * fps)
    efic = EFICIENCIA.get(v.codec, 1.2)
    sar = float(v.sar) if v.sar else 1.0
    dar_ativa = aw * sar / max(1, ah)
    suspeito = (abs(v.largura - 720) <= 16 or v.largura in (704, 352)) and v.altura in (480, 486, 576, 288, 240) \
        and (v.sar is None or v.sar == 1)
    out = {
        "codec": v.codec, "nome_codec": core.NOMES_CODEC.get(v.codec, v.codec.upper()), "perfil": v.perfil,
        "largura": v.largura, "altura": v.altura, "sar": sar, "dar": v.dar, "fps": fps,
        "pix_fmt": v.pix_fmt, "subamostragem": v.subamostragem, "bits": v.bits,
        "campos": v.campos, "faixa": v.cor_faixa or ("tv" if v.faixa_limitada else "pc"),
        "matriz": v.cor_matriz, "transferencia": v.cor_transferencia,
        "hdr": v.cor_transferencia in ("smpte2084", "arib-std-b67"),
        "bitrate": br, "bitrate_medido": bool(pk["pacotes"]), "gop": pk["gop"], "n_chaves": len(pk["chaves"]),
        "bpp": bpp, "bpp_eq": bpp * efic, "eficiencia": efic, "sem_perda": v.codec in SEM_PERDA,
        "area": [x0, y0, x1, y1], "area_wh": [aw, ah], "area_frac": aw * ah / float(max(1, v.largura * v.altura)),
        "dar_ativa": dar_ativa, "proporcao_suspeita": bool(suspeito),
        "barras": _descrever_barras(p.area, v.largura, v.altura),
        "assinaturas": list(f.assinaturas), "duracao_trecho": t1 - t0, "tamanho_arquivo": f.tamanho,
    }
    return out


def _descrever_barras(area, w, h):
    x0, y0, x1, y1 = area
    lados = []
    if y0 > 0.04 * h or (h - y1) > 0.04 * h:
        lados.append(_t("faixas em cima/embaixo (%d + %d px)") % (y0, h - y1))
    if x0 > 0.04 * w or (w - x1) > 0.04 * w:
        lados.append(_t("faixas nas laterais (%d + %d px)") % (x0, w - x1))
    return "; ".join(lados)


# ================================================================== movimento (cadencia, mesclas, entrelacamento)
RE_IDET_MULTI = re.compile(r"Multi frame detection:\s*TFF:\s*(\d+)\s*BFF:\s*(\d+)\s*Progressive:\s*(\d+)\s*"
                           r"Undetermined:\s*(\d+)")
RE_IDET_REP = re.compile(r"Repeated Fields:\s*Neither:\s*(\d+)\s*Top:\s*(\d+)\s*Bottom:\s*(\d+)")


def idet(ferr, fonte, t, dur, cancelar=None):
    """Deteccao de entrelacamento do FFmpeg (filtro idet) num trecho: contagens TFF/BFF/progressivo/indefinido."""
    ped, tl = fonte.pedaco_em(t)
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-v", "info"] + list(ped.entrada)
    if tl > 0.0005:
        cmd += ["-ss", "%.6f" % tl]
    cmd += ["-t", "%.3f" % dur, "-i", ped.url, "-map", ped.mapa, "-an", "-sn", "-dn", "-vf", "idet",
            "-f", "null", "-"]
    rc, _, err = core.rodar(cmd, cancelar)
    m = None
    for m in RE_IDET_MULTI.finditer(err):
        pass
    r = None
    for r in RE_IDET_REP.finditer(err):
        pass
    if not m:
        return None
    tff, bff, prog, ind = (int(x) for x in m.groups())
    nei, top, bot = (int(x) for x in r.groups()) if r else (0, 0, 0)
    return {"tff": tff, "bff": bff, "prog": prog, "indef": ind, "rep_nenhum": nei, "rep_cima": top, "rep_baixo": bot}


def _rms(a):
    return float(np.sqrt(np.mean(a * a)))


def analisar_cadencia(q, fps):
    """
    q: (n, h, w) uint8 quadros seguidos (ja na taxa de exibicao, campos separados se entrelacado).
    Devolve quadros repetidos, quadros mesclados e a taxa de imagens unicas por segundo.
    """
    q = q.astype(np.float32)
    n = len(q)
    if n < 6:
        return {"n": n}
    d = np.array([_rms(q[i] - q[i - 1]) for i in range(1, n)])
    movimento = np.median(d[d > 1.0]) if (d > 1.0).any() else 0.0
    rep = d < max(0.7, 0.06 * movimento)
    mesclas, testados, alfas = 0, 0, []
    for i in range(1, n - 1):
        a, c, b = q[i - 1], q[i], q[i + 1]
        dab = _rms(a - b)
        if dab < 8.0 or rep[i - 1] or rep[i]:
            continue
        testados += 1
        ab = a - b
        alfa = float(np.sum((c - b) * ab) / max(1e-6, np.sum(ab * ab)))
        e = _rms(c - (alfa * a + (1 - alfa) * b))
        dmin = min(_rms(c - a), _rms(c - b))
        if 0.2 <= alfa <= 0.8 and e < 0.35 * dmin and e < 4.0:
            mesclas += 1
            alfas.append(alfa)
    frac_rep = float(rep.mean())
    return {"n": n, "fps_lido": fps, "repetidos": frac_rep, "unicos_por_s": fps * (1.0 - frac_rep),
            "mesclados": (mesclas / testados) if testados >= 5 else 0.0, "testados_mescla": testados,
            "movimento": float(movimento)}


def movimento(ferr, p, cancelar=None, dur=8.0):
    """
    Trecho de ~8 s do meio do clipe: varredura (idet), repeticoes, mesclas e quantos INSTANTES de movimento
    diferentes a copia mostra por segundo (25 num filme PAL; 50 num video entrelacado de TV; 25 num video
    entrelacado que foi "desentrelacado" juntando os campos).
    """
    f, v = p.fonte, p.fonte.video
    t0, t1 = p.trecho
    dur = max(2.0, min(dur, (t1 - t0) * 0.5))
    tc = (t0 + t1) / 2 - dur / 2
    out = {"t": tc, "dur": dur}
    det = idet(ferr, f, tc, dur, cancelar)
    out["idet"] = det
    entrelacado_conteudo = False
    pente = False
    telecine = False
    frac_inter = 0.0
    if det:
        inter = det["tff"] + det["bff"]
        total = max(1, inter + det["prog"])
        rep = det["rep_cima"] + det["rep_baixo"]
        frac_inter = inter / float(total)
        out["frac_entrelacado"] = frac_inter
        if rep > 0.12 * max(1, rep + det["rep_nenhum"]) and frac_inter > 0.15:
            telecine = True
        elif frac_inter > 0.3:
            entrelacado_conteudo = True
            if not v.entrelacado_declarado and v.codec not in ("mpeg2video", "dvvideo"):
                pente = True       # arquivo "progressivo" com a imagem entrelacada: pente queimado
            elif not v.entrelacado_declarado and v.codec == "mpeg2video" and v.altura not in (480, 486, 576, 1080):
                pente = True
    out["entrelacado_conteudo"] = entrelacado_conteudo
    out["telecine"] = telecine
    out["pente"] = pente
    p.progressivo = not entrelacado_conteudo and not telecine
    # quadros pequenos para a cadencia: no conteudo entrelacado, um quadro por CAMPO (bwdif send_field), so para as
    # mesclas; os instantes por segundo vem do idet (campos de um mesmo quadro de filme sao o mesmo instante)
    x0, y0, x1, y1 = p.area
    aw, ah = x1 - x0, y1 - y0
    h_out = 144
    w_out = max(16, int(round(h_out * aw * (float(v.sar) if v.sar else 1.0) / max(1, ah) / 2)) * 2)
    por_campo = entrelacado_conteudo or telecine
    deint = "bwdif=mode=send_field:parity=auto:deint=all" if por_campo else None
    vf = core.cadeia(crop=(x0, y0, aw, ah), escala=(w_out, h_out), flags="area", extra_antes=deint)
    fps = v.fps_f * (2 if por_campo else 1)
    n = int(dur * fps) + 2
    q, ts = core.ler_quadros(ferr, f, tc, n, vf=vf, tamanho=(w_out, h_out), cancelar=cancelar, tempos=False,
                             limite_s=dur + 0.2)
    if q is not None:
        cad = analisar_cadencia(q, fps)
        out.update(cad)
        if por_campo:
            # instantes por segundo pelo idet: quadros entrelacados com movimento valem 2 instantes
            out["repetidos"] = 0.0
            out["unicos_por_s"] = v.fps_f * (1.0 + (frac_inter if not telecine else -0.2))
    # texto da varredura
    if pente:
        out["varredura"] = _t("progressivo com PENTE (entrelaçamento queimado na imagem)")
    elif telecine:
        out["varredura"] = _t("telecine (filme em 29,97 qps com campos repetidos)")
    elif entrelacado_conteudo:
        out["varredura"] = _t("entrelaçado em %d%% dos quadros com movimento (partes em vídeo, %s campos/s)") % (
            round(frac_inter * 100), core.num(v.fps_f * 2, 2 if v.fps_f % 1 else 0))
    elif v.entrelacado_declarado:
        out["varredura"] = _t("progressivo (marcado como entrelaçado, mas a imagem é de quadros inteiros)")
    else:
        out["varredura"] = "progressivo"
    return out


# ================================================================== medidas na resolucao nativa
def _y_uv(dados, w, h):
    """Quadro yuv420p (bytes) -> (Y, U, V) uint8."""
    cw, ch = (w + 1) // 2, (h + 1) // 2
    y = dados[:w * h].reshape(h, w)
    u = dados[w * h:w * h + cw * ch].reshape(ch, cw)
    vv = dados[w * h + cw * ch:w * h + 2 * cw * ch].reshape(ch, cw)
    return y, u, vv


def perfis_blocos(Y, area, entrelacado=False):
    """
    Perfil da diferenca entre colunas (e linhas) vizinhas, indexado pela posicao ABSOLUTA no quadro codificado
    (a grade do codec comeca no pixel 0). Somado em varios quadros, mostra os degraus nas bordas de bloco.
    """
    x0, y0, x1, y1 = area
    m = 4
    reg = Y[y0 + m:y1 - m, x0 + m:x1 - m].astype(np.float32)
    if reg.shape[0] < 32 or reg.shape[1] < 32:
        return None
    dx = np.abs(np.diff(reg, axis=1)).mean(axis=0)           # fronteira entre coluna c e c+1 (absoluta)
    col = np.zeros(Y.shape[1], np.float64)
    col[x0 + m:x0 + m + len(dx)] = dx
    if entrelacado:
        dys = []
        for campo in (0, 1):
            r = reg[campo::2]
            dys.append(np.abs(np.diff(r, axis=0)).mean(axis=1))
        n = min(len(dys[0]), len(dys[1]))
        dy = (dys[0][:n] + dys[1][:n]) / 2
        lin = np.zeros(Y.shape[0] // 2 + 1, np.float64)
        base = (y0 + m) // 2
        lin[base:base + n] = dy
    else:
        dy = np.abs(np.diff(reg, axis=0)).mean(axis=1)
        lin = np.zeros(Y.shape[0], np.float64)
        lin[y0 + m:y0 + m + len(dy)] = dy
    return col, lin


def nota_blocos(perfil, periodo=8):
    """Excesso medio de degrau na fronteira da grade (0 = nenhum; 0,25 = 25% mais degrau que fora da grade)."""
    p = np.asarray(perfil, dtype=np.float64)
    idx = np.nonzero(p > 0)[0]
    if len(idx) < 4 * periodo:
        return 0.0
    fases = (idx + 1) % periodo
    # mediana (e nao media) por fase: uma borda forte que por acaso cai na grade (um logo, uma legenda) nao vira
    # "bloco"
    medias = np.array([np.median(p[idx[fases == k]]) for k in range(periodo)])
    outras = np.median(medias[1:])
    if outras <= 1e-6:
        return 0.0
    return float(max(0.0, medias[0] / outras - 1.0))


def padrao_herdado(perfil, grade=8):
    """
    Procura um degrau PERIODICO que nao e o da grade do codec (periodo 6 a 48 px): blocos de uma compressao
    anterior que foi ampliada (ou cortada fora da grade). Devolve (periodo, forca) ou None.
    """
    p = np.asarray(perfil, dtype=np.float64)
    idx = np.nonzero(p > 0)[0]
    if len(idx) < 128:
        return None
    p = p[idx[0]:idx[-1] + 1]
    k = 15
    tend = np.convolve(p, np.ones(k) / k, mode="same")
    r = (p - tend)[k:-k]
    if len(r) < 96 or np.std(r) < 1e-6:
        return None
    r = r * np.hanning(len(r))
    F = np.abs(np.fft.rfft(r))
    f = np.fft.rfftfreq(len(r))
    ok = (f >= 1 / 48.0) & (f <= 1 / 6.0)
    for h in range(1, grade // 2 + 1):            # tira a grade do proprio codec e as harmonicas
        ok &= np.abs(f - h / float(grade)) > 1.5 / len(r)
    if not ok.any():
        return None
    base = np.median(F[ok])
    i = int(np.argmax(np.where(ok, F, 0)))
    forca = float(F[i] / max(base, 1e-9))
    if forca < 9.0:
        return None
    return (1.0 / f[i], forca)


def ruido(Y, area, entrelacado=False):
    """Desvio do ruido (niveis de 8 bits) pelo metodo de Immerkaer nas partes lisas (sem pretos/brancos cortados)."""
    x0, y0, x1, y1 = area
    m = 6
    I = Y[y0 + m:y1 - m, x0 + m:x1 - m].astype(np.float32)
    if entrelacado:
        I = I[0::2]
    if I.shape[0] < 16 or I.shape[1] < 16:
        return None
    c = (I[:-2, :-2] - 2 * I[:-2, 1:-1] + I[:-2, 2:] - 2 * I[1:-1, :-2] + 4 * I[1:-1, 1:-1] - 2 * I[1:-1, 2:] +
         I[2:, :-2] - 2 * I[2:, 1:-1] + I[2:, 2:])
    gx = np.abs(I[1:-1, 2:] - I[1:-1, :-2])
    gy = np.abs(I[2:, 1:-1] - I[:-2, 1:-1])
    g = gx + gy
    meio = I[1:-1, 1:-1]
    ok = (meio > 22) & (meio < 230)
    if ok.sum() < 500:
        return None
    lim = np.percentile(g[ok], 25)
    sel = ok & (g <= lim)
    if sel.sum() < 300:
        return None
    return float(math.sqrt(math.pi / 2.0) / 6.0 * np.mean(np.abs(c[sel])))


def espectros_1d(Y, area, n_fft, entrelacado=False):
    """Espectro medio (|FFT|^2, janela de Hann, Welch) das linhas e das colunas da area util."""
    x0, y0, x1, y1 = area
    m = 4
    I = Y[y0 + m:y1 - m, x0 + m:x1 - m].astype(np.float32)
    if entrelacado:
        Iv = I[0::2]
    else:
        Iv = I
    out = []
    for M, eixo in ((I, 1), (Iv, 0)):
        L = M.shape[eixo]
        N = min(n_fft, 1 << int(math.floor(math.log2(max(16, L)))))
        if L < 32:
            out.append(None)
            continue
        jan = np.hanning(N).astype(np.float32)
        acc = np.zeros(N // 2 + 1)
        cont = 0
        passo = N // 2
        linhas = M if eixo == 1 else M.T
        linhas = linhas[::2] if len(linhas) > 200 else linhas
        for ini in range(0, L - N + 1, passo):
            seg = linhas[:, ini:ini + N]
            seg = seg - seg.mean(axis=1, keepdims=True)
            F = np.fft.rfft(seg * jan, axis=1)
            acc += (np.abs(F) ** 2).sum(axis=0)
            cont += len(seg)
        out.append((acc / max(1, cont), N))
    return out


def corte_espectral(espectro):
    """
    Penhasco no espectro (imagem ampliada): ajusta a queda natural (reta em dB x log f) entre 0,03 e 0,12 ciclo/px e
    procura onde a energia cai 12 dB abaixo dela e nao volta mais. Devolve (f_corte, inclinacao_db) - f_corte 0,5 =
    sem penhasco (resolucao cheia); inclinacao = dB perdidos de 0,8*fc a 1,2*fc (grande = corte digital abrupto).
    """
    if espectro is None:
        return 0.5, 0.0
    P, N = espectro
    f = np.arange(len(P)) / float(N)
    L = 10 * np.log10(np.maximum(P, 1e-12))
    # suaviza (1/12 de oitava), sem as harmonicas da grade de blocos
    ok = f > 0.01
    for h in (1, 2, 3, 4):
        ok &= np.abs(f - h / 8.0) > 1.5 / N
    fs, Ls = f[ok], L[ok]
    if len(fs) < 20:
        return 0.5, 0.0
    lf = np.log10(fs)
    Lsm = np.array([np.median(Ls[np.abs(lf - x) <= 0.035]) for x in lf])
    faixa = (fs >= 0.03) & (fs <= 0.12)
    if faixa.sum() < 4:
        return 0.5, 0.0
    coef = np.polyfit(lf[faixa], Lsm[faixa], 1)
    inc = min(coef[0], -10.0)                        # a queda natural nunca e menor que ~10 dB/decada
    tend = Lsm[faixa].mean() + inc * (lf - lf[faixa].mean())
    R = Lsm - tend
    abaixo = R < -12.0
    fc = 0.5
    for i in range(len(fs)):
        if fs[i] > 0.1 and abaixo[i] and abaixo[i:].mean() >= 0.85:
            fc = float(fs[i])
            break

    def em(x):
        return float(np.interp(math.log10(max(1e-3, min(0.5, x))), lf, R))
    inclinacao = em(0.8 * fc) - em(min(0.5, 1.2 * fc)) if fc < 0.45 else 0.0
    return fc, inclinacao


def niveis(Y, U, V, area, limitada=True):
    x0, y0, x1, y1 = area
    m = 4
    I = Y[y0 + m:y1 - m, x0 + m:x1 - m]
    preto = 16 if limitada else 0
    branco = 235 if limitada else 255
    u = U[(y0 + m) // 2:(y1 - m) // 2, (x0 + m) // 2:(x1 - m) // 2].astype(np.float32) - 128
    v = V[(y0 + m) // 2:(y1 - m) // 2, (x0 + m) // 2:(x1 - m) // 2].astype(np.float32) - 128
    return {"preto": float((I <= preto + 1).mean()), "branco": float((I >= branco - 1).mean()),
            "media": float(I.mean()), "contraste": float(I.std()),
            "saturacao": float(np.sqrt(u * u + v * v).mean()) if u.size else 0.0}


# ================================================================== tela comum: reamostrar e registrar
def _pad(Y, P=48):
    return np.pad(Y.astype(np.float32), P, mode="edge"), P


def reamostrar(Yp, P, geo, W, H, filtro=Image.Resampling.BICUBIC):
    """
    Leva a imagem da fonte para a tela comum W x H. geo = (ax, bx, ay, by): o centro do pixel (x, y) da tela fica
    no ponto (ax*x + bx, ay*y + by) da fonte (coordenadas de centro de pixel). Yp = imagem com margem P.
    """
    ax, bx, ay, by = geo
    # bordas da tela em coordenadas de borda da fonte (Pillow): X_borda = X_centro + 0,5
    X0 = bx - 0.5 * ax + 0.5 + P
    X1 = bx + (W - 0.5) * ax + 0.5 + P
    Y0 = by - 0.5 * ay + 0.5 + P
    Y1 = by + (H - 0.5) * ay + 0.5 + P
    h, w = Yp.shape
    X0c, X1c = max(0.0, X0), min(float(w), X1)
    Y0c, Y1c = max(0.0, Y0), min(float(h), Y1)
    if X1c - X0c < 2 or Y1c - Y0c < 2:
        return np.zeros((H, W), np.float32)
    if (X0c, X1c, Y0c, Y1c) == (X0, X1, Y0, Y1):
        im = Image.fromarray(Yp, mode="F").resize((W, H), filtro, box=(X0, Y0, X1, Y1))
        return np.asarray(im, dtype=np.float32)
    # a caixa passou da margem (registro muito fora): reamostra o que existe e completa com a borda
    xa = int(math.ceil((X0c - X0) / ax))
    xb = W - int(math.ceil((X1 - X1c) / ax))
    ya = int(math.ceil((Y0c - Y0) / ay))
    yb = H - int(math.ceil((Y1 - Y1c) / ay))
    out = np.zeros((H, W), np.float32)
    if xb - xa < 2 or yb - ya < 2:
        return out
    box = (X0 + xa * ax, Y0 + ya * ay, X0 + xb * ax, Y0 + yb * ay)
    im = Image.fromarray(Yp, mode="F").resize((xb - xa, yb - ya), filtro, box=box)
    out[ya:yb, xa:xb] = np.asarray(im, dtype=np.float32)
    return out


def _suavizar(a, s=0.8):
    """Desfoque gaussiano pequeno (separavel)."""
    r = max(1, int(math.ceil(3 * s)))
    x = np.arange(-r, r + 1, dtype=np.float32)
    k = np.exp(-(x * x) / (2 * s * s))
    k /= k.sum()
    b = np.apply_along_axis(lambda m: np.convolve(m, k, mode="same"), 1, a)
    return np.apply_along_axis(lambda m: np.convolve(m, k, mode="same"), 0, b)


def _passa_banda(a):
    """Imagem para o registro: tira a iluminacao (passa-alta suave) e normaliza o contraste."""
    lo = _suavizar(a, 6.0)
    hp = _suavizar(a, 1.0) - lo
    return hp / max(1e-3, float(np.std(hp)))


def registrar(ref_imgs, src_imgs, geo0, W, H, cancelar=None):
    """
    Gauss-Newton em piramide: acha geo = (ax, bx, ay, by) da fonte que leva as imagens dela (src_imgs, com margem)
    a coincidir com as imagens da referencia ja na tela (ref_imgs, W x H). Devolve (geo, correlacao final).
    """
    geo = np.array(geo0, dtype=np.float64)
    corr = 0.0
    for H_n in (144, 288, 576):
        if H_n > H * 1.01 and H_n != 144:
            break
        f = H / float(min(H_n, H))
        Wn, Hn = int(round(W / f)), int(round(H / f))
        if Wn < 32 or Hn < 24:
            continue
        refs, grads = [], []
        for r in ref_imgs:
            im = Image.fromarray(r.astype(np.float32), mode="F").resize((Wn, Hn), Image.Resampling.BOX)
            rb = _passa_banda(np.asarray(im, dtype=np.float32))
            refs.append(rb)
            grads.append(np.gradient(rb))
        # coordenadas da tela reduzida -> tela cheia: x_cheia = (x+0.5)*f - 0.5
        xs = (np.arange(Wn) + 0.5) * f - 0.5
        ys = (np.arange(Hn) + 0.5) * f - 0.5
        X, Yy = np.meshgrid(xs, ys)
        borda = 8
        msk = np.zeros((Hn, Wn), bool)
        msk[borda:-borda, borda:-borda] = True
        for it in range(15):
            if cancelar is not None and cancelar.is_set():
                raise core.Cancelado()
            # geo reduzida: o pixel (xr, yr) reduzido fica em ax*(x_cheia)+bx
            geo_r = (geo[0] * f, geo[0] * (0.5 * f - 0.5) + geo[1], geo[2] * f, geo[2] * (0.5 * f - 0.5) + geo[3])
            JtJ = np.zeros((4, 4))
            Jtr = np.zeros(4)
            num = den1 = den2 = 0.0
            for (sp, P), rb, (gy, gx) in zip(src_imgs, refs, grads):
                w = _passa_banda(reamostrar(sp, P, geo_r, Wn, Hn))
                # gradiente da REFERENCIA (limpa): o ruido, os blocos e um logo da fonte nao entram no jacobiano
                # e nao puxam o alinhamento para o lado (Lucas-Kanade "composicional inverso")
                IX = gx / (geo[0] * f)
                IY = gy / (geo[2] * f)
                r = (w - rb)[msk]
                # pesos robustos (Huber): um logo ou um defeito que so a fonte tem pesa pouco
                s_r = 1.4826 * float(np.median(np.abs(r - np.median(r)))) + 1e-6
                c = 1.345 * s_r
                peso = np.where(np.abs(r) <= c, 1.0, c / np.maximum(np.abs(r), 1e-9))
                J = np.stack([(IX * X)[msk], IX[msk], (IY * Yy)[msk], IY[msk]], axis=1)
                Jw = J * peso[:, None]
                JtJ += Jw.T @ J
                Jtr += Jw.T @ r
                num += float(np.sum(w[msk] * rb[msk]))
                den1 += float(np.sum(w[msk] ** 2))
                den2 += float(np.sum(rb[msk] ** 2))
            try:
                d = -np.linalg.solve(JtJ + 1e-6 * np.eye(4) * np.trace(JtJ), Jtr)
            except np.linalg.LinAlgError:
                break
            # passo limitado (evita pular para outro minimo)
            lim = np.array([0.02 * abs(geo[0]), 4.0 * f, 0.02 * abs(geo[2]), 4.0 * f])
            d = np.clip(d, -lim, lim)
            geo += d
            corr = num / math.sqrt(max(1e-9, den1 * den2))
            if abs(d[1]) < 0.005 * f and abs(d[3]) < 0.005 * f and abs(d[0]) < 1e-5 and abs(d[2]) < 1e-5:
                break
    return tuple(float(x) for x in geo), corr


# ================================================================== detalhe por faixa (espectro cruzado)
def _grade_faixas(T, H):
    """Para tiles T x T numa tela de altura H: indice da faixa de cada frequencia e o setor (horiz/vert)."""
    fy = np.fft.fftfreq(T)[:, None]
    fx = np.fft.rfftfreq(T)[None, :]
    rho = np.sqrt(fx * fx + fy * fy)
    tvl = 2.0 * rho * H
    edges = [e for e in FAIXAS_TVL if e <= H * 1.0001]
    if edges[-1] < H * 0.999:
        edges = edges + [H]
    faixa = np.digitize(tvl, edges) - 1          # -1 = abaixo de 40 TVL (ignorado)
    faixa[tvl >= edges[-1] + 1e-6] = -1
    horiz = np.abs(fx) >= 2.0 * np.abs(fy)       # detalhe horizontal (varia ao longo da linha)
    vert = np.abs(fy) >= 2.0 * np.abs(fx)
    peso = np.ones_like(rho)
    peso[:, 1:-1] = 2.0                          # rfft: as colunas do meio contam por duas (conjugadas)
    if T % 2 == 1:
        peso[:, -1] = 2.0
    return faixa, horiz, vert, edges, peso


class AcumuladorDetalhe:
    """Soma, por faixa e setor, as potencias de cada fonte e os espectros cruzados entre pares."""

    def __init__(self, n, T, H):
        self.n, self.T, self.H = n, T, H
        self.faixa, self.horiz, self.vert, self.edges, self.peso = _grade_faixas(T, H)
        self.nb = len(self.edges) - 1
        self.P = np.zeros((3, n, self.nb))
        self.G = np.zeros((3, n, n, self.nb), dtype=np.complex128)
        self.jan = np.outer(np.hanning(T), np.hanning(T)).astype(np.float32)
        self.setores = [self.faixa >= 0, (self.faixa >= 0) & self.horiz, (self.faixa >= 0) & self.vert]

    def somar(self, imagens, mascara):
        """imagens: lista (n) de arrays HxW ja na tela; mascara: HxW onde todas tem imagem."""
        T = self.T
        H, W = imagens[0].shape
        for y in range(0, H - T + 1, T // 2):
            for x in range(0, W - T + 1, T // 2):
                if not mascara[y:y + T, x:x + T].all():
                    continue
                Fs = []
                for im in imagens:
                    t = im[y:y + T, x:x + T]
                    t = (t - t.mean()) * self.jan
                    Fs.append(np.fft.rfft2(t))
                for s, sel in enumerate(self.setores):
                    fb = self.faixa[sel]
                    w = self.peso[sel]
                    Fsel = [F[sel] for F in Fs]
                    for i in range(self.n):
                        self.P[s, i] += np.bincount(fb, weights=w * np.abs(Fsel[i]) ** 2, minlength=self.nb)[:self.nb]
                        for j in range(i + 1, self.n):
                            g = Fsel[i] * np.conj(Fsel[j]) * w
                            re_ = np.bincount(fb, weights=g.real, minlength=self.nb)[:self.nb]
                            im_ = np.bincount(fb, weights=g.imag, minlength=self.nb)[:self.nb]
                            self.G[s, i, j] += re_ + 1j * im_
                            self.G[s, j, i] += re_ - 1j * im_

    def estimar(self):
        """
        Sinal verificado (S), ruido/artefato (N) e coerencia por fonte, faixa e setor.
        S_i = mediana do chapeu de tres cantos quando ha trios validos; senao max_j |G_ij|^2 / P_j (limite inferior).
        """
        n, nb = self.n, self.nb
        S = np.zeros((3, n, nb))
        for s in range(3):
            P = self.P[s]
            Gr = np.maximum(self.G[s].real, 0.0)
            for i in range(n):
                for b in range(nb):
                    if P[i, b] <= 0:
                        continue
                    lb = 0.0
                    for j in range(n):
                        if j != i and P[j, b] > 0:
                            lb = max(lb, Gr[i, j, b] ** 2 / P[j, b])
                    trios = []
                    for j in range(n):
                        for k in range(j + 1, n):
                            if i in (j, k):
                                continue
                            gjk = Gr[j, k, b]
                            if gjk <= 0 or P[j, b] <= 0 or P[k, b] <= 0:
                                continue
                            coer = gjk * gjk / (P[j, b] * P[k, b])
                            if coer < 0.05 or Gr[i, j, b] <= 0 or Gr[i, k, b] <= 0:
                                continue
                            trios.append(Gr[i, j, b] * Gr[i, k, b] / gjk)
                    est = float(np.median(trios)) if trios else lb
                    S[s, i, b] = min(P[i, b], max(lb, est))
        N = np.maximum(self.P - S, 1e-12)
        return S, N


# ================================================================== logo / marca d'agua
def _bordas(a):
    gy, gx = np.gradient(a.astype(np.float32))
    return np.sqrt(gx * gx + gy * gy)


def logos(imagens_por_fonte, mascaras):
    """
    imagens_por_fonte: [fonte][momento] imagens pequenas na tela comum. Uma borda que fica na tela em quase todos
    os momentos so numa fonte (e nao na cena) = logo de TV, marca d'agua, relogio, legenda fixa.
    Devolve, por fonte, None ou {"onde": texto, "area": fracao, "caixa": (x0,y0,x1,y1) na tela reduzida}.
    """
    n = len(imagens_por_fonte)
    if n == 0 or len(imagens_por_fonte[0]) < 6:
        return [None] * n
    persist = []
    for imgs in imagens_por_fonte:
        E = np.stack([_bordas(im) for im in imgs])
        persist.append(np.percentile(E, 20, axis=0))     # borda presente em >= 80% dos momentos
    H, W = persist[0].shape
    out = []
    for i in range(n):
        outras = [persist[j] for j in range(n) if j != i]
        base = np.max(outras, axis=0) if outras else np.zeros_like(persist[i])
        excesso = (persist[i] - np.maximum(base, 0) * 1.5) > 18.0
        excesso &= mascaras[i]
        # so perto das bordas/cantos (25% de cada lado) e sem ser a propria borda da imagem
        perto = np.zeros_like(excesso)
        bh, bw = int(H * 0.28), int(W * 0.28)
        perto[:bh, :] = True
        perto[-bh:, :] = True
        perto[:, :bw] = True
        perto[:, -bw:] = True
        m = 4
        perto[:m, :] = perto[-m:, :] = False
        perto[:, :m] = perto[:, -m:] = False
        excesso &= perto
        frac = float(excesso.mean())
        if excesso.sum() < 25 or frac < 0.0012:
            out.append(None)
            continue
        ys, xs = np.nonzero(excesso)
        cy, cx = ys.mean() / H, xs.mean() / W
        vert = _t("superior") if cy < 0.4 else (_t("inferior") if cy > 0.6 else _t("do meio"))
        hor = _t("esquerdo") if cx < 0.4 else (_t("direito") if cx > 0.6 else "central")
        onde = (_t("canto %s %s") % (vert, hor)) if hor != "central" else (_t("parte %s") % vert)
        out.append({"onde": onde, "area": frac, "caixa": (int(xs.min()), int(ys.min()), int(xs.max()) + 1,
                                                          int(ys.max()) + 1)})
    return out


# ================================================================== quadro a quadro: escolher o mesmo instante
def _pequena(Y, area, w=64, h=48):
    x0, y0, x1, y1 = area
    im = Image.fromarray(Y[y0:y1, x0:x1].astype(np.float32), mode="F").resize((w, h), Image.Resampling.BOX)
    a = np.asarray(im, dtype=np.float32)
    a = a - a.mean()
    return a / max(1e-3, float(a.std()))


def escolher_quadro(alvo_pequeno, candidatos):
    """Indice do candidato (lista de imagens pequenas normalizadas) mais parecido com o alvo."""
    notas = [float((alvo_pequeno * c).mean()) for c in candidatos]
    i = int(np.argmax(notas))
    return i, notas[i]
