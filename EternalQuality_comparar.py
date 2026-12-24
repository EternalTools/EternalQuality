# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_comparar.py - a comparacao inteira, do comeco ao placar.

  1. area util de cada fonte (barras pretas)
  2. o clipe dentro de cada fonte (localizar; a referencia e a fonte onde o trecho do clipe e conhecido)
  3. tecnico (bitrate do trecho...) e movimento (varredura, cadencia, mesclas)
  4. MOMENTOS: N instantes do clipe (de preferencia cenas paradas e com textura), os mesmos em todas as fontes;
     em cada um, o quadro de cada fonte que mais se parece com o da referencia
  5. medidas na resolucao de cada arquivo (blocos, ruido, espectro, niveis)
  6. tela comum: registro da geometria, area mostrada, proporcao, detalhe verdadeiro por faixa, logos
  7. placar (EternalQuality_placar) e imagens da lupa
"""
from __future__ import annotations

import io
import math
import time
from dataclasses import dataclass, field

import numpy as np
from PIL import Image

import EternalQuality_core as core
import EternalQuality_localizar as loc
import EternalQuality_metricas as met
from EternalQuality_idioma import _t

LETRAS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


@dataclass
class Entrada:
    """Uma fonte na lista da comparacao (o que a pessoa escolheu)."""
    fonte: object
    trecho: tuple = None            # (t0, t1) no tempo da fonte, se a pessoa marcou; None = achar sozinho
    referencia: bool = False


@dataclass
class Resultado:
    clipe: str
    participantes: list
    ordem: list = field(default_factory=list)          # indices do melhor para o pior
    notas: list = field(default_factory=list)          # por fonte: {"total": x, "criterios": {...}}
    porque: list = field(default_factory=list)
    contra: list = field(default_factory=list)
    avisos: list = field(default_factory=list)
    tela: dict = field(default_factory=dict)
    lupas: list = field(default_factory=list)
    referencia: int = 0
    quando: str = ""
    segundos: float = 0.0
    ffmpeg: str = ""
    pesos: dict = field(default_factory=dict)

    @property
    def vencedor(self):
        return self.participantes[self.ordem[0]] if self.ordem else None


# ----------------------------------------------------------------- referencia e trechos
def escolher_referencia(entradas):
    """
    A referencia e a fonte onde o trecho do clipe e conhecido: a marcada pela pessoa; senao uma com trecho
    marcado; senao o ARQUIVO mais curto (um clipe sozinho). Se todas forem longas (> 15 min) e nenhuma tiver
    trecho marcado, nao da para saber qual parte comparar.
    """
    for i, e in enumerate(entradas):
        if e.referencia:
            return i
    for i, e in enumerate(entradas):
        if e.trecho is not None:
            return i
    curtas = [(e.fonte.duracao, i) for i, e in enumerate(entradas) if e.fonte.duracao <= 15 * 60]
    if curtas:
        return min(curtas)[1]
    raise core.ErroQualidade(
        _t("Todas as fontes são longas (mais de 15 minutos) e nenhuma tem o trecho do clipe marcado.\n\n"
        "Clique com o botão direito numa delas ▸ \"Escolher o trecho do clipe…\" (num DVD, escolha o capítulo) e "
        "compare de novo: o EternalQuality acha o mesmo trecho nas outras sozinho."))


# ----------------------------------------------------------------- cores para a lupa
def yuv_para_rgb(Y, U, V, hd=False):
    """Y/U/V (U, V ja do tamanho de Y) em faixa limitada -> RGB uint8 (BT.601 ou BT.709)."""
    y = (Y.astype(np.float32) - 16.0) * (255.0 / 219.0)
    u = (U.astype(np.float32) - 128.0) * (255.0 / 224.0)
    v = (V.astype(np.float32) - 128.0) * (255.0 / 224.0)
    if hd:
        r, g, b = y + 1.5748 * v, y - 0.1873 * u - 0.4681 * v, y + 1.8556 * u
    else:
        r, g, b = y + 1.402 * v, y - 0.344136 * u - 0.714136 * v, y + 1.772 * u
    return np.clip(np.stack([r, g, b], axis=-1) + 0.5, 0, 255).astype(np.uint8)


def png(rgb):
    b = io.BytesIO()
    Image.fromarray(rgb).save(b, "PNG", optimize=False, compress_level=6)
    return b.getvalue()


def _sobe_croma(C, h, w):
    return np.repeat(np.repeat(C, 2, axis=0), 2, axis=1)[:h, :w]


# ----------------------------------------------------------------- geometria
RUIDO_REGISTRO_PX = 0.35


def geo_sem_ruido(g, g0, W, H, limite=RUIDO_REGISTRO_PX):
    """
    1.5.1: o registro (Gauss-Newton) sempre devolve alguns centesimos ou decimos de pixel de diferenca, mesmo para
    duas copias com a mesma imagem no mesmo lugar. Reamostrar com esse "quase nada" desloca e amacia a copia: no
    deslizador antes/depois a imagem parece andar quando a linha passa. Se a geometria achada fica a menos de
    'limite' pixels da fonte da geometria nominal (o recorte de cada copia levado a tela comum) em toda a tela,
    vale a nominal. Um deslocamento de verdade (de 1/3 de pixel para cima) continua corrigido pelo registro.
    """
    dx = max(abs((g[0] - g0[0]) * x + (g[1] - g0[1])) for x in (0.0, W - 1.0))
    dy = max(abs((g[2] - g0[2]) * y + (g[3] - g0[3])) for y in (0.0, H - 1.0))
    return tuple(g0) if dx < limite and dy < limite else tuple(g)


def unificar_geometrias(parts, validos, geos, corr_reg, W, H, limite=RUIDO_REGISTRO_PX):
    """
    1.5.1: copias com o mesmo tamanho de quadro e o mesmo recorte, registradas cada uma contra a referencia, saem
    com geometrias que diferem so pelo ruido do registro. Se ficam a menos de 'limite' pixels da melhor registrada
    do grupo, todas usam a mesma (no deslizador, uma copia contra a outra nao "anda").
    """
    grupos = {}
    for i in validos:
        v = parts[i].fonte.video
        grupos.setdefault((v.largura, v.altura, tuple(parts[i].area)), []).append(i)
    for membros in grupos.values():
        if len(membros) < 2:
            continue
        base = max(membros, key=lambda i: corr_reg.get(i, 0.0))
        for i in membros:
            if i != base and geo_sem_ruido(geos[i], geos[base], W, H, limite) == tuple(geos[base]):
                geos[i] = tuple(geos[base])


# ----------------------------------------------------------------- momentos
def escolher_momentos(imp, a, b, n):
    """
    n instantes no tempo da referencia, espalhados em [a, b]; em cada pedaco, o quadro mais parado e com mais
    textura (comparar copias em cena parada nao sofre com quadros um pouco fora de hora).
    """
    t = imp.tempos
    ok = imp.valido & (t >= a) & (t <= b) & (imp.media > 18) & (imp.media < 225)
    idx = np.nonzero(ok)[0]
    if len(idx) == 0:
        return list(np.linspace(a, b, n + 2)[1:-1])
    parado = np.zeros(len(t))
    for j in range(len(t) - 1):
        if imp.valido[j] and imp.valido[j + 1]:
            parado[j] = float(imp.vet[j] @ imp.vet[j + 1]) / imp.vet.shape[1]
    textura = np.minimum(1.0, (imp.dp if imp.dp is not None else np.full(len(t), 40.0)) / 45.0)
    nota = parado + 0.35 * textura
    out = []
    bordas = np.linspace(a, b, n + 1)
    for k in range(n):
        sel = idx[(t[idx] >= bordas[k]) & (t[idx] < bordas[k + 1])]
        if len(sel):
            out.append(float(t[sel[int(np.argmax(nota[sel]))]]))
    return out


# ----------------------------------------------------------------- tudo
def comparar(ferr, entradas, clipe="", opcoes=None, cancelar=None, msg=None, prog=None):
    opcoes = dict(opcoes or {})
    msg = msg or (lambda *_: None)
    prog = prog or (lambda *_: None)
    inicio = time.monotonic()
    n_mom = int(opcoes.get("momentos", 16))
    altura_max = int(opcoes.get("altura_max", 1080))
    if len(entradas) < 1:
        raise core.ErroQualidade(_t("Adicione pelo menos uma fonte."))
    iref = escolher_referencia(entradas)
    ref_e = entradas[iref]

    def fase(a, b):
        return lambda x: prog(a + (b - a) * max(0.0, min(1.0, x)))

    def parar():
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()

    # 1) area util
    parts = []
    r0, r1 = ref_e.trecho if ref_e.trecho else (0.0, ref_e.fonte.duracao)
    for i, e in enumerate(entradas):
        parar()
        msg(_t("Medindo a área útil (bordas pretas) de %s...") % e.fonte.nome)
        a, b = e.trecho if e.trecho else (0.0, e.fonte.duracao)
        area = core.area_ativa(ferr, e.fonte, a, b, n=14 if (b - a) < 1200 else 24, cancelar=cancelar)
        parts.append(met.Participante(fonte=e.fonte, area=area, mapa=None, letra=LETRAS[i % 26], trecho=(a, b)))
        prog(0.05 * (i + 1) / len(entradas))
    pref = parts[iref]
    pref.mapa = loc.mapa_identidade(r0, r1)
    # area util da referencia medida so no trecho do clipe (uma live tem outras partes com outro enquadramento)
    if ref_e.trecho:
        pref.area = core.area_ativa(ferr, pref.fonte, r0, r1, n=14, cancelar=cancelar)

    # 2) localizar
    msg(_t("Lendo a impressão digital da referência (%s)...") % pref.fonte.nome)
    imp_ref = loc.impressao(ferr, pref.fonte, r0, r1, pref.area, cancelar)
    avisos = []
    outros = [i for i in range(len(parts)) if i != iref]
    for k, i in enumerate(outros):
        parar()
        p, e = parts[i], entradas[i]
        base = 0.05 + 0.25 * k / max(1, len(outros))
        passo = 0.25 / max(1, len(outros))
        if e.trecho is not None:
            # a pessoa marcou o trecho tambem nesta fonte: so o ajuste fino para casar os quadros
            a, b = e.trecho
            imp = loc.impressao(ferr, p.fonte, a, b, p.area, cancelar)
            m = loc.busca_grossa(imp_ref, imp)
            if m is None:
                raise core.ErroQualidade(_t("Não consegui comparar a imagem de %s.") % p.fonte.nome)
            a2, b2, jan = loc.ajuste_fino(ferr, pref.fonte, pref.area, p.fonte, p.area, m[0], m[1], r0, r1, cancelar)
            ts, s = loc.perfil(imp_ref, imp, a2, b2)
            cob, _, _ = loc.cobertura(ts, s, r0, r1)
            p.mapa = loc.Mapa(a=a2, b=b2, r0=r0, r1=r1, nota=float(np.mean(s[s >= loc.LIMIAR_QUADRO])) if
                              (s >= loc.LIMIAR_QUADRO).any() else 0.0, cobertura=cob, velocidade=m[3],
                              metodo=_t("trecho marcado"), perfil=list(zip(ts.tolist(), s.tolist())), janelas=jan)
        else:
            p.mapa = loc.localizar(ferr, pref.fonte, (r0, r1), pref.area, p.fonte, p.area, cancelar, msg,
                                   fase(base, base + passo), imp_ref=imp_ref)
        t0a, t1a = p.mapa.trecho_alvo
        p.trecho = (max(0.0, t0a), min(p.fonte.duracao, t1a))
        if p.mapa.cobertura < 0.3:
            avisos.append(_t("%s: o clipe da referência quase não aparece nesta fonte (%d%% batem). É outro vídeo?")
                          % (p.fonte.nome, round(p.mapa.cobertura * 100)))
        elif p.mapa.outra_edicao:
            avisos.append(_t("%s: só %d%% do clipe batem com a referência — parece OUTRA EDIÇÃO do clipe (outra "
                          "montagem, remix, versão de TV). A comparação usa só as partes iguais.")
                          % (p.fonte.nome, round(p.mapa.cobertura * 100)))
        # area util no trecho certo (num arquivo longo, a do arquivo inteiro pode ser outra)
        if p.fonte.duracao - (p.trecho[1] - p.trecho[0]) > 5.0:
            p.area = core.area_ativa(ferr, p.fonte, p.trecho[0], p.trecho[1], n=14, cancelar=cancelar)
        msg("  %s: %s" % (p.fonte.nome, loc.resumo_mapa(p.mapa, p.fonte)))
    prog(0.30)

    # 3) tecnico e movimento
    for i, p in enumerate(parts):
        parar()
        msg(_t("Bitrate do trecho e movimento de %s...") % p.fonte.nome)
        p.tec = met.tecnico(ferr, p, cancelar)
        p.mov = met.movimento(ferr, p, cancelar)
        prog(0.30 + 0.10 * (i + 1) / len(parts))

    # 4) momentos (no tempo da referencia, onde todas as fontes tem o clipe)
    a = max([p.mapa.r0 for p in parts if p.mapa.cobertura >= 0.3] + [r0])
    b = min([p.mapa.r1 for p in parts if p.mapa.cobertura >= 0.3] + [r1])
    margem = (b - a) * 0.04
    momentos = escolher_momentos(imp_ref, a + margem, b - margem, n_mom)
    msg(_t("Lendo %d momentos do clipe em todas as fontes...") % len(momentos))
    # por momento e fonte: Y (uint8), U, V e o quadro pequeno; quadros fora de hora sao descartados
    quadros = [[None] * len(parts) for _ in momentos]
    acordo = np.zeros((len(momentos), len(parts)))
    for k, t_ref in enumerate(momentos):
        parar()
        anc = None
        ordem_leitura = [iref] + outros
        for i in ordem_leitura:
            p = parts[i]
            v = p.fonte.video
            if p.mapa.cobertura < 0.3:
                continue
            t = p.mapa.alvo(t_ref)
            if not (p.trecho[0] - 0.5 <= t <= p.trecho[1] + 0.5):
                continue
            # fontes com perfil ruim neste ponto (outra edicao) ficam de fora deste momento
            if p.mapa.outra_edicao and p.mapa.perfil:
                tt = np.array([x for x, _ in p.mapa.perfil])
                ss = np.array([y for _, y in p.mapa.perfil])
                j = int(np.argmin(np.abs(tt - t_ref)))
                if ss[j] < loc.LIMIAR_QUADRO:
                    continue
            dt = 1.0 / v.fps_f
            t_le = max(0.0, t - 1.2 * dt)
            # conteudo entrelacado: o quadro cru (blocos, ruido) e o desentrelacado (comparar com as outras)
            dados, ts = core.ler_quadros(ferr, p.fonte, t_le, 3, pix="yuv420p", cancelar=cancelar)
            if dados is None or not len(dados):
                continue
            w, h = v.largura, v.altura
            crus = [met._y_uv(d, w, h) for d in dados]
            cands = crus
            if not p.progressivo:
                d2, ts2 = core.ler_quadros(ferr, p.fonte, t_le, 3, vf="bwdif=mode=send_frame:parity=auto:deint=all",
                                           pix="yuv420p", cancelar=cancelar)
                if d2 is not None and len(d2) == len(dados):
                    cands = [met._y_uv(d, w, h) for d in d2]
            peq = [met._pequena(c[0], p.area) for c in cands]
            if i == iref:
                j = int(np.argmin([abs(x - t_ref) for x in ts])) if ts else min(1, len(peq) - 1)
                anc = peq[j]
                nota = 1.0
            else:
                if anc is None:
                    continue
                j, nota = met.escolher_quadro(anc, peq)
            Y, U, V = cands[j]
            quadros[k][i] = {"Y": np.array(Y), "U": np.array(U), "V": np.array(V), "t": ts[j] if ts else t,
                             "acordo": nota, "Ycru": np.array(crus[j][0]) if cands is not crus else None}
            acordo[k, i] = nota
        prog(0.40 + 0.20 * (k + 1) / max(1, len(momentos)))

    # 5) medidas na resolucao de cada arquivo
    for i, p in enumerate(parts):
        parar()
        v = p.fonte.video
        perf_c = perf_l = None
        rs, es_h, es_v, nivs = [], None, None, []
        n_fft = 512 if v.largura >= 1000 else 256
        for k in range(len(momentos)):
            q = quadros[k][i]
            if q is None:
                continue
            Y, U, V = q["Y"], q["U"], q["V"]
            Yc = q["Ycru"] if q.get("Ycru") is not None else Y     # blocos e ruido: no quadro como saiu do codec
            pb = met.perfis_blocos(Yc, p.area, entrelacado=v.entrelacado_declarado)
            if pb is not None:
                perf_c = pb[0] if perf_c is None else perf_c + pb[0]
                perf_l = pb[1] if perf_l is None else perf_l + pb[1]
            r = met.ruido(Yc, p.area, entrelacado=v.entrelacado_declarado and not p.progressivo)
            if r is not None:
                rs.append(r)
            esp = met.espectros_1d(Y, p.area, n_fft, entrelacado=False)
            if esp[0] is not None:
                es_h = esp[0] if es_h is None else (es_h[0] + esp[0][0], es_h[1])
            if esp[1] is not None:
                es_v = esp[1] if es_v is None else (es_v[0] + esp[1][0], es_v[1])
            nivs.append(met.niveis(Y, U, V, p.area, v.faixa_limitada))
        nat = {"blocos_h": met.nota_blocos(perf_c) if perf_c is not None else 0.0,
               "blocos_v": met.nota_blocos(perf_l) if perf_l is not None else 0.0,
               "ruido": float(np.median(rs)) if rs else None}
        nat["blocos"] = max(nat["blocos_h"], nat["blocos_v"])
        her = met.padrao_herdado(perf_c) if perf_c is not None else None
        nat["herdado"] = {"periodo": her[0], "forca": her[1]} if her else None
        x0, y0, x1, y1 = p.area
        aw, ah = x1 - x0, y1 - y0
        fh, inc_h = met.corte_espectral(es_h)
        fv, inc_v = met.corte_espectral(es_v)
        nat["corte_h"], nat["corte_v"], nat["inclinacao_h"], nat["inclinacao_v"] = fh, fv, inc_h, inc_v
        # resolucao "sem referencia" em linhas de TV por altura (TVL/PH): 2 x ciclos por altura
        dar_a = p.tec["dar_ativa"]
        nat["tvl_h_nativo"] = 2 * fh * aw / max(1e-6, dar_a)
        nat["tvl_v_nativo"] = 2 * fv * ah                  # (quadros desentrelacados quando preciso)
        # ampliada: detalhe acaba bem antes do limite do arquivo NAS DUAS direcoes (uma fita tem pouca resolucao so
        # na horizontal; um DVD de filme, so um pouco abaixo do limite). A origem estimada vem do corte.
        nat["ampliado"] = bool(max(fh, fv) <= 0.34 and max(inc_h, inc_v) >= 4.0)
        nat["origem_estimada"] = [int(round(2 * fh * aw)), int(round(2 * fv * ah))]
        if nivs:
            nat["niveis"] = {k: float(np.median([d[k] for d in nivs])) for k in nivs[0]}
        p.nat = nat
    prog(0.65)

    # 6) tela comum
    res = Resultado(clipe=clipe, participantes=parts, referencia=iref, avisos=avisos,
                    ffmpeg=core.versao_ffmpeg(ferr), quando=time.strftime("%Y-%m-%d %H:%M:%S"))
    validos = [i for i, p in enumerate(parts) if p.mapa.cobertura >= 0.3 and
               sum(1 for k in range(len(momentos)) if quadros[k][i] is not None) >= 3]
    if len(validos) >= 1:
        tela_comum(ferr, parts, validos, quadros, momentos, res, altura_max, cancelar, msg, fase(0.65, 0.92))
    prog(0.92)

    # 7) placar
    import EternalQuality_placar as placar
    placar.calcular(res, opcoes.get("pesos") or {})
    res.segundos = time.monotonic() - inicio
    prog(1.0)
    msg(_t("Pronto em %s.") % core.fmt_duracao(res.segundos))
    return res


def tela_comum(ferr, parts, validos, quadros, momentos, res, altura_max, cancelar, msg, prog):
    """Registro, area mostrada, proporcao, detalhe por faixa, logos e lupa."""
    # quem define a tela: a fonte com mais pixels de imagem util
    def pixels(i):
        x0, y0, x1, y1 = parts[i].area
        return (x1 - x0) * (y1 - y0)
    # entre as que tem (quase) o maximo de pixels, a menos comprimida (a referencia, se empatar)
    mx = max(pixels(i) for i in validos)
    perto = [i for i in validos if pixels(i) >= 0.97 * mx]
    R = max(perto, key=lambda i: (parts[i].tec.get("bpp_eq", 0) * (1.0 - min(0.9, parts[i].nat.get("blocos", 0))),
                                  i == res.referencia))
    pR = parts[R]
    # proporcao da imagem: mediana das fontes sem "proporcao suspeita" (720x576 com pixel quadrado...)
    dars = [parts[i].tec["dar_ativa"] for i in validos if not parts[i].tec["proporcao_suspeita"]]
    dar = float(np.median(dars)) if dars else pR.tec["dar_ativa"]
    x0, y0, x1, y1 = pR.area
    H = int(min(altura_max, y1 - y0))
    H -= H % 2
    W = int(round(H * dar / 2.0)) * 2
    res.tela = {"W": W, "H": H, "dar": dar, "base": R, "momentos": len(momentos)}
    msg(_t("Tela comum: %d×%d (proporção %s, pela fonte %s).") % (W, H, core.num(dar, 3), pR.letra))

    def geo_inicial(p):
        ax0, ay0, ax1, ay1 = p.area
        ax = (ax1 - ax0) / float(W)
        ay = (ay1 - ay0) / float(H)
        return (ax, ax0 + 0.5 * ax - 0.5, ay, ay0 + 0.5 * ay - 0.5)

    geos = {i: geo_inicial(parts[i]) for i in validos}
    geos_nominais = dict(geos)
    # momentos usados no registro: os que tem todas as fontes validas e bom acordo
    ks = [k for k in range(len(momentos)) if all(quadros[k][i] is not None for i in validos)]
    if len(ks) < 3:
        ks = [k for k in range(len(momentos)) if quadros[k][R] is not None]
    ks_reg = ks[:: max(1, len(ks) // 6)][:6]
    refs = [met.reamostrar(*met._pad(quadros[k][R]["Y"]), geos[R], W, H) for k in ks_reg]
    corr_reg = {R: 1.0}
    for n_, i in enumerate(validos):
        if i == R:
            continue
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        msg(_t("Alinhando a geometria de %s com %s...") % (parts[i].letra, pR.letra))
        pares = [(k, quadros[k][i]) for k in ks_reg if quadros[k][i] is not None]
        if len(pares) < 2:
            continue
        src = [met._pad(q["Y"]) for _, q in pares]
        rr = [refs[ks_reg.index(k)] for k, _ in pares]
        g, c = met.registrar(rr, src, geos[i], W, H, cancelar)
        if c < 0.55:      # o recorte inicial estava longe: tenta outras escalas e fica com a melhor
            melhor = (c, g)
            ax, bx, ay, by = geos[i]
            for kx in (0.88, 0.94, 1.06, 1.12):
                for ky in (0.88, 0.94, 1.0, 1.06, 1.12):
                    cx = bx + ax * W / 2
                    cy = by + ay * H / 2
                    g0 = (ax * kx, cx - ax * kx * W / 2, ay * ky, cy - ay * ky * H / 2)
                    g2, c2 = met.registrar(rr, src, g0, W, H, cancelar)
                    if c2 > melhor[0]:
                        melhor = (c2, g2)
            c, g = melhor
        if parts[i].area == pR.area and all(np.array_equal(q["Y"], quadros[k][R]["Y"]) for k, q in pares):
            # 1.5.1: os mesmos quadros, pixel a pixel (a mesma copia salva em outro lugar): a mesma geometria
            g = geos[R]
        else:
            g = geo_sem_ruido(g, geos_nominais[i], W, H)
        geos[i], corr_reg[i] = g, c
        prog(0.25 * (n_ + 1) / len(validos))

    unificar_geometrias(parts, validos, geos, corr_reg, W, H)

    # area mostrada e proporcao
    caixas = {}
    for i in validos:
        ax, bx, ay, by = geos[i]
        a0, b0, a1, b1 = parts[i].area
        caixas[i] = ((a0 - 0.5 - bx) / ax + 0.5, (b0 - 0.5 - by) / ay + 0.5,
                     (a1 - 0.5 - bx) / ax + 0.5, (b1 - 0.5 - by) / ay + 0.5)
    U = (min(c[0] for c in caixas.values()), min(c[1] for c in caixas.values()),
         max(c[2] for c in caixas.values()), max(c[3] for c in caixas.values()))
    area_U = max(1e-6, (U[2] - U[0]) * (U[3] - U[1]))
    qs = {}
    for i in validos:
        p = parts[i]
        ax, bx, ay, by = geos[i]
        aw = p.area[2] - p.area[0]
        ah = p.area[3] - p.area[1]
        dar_real = (aw / ax) / (ah / ay)
        qs[i] = p.tec["dar_ativa"] / dar_real
    base_q = [qs[i] for i in validos if not parts[i].tec["proporcao_suspeita"]] or list(qs.values())
    q_med = float(np.median(base_q))
    for i in validos:
        p = parts[i]
        c = caixas[i]
        frac = max(0.0, (min(c[2], U[2]) - max(c[0], U[0])) * (min(c[3], U[3]) - max(c[1], U[1]))) / area_U
        larg = (c[2] - c[0]) / max(1e-6, U[2] - U[0])
        alt = (c[3] - c[1]) / max(1e-6, U[3] - U[1])
        q = qs[i] / q_med
        p.tela = {"geo": list(geos[i]), "registro": corr_reg.get(i, 0.0), "caixa": list(c), "mostra": frac,
                  "mostra_larg": larg, "mostra_alt": alt, "proporcao_q": q,
                  "dar_certa": p.tec["dar_ativa"] / q, "proporcao_errada": abs(q - 1) > 0.025}
    res.tela["uniao"] = list(U)

    # detalhe por faixa: so momentos com todas as fontes e quadros no mesmo instante
    det = [i for i in validos if corr_reg.get(i, 0) >= 0.45]
    inter = [max(c[0] for i, c in caixas.items() if i in det), max(c[1] for i, c in caixas.items() if i in det),
             min(c[2] for i, c in caixas.items() if i in det), min(c[3] for i, c in caixas.items() if i in det)]
    T = 128 if H >= 700 else 64
    mask = np.zeros((H, W), bool)
    mx0, my0 = int(math.ceil(inter[0])) + 6, int(math.ceil(inter[1])) + 6
    mx1, my1 = int(math.floor(inter[2])) - 6, int(math.floor(inter[3])) - 6
    if mx1 - mx0 > T and my1 - my0 > T:
        mask[my0:my1, mx0:mx1] = True
    acc = met.AcumuladorDetalhe(len(det), T, H) if len(det) >= 2 and mask.any() else None
    # 1ª passada (tela pequena): logos / marcas d'agua - as areas deles ficam FORA da conta do detalhe (um logo e
    # um defeito, nao "menos resolucao")
    pequenas = {i: [] for i in validos}
    Hp = 240
    Wp = int(round(Hp * W / float(H)))
    fp = H / float(Hp)
    mascaras_p = {}
    for k in range(len(momentos)):
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        for i in validos:
            q = quadros[k][i]
            if q is None:
                continue
            g = geos[i]
            g_p = (g[0] * fp, g[0] * (0.5 * fp - 0.5) + g[1], g[2] * fp, g[2] * (0.5 * fp - 0.5) + g[3])
            pequenas[i].append(met.reamostrar(*met._pad(q["Y"]), g_p, Wp, Hp, filtro=Image.Resampling.BOX))
    for i in validos:
        c = caixas[i]
        m = np.zeros((Hp, Wp), bool)
        m[max(0, int(math.ceil(c[1] / fp)) + 2):int(c[3] / fp) - 2,
          max(0, int(math.ceil(c[0] / fp)) + 2):int(c[2] / fp) - 2] = True
        mascaras_p[i] = m
    if all(len(pequenas[i]) >= 6 for i in validos):
        lg = met.logos([pequenas[i] for i in validos], [mascaras_p[i] for i in validos])
        for i, l in zip(validos, lg):
            parts[i].tela["logo"] = l
            if l:
                x0, y0, x1, y1 = l["caixa"]
                mg = 6
                mask[max(0, int((y0 - mg) * fp)):int((y1 + mg) * fp),
                     max(0, int((x0 - mg) * fp)):int((x1 + mg) * fp)] = False
    prog(0.3)
    # 2ª passada (tela cheia): detalhe por faixa
    usados = 0
    melhores = []      # (energia de detalhe, k) para a lupa
    for n_, k in enumerate(range(len(momentos))):
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        presentes = [i for i in validos if quadros[k][i] is not None]
        prog(0.3 + 0.55 * (n_ + 1) / max(1, len(momentos)))
        if acc is None or not all(i in presentes for i in det) or \
                min(quadros[k][i]["acordo"] for i in det) < 0.85:
            continue
        telas = {}
        for i in det:
            Yp, P = met._pad(quadros[k][i]["Y"])
            telas[i] = met.reamostrar(Yp, P, geos[i], W, H, filtro=Image.Resampling.LANCZOS)
        acc.somar([telas[i] for i in det], mask)
        usados += 1
        # energia de alta frequencia da fonte base (para escolher a lupa)
        base = telas[R if R in telas else det[0]]
        hp = base - met._suavizar(base, 1.5)
        melhores.append((float(np.mean(np.abs(hp[mask]))), k))
    # detalhe: sinal e ruido por faixa
    if acc is not None and usados >= 2:
        S, N = acc.estimar()
        edges = acc.edges
        centros = [math.sqrt(edges[b] * edges[b + 1]) for b in range(len(edges) - 1)]
        res.tela["faixas"] = edges
        res.tela["centros"] = centros
        res.tela["momentos_detalhe"] = usados
        for n_, i in enumerate(det):
            parts[i].tela["detalhe"] = {
                "P": acc.P[:, n_, :].tolist(), "S": S[:, n_, :].tolist(), "N": N[:, n_, :].tolist()}
    elif len(det) < 2:
        res.tela["detalhe_motivo"] = _t("só uma fonte alinhada: o detalhe vem só do espectro de cada arquivo")
    # lupa: os 3 momentos com mais detalhe (e espalhados)
    melhores.sort(reverse=True)
    escolhidos = []
    for e, k in melhores:
        if all(abs(k - k2) >= 2 for k2 in escolhidos):
            escolhidos.append(k)
        if len(escolhidos) >= 3:
            break
    if not escolhidos:
        escolhidos = [k for k in range(len(momentos)) if all(quadros[k][i] is not None for i in validos)][:2]
    for k in escolhidos:
        res.lupas.append(lupa(parts, validos, quadros, k, momentos[k], geos, W, H, mask))
    prog(1.0)


def lupa(parts, validos, quadros, k, t_ref, geos, W, H, mask):
    """
    Imagens para comparar a olho: (1) o quadro inteiro de cada fonte como ela e (com a proporcao certa) e (2) o
    mesmo pedaco da tela comum em todas as fontes (alinhadas), no ponto com mais detalhe.
    """
    inteiras, recortes = {}, {}
    # pedaco com mais detalhe dentro da area comum
    Rw, Rh = min(W, 360), min(H, 270)
    base = None
    telas = {}
    for i in validos:
        q = quadros[k][i]
        if q is None:
            continue
        p = parts[i]
        v = p.fonte.video
        hd = v.altura >= 700 or (v.cor_matriz or "").startswith("bt709")
        Y, Uc, Vc = q["Y"], q["U"], q["V"]
        h, w = Y.shape
        Uf, Vf = _sobe_croma(Uc, h, w), _sobe_croma(Vc, h, w)
        rgb = yuv_para_rgb(Y, Uf, Vf, hd)
        # inteira: area util com a proporcao certa, 400 px de altura
        x0, y0, x1, y1 = p.area
        dar_ok = p.tela.get("dar_certa", p.tec["dar_ativa"])
        hh = 400
        ww = int(round(hh * dar_ok))
        im = Image.fromarray(rgb[y0:y1, x0:x1]).resize((ww, hh), Image.Resampling.LANCZOS)
        inteiras[p.letra] = png(np.asarray(im))
        # alinhada: cada canal levado para a tela comum
        canais = []
        for C in (Y, Uf, Vf):
            Cp, P = met._pad(C)
            canais.append(met.reamostrar(Cp, P, geos[i], W, H, filtro=Image.Resampling.LANCZOS))
        telas[p.letra] = canais
        if base is None:
            base = canais[0]
    if base is not None and mask.any():
        hp = np.abs(base - met._suavizar(base, 1.5))
        hp[~mask] = 0
        # janela de Rw x Rh com mais detalhe (passo de 1/4)
        melhor, pos = -1, (0, 0)
        for y in range(0, max(1, H - Rh + 1), max(8, Rh // 4)):
            for x in range(0, max(1, W - Rw + 1), max(8, Rw // 4)):
                if not mask[y:y + Rh, x:x + Rw].all():
                    continue
                e = float(hp[y:y + Rh, x:x + Rw].mean())
                if e > melhor:
                    melhor, pos = e, (x, y)
    else:
        pos = ((W - Rw) // 2, (H - Rh) // 2)
    x, y = pos
    alinhadas = {}
    for letra, (Yc, Uc, Vc) in telas.items():
        # 1.5: a tela comum inteira de cada copia, alinhada (o deslizador antes/depois poe uma sobre a outra:
        # o mesmo pixel e o mesmo ponto da imagem em todas). Sem reduzir: o deslizador amplia sem suavizar.
        tela_rgb = yuv_para_rgb(np.clip(Yc, 0, 255), np.clip(Uc, 0, 255), np.clip(Vc, 0, 255), H >= 700)
        alinhadas[letra] = png(tela_rgb)
        recortes[letra] = png(np.ascontiguousarray(tela_rgb[y:y + Rh, x:x + Rw]))
    return {"t_ref": t_ref, "inteiras": inteiras, "recortes": recortes, "alinhadas": alinhadas,
            "posicao": [x, y, Rw, Rh], "tela": [W, H]}
