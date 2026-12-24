# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_localizar.py - acha o clipe dentro de um arquivo longo (DVD de compilacao, live, programa de TV).

Como funciona
-------------
1. IMPRESSAO DIGITAL de cada fonte: a area util (sem barras pretas) de um quadro a cada 0,5 s, reduzida a 32x24 em
   cinza (media de area). Reduzida assim, a imagem nao depende da resolucao, do codec, do corte das bordas nem da
   proporcao (um AVI 5:4 "esticado" e o DVD 4:3 viram o mesmo 32x24). Cada quadro vira um vetor com media 0 e
   desvio 1 (tira diferenca de brilho e contraste entre as copias); quadros lisos (preto, branco) nao contam.
2. BUSCA GROSSA: para cada velocidade possivel e cada deslocamento, a media da correlacao entre os quadros da
   referencia e os da outra fonte nos horarios correspondentes (t_alvo = a * t_ref + b). Velocidades testadas:
   1 (mesma velocidade), 24/25 e 25/24 (filme de 24 qps passado para PAL fica 4% mais rapido) e 1000/1001.
3. AJUSTE FINO: janelas de quadros seguidos (todos os quadros) no comeco, no meio e no fim do clipe; o deslocamento
   de cada janela e achado ao quadro (com interpolacao) e a reta t_alvo = a*t + b e ajustada por minimos quadrados.
4. COBERTURA: quanto do clipe da referencia aparece de verdade na outra fonte. Menos de 75% = outra EDICAO do clipe
   (ex.: "RockAmerica Remix"), avisada na tela - nao e a mesma coisa para comparar quadro a quadro.
5. DVD: os capitulos com a duracao certa sao conferidos primeiro (rapido); se nenhum bater, o titulo inteiro e lido.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

import EternalQuality_core as core
from EternalQuality_idioma import _t

INTERVALO = 0.5               # s entre quadros da impressao digital
TAM_IMP = (32, 24)
VELOCIDADES = ((1.0, _t("mesma velocidade")), (24.0 / 25.0, _t("PAL 4% mais rápido (24→25 qps)")),
               (25.0 / 24.0, _t("4% mais lento (25→24 qps)")), (1000.0 / 1001.0, _t("0,1% mais rápido")),
               (1001.0 / 1000.0, _t("0,1% mais lento")))
LIMIAR_QUADRO = 0.55          # correlacao minima para um quadro "bater"
COBERTURA_MIN = 0.75


@dataclass
class Impressao:
    tempos: np.ndarray            # (N,) tempo na fonte
    vet: np.ndarray               # (N, D) float32 normalizados (linhas invalidas = 0)
    valido: np.ndarray            # (N,) bool
    media: np.ndarray             # (N,) brilho medio (0-255) - ajuda a achar fades/pretos
    dp: np.ndarray = None         # (N,) desvio (textura) antes de normalizar
    t0: float = 0.0
    t1: float = 0.0


@dataclass
class Mapa:
    """t_alvo = a * t_ref + b, valido para t_ref em [r0, r1]."""
    a: float = 1.0
    b: float = 0.0
    r0: float = 0.0
    r1: float = 0.0
    nota: float = 0.0             # correlacao media dos quadros que batem (0-1)
    cobertura: float = 0.0        # fracao do clipe da referencia que aparece no alvo
    velocidade: str = _t("mesma velocidade")
    capitulo: int = None          # DVD: capitulo que contem o clipe
    metodo: str = ""
    perfil: list = field(default_factory=list)   # [(t_ref, correlacao)] ao longo do clipe
    janelas: list = field(default_factory=list)  # ajuste fino: [(t_ref, t_alvo, qualidade)]

    def alvo(self, t_ref):
        return self.a * t_ref + self.b

    def ref(self, t_alvo):
        return (t_alvo - self.b) / self.a

    @property
    def trecho_alvo(self):
        return (self.alvo(self.r0), self.alvo(self.r1))

    @property
    def outra_edicao(self):
        return self.cobertura < COBERTURA_MIN

    def para_dict(self):
        return {"a": self.a, "b": self.b, "r0": self.r0, "r1": self.r1, "nota": round(self.nota, 4),
                "cobertura": round(self.cobertura, 4), "velocidade": self.velocidade, "capitulo": self.capitulo,
                "metodo": self.metodo, "trecho_alvo": list(self.trecho_alvo)}


def mapa_identidade(t0, t1):
    return Mapa(a=1.0, b=0.0, r0=t0, r1=t1, nota=1.0, cobertura=1.0, metodo=_t("referência"))


# ----------------------------------------------------------------- impressao digital
def _vetores(quadros):
    q = np.asarray(quadros, dtype=np.float32)
    n = len(q)
    media = q.reshape(n, -1).mean(axis=1)
    v = q.reshape(n, -1) - media[:, None]
    dp = np.sqrt((v * v).mean(axis=1))
    valido = dp > 3.0
    v = v / np.maximum(dp, 1e-6)[:, None]
    v[~valido] = 0.0
    return v.astype(np.float32), valido, media, dp


def gop_curto(ferr, fonte, cancelar=None):
    """Quadros-chave a cada <= 1,2 s nos primeiros 30 s? (DVD, TV): a impressao pode ler so os quadros-chave."""
    try:
        pk = core.pacotes_video(ferr, fonte, 0.0, min(fonte.duracao, 30.0), cancelar)
    except core.ErroQualidade:
        return False
    return pk["gop"] is not None and pk["gop"] <= 1.2 and len(pk["chaves"]) >= 8


def impressao(ferr, fonte, t0, t1, area, cancelar=None, ao_progresso=None, so_chaves=None, intervalo=INTERVALO):
    """Impressao digital de [t0, t1] da fonte (com cache)."""
    x0, y0, x1, y1 = area
    if so_chaves is None:
        so_chaves = (t1 - t0) > 900 and gop_curto(ferr, fonte, cancelar)
    nome = "imp_" + core.chave_cache(fonte.chave, "%.3f" % t0, "%.3f" % t1, area, intervalo, so_chaves,
                                     core.identidade_ffmpeg(ferr), "v2")
    c = core.cache_ler(nome)
    if c is not None:
        return Impressao(tempos=c["tempos"], vet=c["vet"], valido=c["valido"].astype(bool), media=c["media"],
                         dp=c["dp"], t0=t0, t1=t1)
    vf = core.cadeia(crop=(x0, y0, x1 - x0, y1 - y0), escala=TAM_IMP, flags="area")
    q, ts = core.amostrar(ferr, fonte, t0, t1, intervalo, vf=vf, tamanho=TAM_IMP, pix="gray", so_chaves=so_chaves,
                          cancelar=cancelar, ao_progresso=ao_progresso)
    if q is None:
        raise core.ErroQualidade(_t("Não consegui ler a imagem de %s entre %s e %s.")
                                 % (fonte.nome, core.fmt_tempo(t0), core.fmt_tempo(t1)))
    vet, valido, media, dp = _vetores(q)
    tempos = np.asarray(ts, dtype=np.float64)
    ordem = np.argsort(tempos, kind="stable")
    imp = Impressao(tempos=tempos[ordem], vet=vet[ordem], valido=valido[ordem], media=media[ordem], dp=dp[ordem],
                    t0=t0, t1=t1)
    core.cache_gravar(nome, tempos=imp.tempos, vet=imp.vet, valido=imp.valido.astype(np.uint8), media=imp.media,
                      dp=imp.dp)
    return imp


# ----------------------------------------------------------------- busca grossa
def _pontuar(S, tau, t_ref, val_ref, a, bs, tol):
    """
    Para cada b em bs: media da correlacao S[i(j), j] com i(j) = quadro do alvo mais perto de a*t_j + b.
    Devolve (nota media, fracao de quadros que batem) por b.
    """
    J = len(t_ref)
    notas = np.full(len(bs), -1.0)
    batem = np.zeros(len(bs))
    jj = np.nonzero(val_ref)[0]
    if len(jj) == 0:
        return notas, batem
    tr = t_ref[jj]
    for k0 in range(0, len(bs), 1024):
        bb = bs[k0:k0 + 1024]
        alvo = a * tr[None, :] + bb[:, None]                     # (B, J)
        i = np.searchsorted(tau, alvo)
        i = np.clip(i, 1, len(tau) - 1)
        esq, dir_ = tau[i - 1], tau[i]
        i = np.where(np.abs(alvo - esq) <= np.abs(dir_ - alvo), i - 1, i)
        perto = np.abs(tau[i] - alvo) <= tol
        s = S[i, jj[None, :]]
        s = np.where(perto, np.clip(s, -0.3, 1.0), np.nan)
        cont = perto.sum(axis=1)
        with np.errstate(invalid="ignore"):
            m = np.nanmean(s, axis=1)
        m = np.where(cont >= max(3, 0.3 * len(jj)), m * np.minimum(1.0, cont / len(jj)) ** 0.5, -1.0)
        notas[k0:k0 + 1024] = m
        batem[k0:k0 + 1024] = (np.nan_to_num(s, nan=-1) >= LIMIAR_QUADRO).sum(axis=1) / len(jj)
    return notas, batem


def busca_grossa(ref, alvo, velocidades=VELOCIDADES):
    """Melhor (a, b, nota) entre a impressao da referencia e a do alvo."""
    if not ref.valido.any() or not alvo.valido.any():
        return None
    S = alvo.vet @ ref.vet.T / ref.vet.shape[1]                  # correlacao de Pearson (N_alvo, N_ref)
    S[~alvo.valido, :] = 0.0
    tau = alvo.tempos
    tol = max(0.3, 0.6 * float(np.median(np.diff(tau))) if len(tau) > 2 else 0.3)
    melhor = None
    for a, nome in velocidades:
        r0, r1 = float(ref.tempos[0]), float(ref.tempos[-1])
        b_min = tau[0] - a * r1
        b_max = tau[-1] - a * r0
        bs = np.arange(b_min, b_max + 0.25, 0.25)
        notas, batem = _pontuar(S, tau, ref.tempos, ref.valido, a, bs, tol)
        k = int(np.argmax(notas))
        if melhor is None or notas[k] > melhor[2]:
            melhor = (a, float(bs[k]), float(notas[k]), nome, float(batem[k]))
    return melhor


# ----------------------------------------------------------------- ajuste fino
def _quadros_densos(ferr, fonte, t0, dur, area, cancelar=None):
    x0, y0, x1, y1 = area
    vf = core.cadeia(crop=(x0, y0, x1 - x0, y1 - y0), escala=TAM_IMP, flags="area")
    n = int(math.ceil(dur * fonte.video.fps_f * 1.2)) + 4
    q, ts = core.ler_quadros(ferr, fonte, max(0.0, t0), n, vf=vf, tamanho=TAM_IMP, cancelar=cancelar,
                             limite_s=dur + 0.5)
    if q is None or len(q) < 4:
        return None, None
    v, val, _, _ = _vetores(q)
    return (v, val), np.asarray(ts)


def _deslocamento_fino(ref_v, ref_t, alvo_v, alvo_t, a, b, busca=0.6):
    """
    Melhor deslocamento d (s) tal que t_alvo = a*t_ref + b + d, testando d em passos de 1/4 de quadro do alvo
    (com interpolacao linear entre quadros vizinhos do alvo). Devolve (d, nota).
    """
    vr, okr = ref_v
    va, oka = alvo_v
    if okr.sum() < 3 or oka.sum() < 3:
        return None, 0.0
    S = va @ vr.T / vr.shape[1]
    S[~oka, :] = np.nan
    passo = float(np.median(np.diff(alvo_t))) / 4 if len(alvo_t) > 2 else 0.01
    melhor = (None, -1.0)
    jj = np.nonzero(okr)[0]
    for d in np.arange(-busca, busca + 1e-9, passo):
        alvo = a * ref_t[jj] + b + d
        pos = np.interp(alvo, alvo_t, np.arange(len(alvo_t)), left=np.nan, right=np.nan)
        ok = ~np.isnan(pos)
        if ok.sum() < max(3, 0.5 * len(jj)):
            continue
        p = pos[ok]
        i0 = np.floor(p).astype(int)
        i1 = np.minimum(i0 + 1, len(alvo_t) - 1)
        w = p - i0
        cols = jj[ok]
        s = (1 - w) * S[i0, cols] + w * S[i1, cols]
        m = float(np.nanmean(s)) if np.isfinite(s).any() else -1.0
        if m > melhor[1]:
            melhor = (float(d), m)
    return melhor


def ajuste_fino(ferr, ref_fonte, ref_area, alvo_fonte, alvo_area, a, b, r0, r1, cancelar=None, n_janelas=4,
                dur_janela=6.0):
    """Janelas de quadros seguidos ao longo do clipe -> reta t_alvo = a*t + b ao quadro."""
    pontos = []
    if r1 - r0 < dur_janela * 1.5:
        centros = [(r0 + r1) / 2]
        dur_janela = max(1.0, (r1 - r0) * 0.8)
    else:
        margem = min(8.0, (r1 - r0) * 0.06)
        a_, b_ = r0 + margem, r1 - margem - dur_janela
        centros = [a_ + (b_ - a_) * k / max(1, n_janelas - 1) for k in range(n_janelas)]
    for c in centros:
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        rv, rt = _quadros_densos(ferr, ref_fonte, c, dur_janela, ref_area, cancelar)
        if rv is None:
            continue
        ta = a * c + b - 0.8
        av, at = _quadros_densos(ferr, alvo_fonte, ta, dur_janela * a + 1.6, alvo_area, cancelar)
        if av is None:
            continue
        d, nota = _deslocamento_fino(rv, rt, av, at, a, b)
        if d is not None and nota >= 0.5:
            pontos.append((c + dur_janela / 2, a * (c + dur_janela / 2) + b + d, nota))
    if not pontos:
        return a, b, []
    x = np.array([p[0] for p in pontos])
    y = np.array([p[1] for p in pontos])
    w = np.array([p[2] for p in pontos])
    if len(pontos) >= 3 and (x.max() - x.min()) > 30:
        # reta livre (a pode ser 1,0004 numa fita), mas so se o ajuste nao fugir das velocidades conhecidas
        A = np.vstack([x, np.ones_like(x)]).T * w[:, None]
        sol, *_ = np.linalg.lstsq(A, y * w, rcond=None)
        a2, b2 = float(sol[0]), float(sol[1])
        if abs(a2 / a - 1) < 0.003:
            return a2, b2, pontos
    b2 = float(np.average(y - a * x, weights=w))
    return a, b2, pontos


# ----------------------------------------------------------------- cobertura
def perfil(ref, alvo, a, b):
    """Correlacao quadro a quadro ao longo da referencia, com o mapa (a, b)."""
    S_t, S = [], []
    tau = alvo.tempos
    for j in range(len(ref.tempos)):
        if not ref.valido[j]:
            continue
        t = a * ref.tempos[j] + b
        if t < tau[0] - 0.3 or t > tau[-1] + 0.3:
            S_t.append(float(ref.tempos[j]))
            S.append(-1.0)
            continue
        i = int(np.clip(np.searchsorted(tau, t), 1, len(tau) - 1))
        if abs(tau[i - 1] - t) < abs(tau[i] - t):
            i -= 1
        cands = [k for k in (i - 1, i, i + 1) if 0 <= k < len(tau) and abs(tau[k] - t) <= 0.6]
        if not cands:
            S_t.append(float(ref.tempos[j]))
            S.append(-1.0)
            continue
        s = max(float(alvo.vet[k] @ ref.vet[j] / ref.vet.shape[1]) if alvo.valido[k] else -1.0 for k in cands)
        S_t.append(float(ref.tempos[j]))
        S.append(s)
    return np.asarray(S_t), np.asarray(S)


def cobertura(tempos, s, r0, r1):
    """Fracao de [r0, r1] em que a referencia aparece no alvo (com tolerancia a quadros soltos)."""
    if len(s) == 0:
        return 0.0, r0, r1
    bate = s >= LIMIAR_QUADRO
    # suavizar: um quadro ruim entre bons nao quebra o trecho (corte de cena, piscada)
    k = 3
    b2 = bate.copy()
    for i in range(len(bate)):
        viz = bate[max(0, i - k):i + k + 1]
        b2[i] = bate[i] or viz.mean() >= 0.6
    frac = float(b2.mean())
    idx = np.nonzero(b2)[0]
    if len(idx) == 0:
        return 0.0, r0, r1
    return frac, float(tempos[idx[0]]), float(tempos[idx[-1]])


# ----------------------------------------------------------------- tudo junto
def localizar(ferr, ref_fonte, ref_trecho, ref_area, alvo_fonte, alvo_area, cancelar=None, ao_msg=None,
              ao_progresso=None, imp_ref=None):
    """
    Acha o trecho da referencia (ref_trecho = (r0, r1) no tempo da referencia) dentro do alvo. Devolve um Mapa.
    """
    msg = ao_msg or (lambda *_: None)
    prog = ao_progresso or (lambda *_: None)
    r0, r1 = ref_trecho
    if imp_ref is None:
        imp_ref = impressao(ferr, ref_fonte, r0, r1, ref_area, cancelar)
    dur_ref = r1 - r0
    tentativas = []
    # 1) DVD (ou MKV com capitulos): conferir primeiro os capitulos com a duracao certa
    caps = alvo_fonte.capitulos or []
    if caps and alvo_fonte.duracao > dur_ref * 1.5:
        cands = []
        for k, (ci, cf, ct) in enumerate(caps):
            for a, nome in VELOCIDADES:
                if abs((cf - ci) - a * dur_ref) <= max(4.0, 0.03 * dur_ref):
                    cands.append((abs((cf - ci) - a * dur_ref), k, ci, cf))
                    break
        cands.sort()
        for _, k, ci, cf in cands[:4]:
            msg(_t("Conferindo o capítulo %d de %s (%s)...") % (k + 1, alvo_fonte.nome, core.fmt_duracao(cf - ci)))
            imp = impressao(ferr, alvo_fonte, max(0.0, ci - 2.0), min(alvo_fonte.duracao, cf + 2.0), alvo_area,
                            cancelar, so_chaves=False)
            m = busca_grossa(imp_ref, imp)
            if m and m[2] >= 0.6 and m[4] >= 0.6:
                tentativas.append((m, imp, k + 1))
                break
    # 2) o arquivo inteiro
    if not tentativas:
        msg(_t("Procurando o clipe em %s (%s)...") % (alvo_fonte.nome, core.fmt_duracao(alvo_fonte.duracao)))
        imp = impressao(ferr, alvo_fonte, 0.0, alvo_fonte.duracao, alvo_area, cancelar,
                        ao_progresso=lambda x: prog(0.7 * x))
        m = busca_grossa(imp_ref, imp)
        if m is None:
            raise core.ErroQualidade(_t("Não deu para comparar a imagem de %s (a imagem é toda lisa?).") % alvo_fonte.nome)
        tentativas.append((m, imp, None))
    (a, b, nota, vel, batem), imp_alvo, cap = tentativas[0]
    prog(0.75)
    msg(_t("Ajuste fino ao quadro (%s)...") % alvo_fonte.nome)
    a2, b2, pontos = ajuste_fino(ferr, ref_fonte, ref_area, alvo_fonte, alvo_area, a, b, r0, r1, cancelar)
    prog(0.95)
    ts, s = perfil(imp_ref, imp_alvo, a2, b2)
    frac, c0, c1 = cobertura(ts, s, r0, r1)
    validos = s[s > -1]
    nota_final = float(np.mean(np.clip(validos[validos >= LIMIAR_QUADRO], 0, 1))) if (validos >= LIMIAR_QUADRO).any() else 0.0
    mapa = Mapa(a=a2, b=b2, r0=r0, r1=r1, nota=nota_final, cobertura=frac, velocidade=vel, capitulo=cap,
                metodo=_t("impressão digital (capítulo %d)") % cap if cap else _t("impressão digital"),
                perfil=[(float(x), float(y)) for x, y in zip(ts, s)], janelas=pontos)
    # o trecho do alvo nao pode passar do arquivo
    t0a, t1a = mapa.trecho_alvo
    if t0a < 0:
        mapa.r0 = mapa.ref(0.0)
    if t1a > alvo_fonte.duracao:
        mapa.r1 = mapa.ref(alvo_fonte.duracao)
    # DVD: se o trecho cai a menos de 1,5 s das bordas de um capitulo, usa o capitulo (o clipe e o capitulo)
    if alvo_fonte.tipo == "dvd" and alvo_fonte.capitulos and not mapa.outra_edicao:
        t0a, t1a = mapa.trecho_alvo
        for k, (ci, cf, ct) in enumerate(alvo_fonte.capitulos):
            if abs(ci - t0a) <= 1.5 and abs(cf - t1a) <= 2.5:
                mapa.capitulo = k + 1
                break
            if mapa.capitulo is None and ci - 1.0 <= t0a and t1a <= cf + 1.0:
                mapa.capitulo = k + 1
    prog(1.0)
    return mapa


def resumo_mapa(mapa, alvo_fonte):
    t0, t1 = mapa.trecho_alvo
    partes = ["%s → %s" % (core.fmt_tempo(t0), core.fmt_tempo(t1))]
    if mapa.capitulo:
        partes.append(_t("capítulo %d") % mapa.capitulo)
    if abs(mapa.a - 1) > 0.0005:
        partes.append(mapa.velocidade)
    partes.append(_t("%d%% do clipe") % round(mapa.cobertura * 100))
    if mapa.outra_edicao:
        partes.append(_t("OUTRA EDIÇÃO?"))
    return " · ".join(partes)
