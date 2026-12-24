# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_capturas.py - compara CAPTURAS (screenshots) de edicoes diferentes de um filme/clipe (1.2).

Entrada: imagens marcadas com a edicao a que pertencem ("Blu-ray JP", "DVD FR"...), por exemplo as comparacoes do
caps-a-holic / DVDBeaver ou quadros salvos pela propria pessoa. Nada de IA aqui: so medida, sempre igual.

  1. junta o MESMO quadro entre as edicoes (busca grossa de escala/posicao + correlacao de fase) e alinha fino com o
     mesmo registro da comparacao de video (Gauss-Newton, Huber) - aceita resolucoes, proporcoes (DVD anamorfico
     720x576) e enquadramentos diferentes;
  2. ENQUADRAMENTO: quanto de imagem cada edicao mostra a mais/a menos de cada lado;
  3. NIVEIS E COR na area que todas mostram: brilho, sombras, pretos esmagados, brancos estourados, saturacao e
     desvio de cor (dourado/amarelado, azulado, esverdeado...);
  4. GRAO E TEXTURA FINA na mesma escala para todas (a da edicao de menor resolucao, para ser justo): o DNR
     exagerado aparece como grao/textura muito abaixo das outras SEM detalhe a mais - a assinatura da "pele de
     cera";
  5. RESOLUCAO: o detalhe que a edicao de mais resolucao tem alem da menor, e penhasco no espectro (ampliacao).

Limites honestos: capturas em JPEG perdem grao (aviso); uma captura so diz respeito aquele quadro; realce de
bordas (halos) nao e medido.
"""
from __future__ import annotations

import io
import math
import os
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import EternalQuality_core as core
import EternalQuality_metricas as met
from EternalQuality_idioma import _t

EXTENSOES = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp")
MAX_LADO = 3840


@dataclass
class Captura:
    caminho: str
    edicao: str
    largura: int = 0
    altura: int = 0
    rgb: object = None            # float32 HxWx3 (0..255), carregado sob demanda
    jpeg: bool = False

    def carregar(self):
        if self.rgb is None:
            with Image.open(self.caminho) as im:
                self.jpeg = (im.format or "").upper() in ("JPEG", "MPO", "WEBP")
                im = im.convert("RGB")
                if max(im.size) > MAX_LADO:
                    f = MAX_LADO / float(max(im.size))
                    im = im.resize((int(round(im.size[0] * f)), int(round(im.size[1] * f))), Image.Resampling.BOX)
                self.largura, self.altura = im.size
                self.rgb = np.asarray(im, dtype=np.float32)
        return self.rgb

    @property
    def nome(self):
        return os.path.basename(self.caminho)


def edicao_pelo_nome(caminho):
    """Palpite da edicao: a pasta (ex.: ...\\Bluray JP\\01.png) ou o comeco do nome (BD_JP_01.png -> 'BD JP')."""
    pasta = os.path.basename(os.path.dirname(caminho))
    base = os.path.splitext(os.path.basename(caminho))[0]
    partes = [p for p in base.replace("-", " ").replace("_", " ").split() if p]
    while partes and (partes[-1].isdigit() or partes[-1].lower() in ("cap", "frame", "shot", "screenshot")):
        partes.pop()
    if partes and len(partes) < len(base.split()) + 3 and " ".join(partes) != base:
        return " ".join(partes)
    return pasta or base


def luma(rgb):
    """Y' BT.709 (escala cheia 0..255)."""
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def _cbcr(rgb):
    y = luma(rgb)
    return y, (rgb[..., 2] - y) / 1.8556, (rgb[..., 0] - y) / 1.5748


# ----------------------------------------------------------------- alinhamento
def _reduzir(Y, H):
    h, w = Y.shape
    W = max(8, int(round(w * H / float(h))))
    return np.asarray(Image.fromarray(Y.astype(np.float32), mode="F").resize((W, H), Image.Resampling.BOX),
                      dtype=np.float32)


def _ncc(a, b):
    a = a - a.mean()
    b = b - b.mean()
    d = math.sqrt(float((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-6 else 0.0


def alinhar_grosso(Yref, Ysrc, Hb=160):
    """
    Busca grossa: geo (ax, bx, ay, by) que leva a tela da referencia (pixels de Yref) aos pixels de Ysrc, supondo
    que mostram a mesma cena com escala, proporcao e corte talvez diferentes. Devolve (geo, correlacao).
    """
    H, W = Yref.shape
    hs, ws = Ysrc.shape
    f = H / float(Hb)
    R = met._passa_banda(_reduzir(Yref, Hb))
    Hr, Wr = R.shape
    melhor = (-1.0, None)
    ax0, ay0 = ws / float(W), hs / float(H)            # chute: o mesmo campo de visao
    for s in np.exp(np.linspace(math.log(0.8), math.log(1.25), 17)):
        for t in (0.92, 0.96, 1.0, 1.04, 1.08):
            ax, ay = ax0 * s * t, ay0 * s
            # a fonte reduzida para a mesma escala da tela reduzida
            ws_r = max(8, int(round(ws / (ax * f))))
            hs_r = max(8, int(round(hs / (ay * f))))
            if ws_r > 4 * Wr or hs_r > 4 * Hr:
                continue
            S = np.asarray(Image.fromarray(Ysrc.astype(np.float32), mode="F").resize((ws_r, hs_r),
                                                                                      Image.Resampling.BOX),
                           dtype=np.float32)
            S = met._passa_banda(S)
            # correlacao de fase numa tela que cabe as duas
            Hf, Wf = Hr + hs_r, Wr + ws_r
            FA = np.fft.rfft2(R, (Hf, Wf))
            FB = np.fft.rfft2(S, (Hf, Wf))
            X = FA * np.conj(FB)
            X /= np.maximum(np.abs(X), 1e-9)
            c = np.fft.irfft2(X, (Hf, Wf))
            dy, dx = np.unravel_index(int(np.argmax(c)), c.shape)
            if dy > Hf // 2:
                dy -= Hf
            if dx > Wf // 2:
                dx -= Wf
            # R[y, x] ~ S[y - dy, x - dx]: sobreposicao
            y0, y1 = max(0, dy), min(Hr, hs_r + dy)
            x0, x1 = max(0, dx), min(Wr, ws_r + dx)
            if (y1 - y0) < 0.5 * Hr or (x1 - x0) < 0.5 * Wr:
                continue
            nota = _ncc(R[y0:y1, x0:x1], S[y0 - dy:y1 - dy, x0 - dx:x1 - dx])
            if nota > melhor[0]:
                # tela cheia: x_tela = (xr + 0.5) * f - 0.5 ; fonte reduzida xs_r = xr - dx ; fonte cheia:
                # x_src = (xs_r + 0.5) * ax * f - 0.5  ->  x_src = ax * x_tela + bx
                bx = (0.5 - dx) * ax * f - 0.5 - ax * (0.5 * f - 0.5) + 0.0
                by = (0.5 - dy) * ay * f - 0.5 - ay * (0.5 * f - 0.5) + 0.0
                melhor = (nota, (ax, bx, ay, by))
    return melhor[1], melhor[0]


def alinhar(Yref, Ysrc, cancelar=None):
    """Grosso + fino (registro da comparacao de video). Devolve (geo, correlacao fina)."""
    geo, c0 = alinhar_grosso(Yref, Ysrc)
    if geo is None or c0 < 0.25:
        return None, c0
    H, W = Yref.shape
    try:
        geo2, c = met.registrar([Yref], [met._pad(Ysrc)], geo, W, H, cancelar)
    except (ValueError, np.linalg.LinAlgError):
        return geo, c0
    if not np.all(np.isfinite(geo2)) or c < c0 - 0.05:
        return geo, c0
    return geo2, c


def caixa_na_tela(geo, w, h):
    """Retangulo (x0, y0, x1, y1), em pixels da tela, que a fonte w x h cobre."""
    ax, bx, ay, by = geo
    return ((-0.5 - bx) / ax + 0.5, (-0.5 - by) / ay + 0.5, (w - 0.5 - bx) / ax + 0.5, (h - 0.5 - by) / ay + 0.5)


def _geo_escala(geo, f):
    """geo da tela cheia -> geo de uma tela reduzida f vezes."""
    ax, bx, ay, by = geo
    return (ax * f, ax * (0.5 * f - 0.5) + bx, ay * f, ay * (0.5 * f - 0.5) + by)


def reamostrar_rgb(rgb, geo, W, H, filtro=Image.Resampling.BICUBIC):
    return np.stack([met.reamostrar(*met._pad(rgb[..., c]), geo, W, H, filtro=filtro) for c in range(3)], axis=-1)


# ----------------------------------------------------------------- medidas
def _passa_alta(Y):
    return Y - met._suavizar(Y, 1.2)


def _faixa_limitada(Y):
    """
    Captura com niveis de video (16-235) sem expandir? O preto de video se acumula em 16 e nada fica abaixo de ~14;
    so a falta de pretos nao basta (uma cena clara tambem nao tem preto).
    """
    abaixo = float((Y < 13.5).mean())
    em16 = float(((Y >= 14.5) & (Y < 18.5)).mean())
    acima = float((Y > 241.5).mean())
    return abaixo < 0.0005 and acima < 0.0005 and em16 > 0.02


def _expandir(rgb):
    return np.clip((rgb - 16.0) * (255.0 / 219.0), 0, 255)


@dataclass
class Edicao:
    nome: str
    capturas: list = field(default_factory=list)
    medidas: dict = field(default_factory=dict)
    achados: list = field(default_factory=list)


@dataclass
class Par:
    """O mesmo quadro em varias edicoes (um por edicao) e o alinhamento de cada uma na tela da referencia."""
    capturas: dict                     # edicao -> Captura
    geos: dict                         # edicao -> geo
    correlacao: dict                   # edicao -> correlacao do alinhamento
    W: int = 0
    H: int = 0


@dataclass
class ResultadoCapturas:
    edicoes: list
    pares: list
    referencia: str = ""
    escala_comum: int = 0              # altura da tela comum (linhas)
    avisos: list = field(default_factory=list)
    recortes: list = field(default_factory=list)   # PNG (bytes) lado a lado, um por par

    def para_dict(self):
        return {"referencia": self.referencia, "escala_comum": self.escala_comum, "avisos": self.avisos,
                "pares": len(self.pares),
                "edicoes": [{"nome": e.nome, "capturas": [c.nome for c in e.capturas], "medidas": e.medidas,
                             "achados": e.achados} for e in self.edicoes]}


def _mini(Y):
    return met._passa_banda(np.asarray(Image.fromarray(Y.astype(np.float32), mode="F").resize(
        (128, 72), Image.Resampling.BOX), np.float32))


def _formar_pares(edicoes, ref, msg, cancelar):
    """Para cada captura da referencia, a captura de cada outra edicao que mostra o mesmo quadro."""
    pares = []
    usados = {e.nome: set() for e in edicoes}
    for cr in ref.capturas:
        Yr = luma(cr.carregar())
        caps, geos, corr = {ref.nome: cr}, {ref.nome: (1.0, 0.0, 1.0, 0.0)}, {ref.nome: 1.0}
        for e in edicoes:
            if e is ref:
                continue
            melhor = (0.0, None, None)
            # pre-filtro rapido: miniaturas parecidas primeiro (so as 4 melhores passam pelo alinhamento)
            mr = _mini(Yr)
            cands = sorted(e.capturas, key=lambda c: -_ncc(mr, _mini(luma(c.carregar()))))
            for c in cands[:4]:
                if cancelar is not None and cancelar.is_set():
                    raise core.Cancelado()
                geo, cc = alinhar(Yr, luma(c.carregar()), cancelar)
                if geo is not None and cc > melhor[0]:
                    melhor = (cc, geo, c)
            if melhor[1] is not None and melhor[0] >= 0.35:
                caps[e.nome], geos[e.nome], corr[e.nome] = melhor[2], melhor[1], melhor[0]
                usados[e.nome].add(melhor[2].caminho)
        if len(caps) >= 2:
            pares.append(Par(caps, geos, corr, W=cr.largura, H=cr.altura))
            msg(_t("Quadro %s: %s") % (cr.nome, ", ".join("%s (%.2f)" % (k, v) for k, v in corr.items() if k != ref.nome)))
        else:
            msg(_t("Quadro %s: não achei o mesmo quadro nas outras edições") % cr.nome)
    return pares


def comparar_capturas(capturas, msg=None, cancelar=None):
    """capturas: lista de Captura (com .edicao). Devolve ResultadoCapturas."""
    msg = msg or (lambda *_: None)
    grupos = {}
    for c in capturas:
        grupos.setdefault(c.edicao.strip() or "?", []).append(c)
    edicoes = [Edicao(nome=k, capturas=v) for k, v in grupos.items()]
    if len(edicoes) < 2:
        raise core.ErroQualidade(_t("Marque capturas de pelo menos duas edições diferentes (a coluna Edição)."))
    for e in edicoes:
        for c in e.capturas:
            c.carregar()
    # referencia = a edicao de mais pixels (a tela onde tudo e alinhado)
    ref = max(edicoes, key=lambda e: max(c.largura * c.altura for c in e.capturas))
    edicoes.sort(key=lambda e: (e is not ref, e.nome))
    res = ResultadoCapturas(edicoes=edicoes, pares=[], referencia=ref.nome)
    msg(_t("Alinhando as capturas na tela de %s…") % ref.nome)
    res.pares = _formar_pares(edicoes, ref, msg, cancelar)
    if not res.pares:
        raise core.ErroQualidade(_t("Não achei o mesmo quadro em duas edições. As capturas precisam mostrar a mesma cena "
                                 "(o mesmo instante do filme) em cada edição."))
    if any(c.jpeg for e in edicoes for c in e.capturas):
        res.avisos.append(_t("Há capturas em JPEG/WEBP: a compressão da própria captura apaga grão; prefira PNG. "
                          "Compare com cuidado o grão de uma edição em JPEG com outra em PNG."))
    _medir(res, cancelar)
    _concluir(res)
    return res


def _medir(res, cancelar):
    nomes = [e.nome for e in res.edicoes]
    acum = {n: {"ruido": [], "textura": [], "extra": [], "Y": [], "p10": [], "p90": [], "preto": [], "branco": [],
                "cb": [], "cr": [], "sat": [], "lados": [], "corte": [], "linhas": [], "limitada": False}
            for n in nomes}
    alturas = []
    for par in res.pares:
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        caixas = {n: caixa_na_tela(g, par.capturas[n].largura, par.capturas[n].altura) for n, g in par.geos.items()}
        uniao = (min(c[0] for c in caixas.values()), min(c[1] for c in caixas.values()),
                 max(c[2] for c in caixas.values()), max(c[3] for c in caixas.values()))
        inter = (max(c[0] for c in caixas.values()), max(c[1] for c in caixas.values()),
                 min(c[2] for c in caixas.values()), min(c[3] for c in caixas.values()))
        lu, hu = uniao[2] - uniao[0], uniao[3] - uniao[1]
        for n, c in caixas.items():
            # quanto falta de cada lado em relacao ao que a edicao que mais mostra mostra (% da largura/altura)
            acum[n]["lados"].append(((c[0] - uniao[0]) / lu * 100, (uniao[2] - c[2]) / lu * 100,
                                     (c[1] - uniao[1]) / hu * 100, (uniao[3] - c[3]) / hu * 100))
        # escala comum = a menor resolucao NATIVA na area comum (para medir grao e textura de forma justa)
        linhas = {n: (inter[3] - inter[1]) * par.geos[n][2] for n in par.geos}
        Hc = int(max(96, min(linhas.values())))
        alturas.append(Hc)
        f = (inter[3] - inter[1]) / float(Hc)
        Wc = int(round((inter[2] - inter[0]) / f))
        for n, g in par.geos.items():
            acum[n]["linhas"].append(linhas[n])
            cap = par.capturas[n]
            rgb = cap.rgb
            if _faixa_limitada(luma(rgb)):
                acum[n]["limitada"] = True
                rgb = _expandir(rgb)
            # tela comum: so a intersecao, na escala da edicao de menor resolucao
            gx = (g[0] * f, g[0] * (inter[0] + 0.5 * f - 0.5) + g[1], g[2] * f, g[2] * (inter[1] + 0.5 * f - 0.5) + g[3])
            m = reamostrar_rgb(rgb, gx, Wc, Hc)
            mg = 6
            m = m[mg:-mg, mg:-mg]
            Y, cb, cr = _cbcr(m)
            acum[n]["Y"].append(float(Y.mean()))
            acum[n]["p10"].append(float(np.percentile(Y, 10)))
            acum[n]["p90"].append(float(np.percentile(Y, 90)))
            acum[n]["preto"].append(float((Y <= 6).mean()))
            acum[n]["branco"].append(float((Y >= 250).mean()))
            acum[n]["cb"].append(float(cb.mean()))
            acum[n]["cr"].append(float(cr.mean()))
            acum[n]["sat"].append(float(np.sqrt(cb * cb + cr * cr).mean()))
            r = met.ruido(Y, (0, 0, Y.shape[1], Y.shape[0]))
            if r is not None:
                acum[n]["ruido"].append(r)
            hp = _passa_alta(Y)
            # textura fina nas areas de meio-tom e pouco contorno (pele, ceu, paredes): onde o DNR apaga primeiro
            gy, gx2 = np.gradient(met._suavizar(Y, 2.0))
            plano = (np.hypot(gx2, gy) < np.percentile(np.hypot(gx2, gy), 50)) & (Y > 30) & (Y < 225)
            if plano.sum() > 400:
                acum[n]["textura"].append(float(np.sqrt(np.mean(hp[plano] ** 2))))
            # detalhe nativo alem da escala comum (so quem tem mais resolucao): espectro do proprio arquivo
            Yn = luma(rgb)
            x0, y0, x1, y1 = [int(round(v)) for v in (
                g[0] * inter[0] + g[1], g[2] * inter[1] + g[3], g[0] * inter[2] + g[1], g[2] * inter[3] + g[3])]
            x0, y0 = max(0, x0 + 4), max(0, y0 + 4)
            x1, y1 = min(cap.largura, x1 - 4), min(cap.altura, y1 - 4)
            if x1 - x0 > 128 and y1 - y0 > 128:
                n_fft = 256 if min(x1 - x0, y1 - y0) >= 300 else 128
                esp = met.espectros_1d(Yn, (x0, y0, x1, y1), n_fft)
                if esp and esp[0] is not None:
                    fc_h, _ = met.corte_espectral(esp[0])
                    acum[n]["corte"].append(fc_h)
        # recorte lado a lado da regiao com mais detalhe (para olhar)
        res.recortes.append(_recorte(par, inter, nomes))
    res.escala_comum = int(np.median(alturas)) if alturas else 0
    for e in res.edicoes:
        a = acum[e.nome]
        med = {}
        for k in ("ruido", "textura", "Y", "p10", "p90", "preto", "branco", "cb", "cr", "sat", "linhas", "corte"):
            if a[k]:
                med[k] = float(np.median(a[k]))
        if a["lados"]:
            L = np.median(np.asarray(a["lados"]), axis=0)
            med["falta"] = {"esquerda": float(L[0]), "direita": float(L[1]), "cima": float(L[2]), "baixo": float(L[3])}
        med["limitada"] = a["limitada"]
        med["n"] = len(a["Y"])
        c0 = e.capturas[0]
        med["resolucao"] = "%d×%d" % (c0.largura, c0.altura)
        e.medidas = med


def _recorte(par, inter, nomes, larg=420, alt=300):
    """PNG com o mesmo pedaco (o de mais detalhe) de cada edicao, lado a lado, na escala da referencia."""
    ref = next(iter(par.capturas))
    Yr = luma(par.capturas[ref].rgb)
    x0, y0, x1, y1 = [int(v) for v in (math.ceil(inter[0]) + 8, math.ceil(inter[1]) + 8, inter[2] - 8, inter[3] - 8)]
    larg = min(larg, max(64, x1 - x0))
    alt = min(alt, max(64, y1 - y0))
    melhor, pos = -1.0, (x0, y0)
    hp = np.abs(_passa_alta(Yr))
    passo = max(16, larg // 3)
    for y in range(y0, max(y0 + 1, y1 - alt), passo):
        for x in range(x0, max(x0 + 1, x1 - larg), passo):
            v = float(hp[y:y + alt, x:x + larg].mean())
            if v > melhor:
                melhor, pos = v, (x, y)
    x, y = pos
    tiras = []
    for n in nomes:
        if n not in par.capturas:
            continue
        g = par.geos[n]
        gx = (g[0], g[0] * x + g[1], g[2], g[2] * y + g[3])
        m = reamostrar_rgb(par.capturas[n].rgb, gx, larg, alt)
        tiras.append((n, Image.fromarray(np.clip(m + 0.5, 0, 255).astype(np.uint8), "RGB")))
    faixa = 22
    out = Image.new("RGB", (len(tiras) * larg + (len(tiras) - 1) * 6, alt + faixa), (17, 19, 24))
    d = ImageDraw.Draw(out)
    try:
        fonte = ImageFont.truetype("arial.ttf", 14)
    except OSError:
        fonte = ImageFont.load_default()
    for i, (n, im) in enumerate(tiras):
        out.paste(im, (i * (larg + 6), faixa))
        d.text((i * (larg + 6) + 4, 3), n[:48], fill=(230, 230, 230), font=fonte)
    b = io.BytesIO()
    out.save(b, "PNG")
    return b.getvalue()


def _tom(dcb, dcr):
    """Nome do desvio de cor (diferenca de Cb/Cr em relacao as outras)."""
    if math.hypot(dcb, dcr) < 2.5:
        return ""
    ang = math.degrees(math.atan2(dcr, dcb)) % 360
    # angulos no plano Cb x Cr: vermelho ~103, laranja ~138, amarelo ~175, verde ~230, ciano ~283, azul ~355,
    # magenta ~50
    for a0, a1, nome in ((80, 120, _t("avermelhado")), (120, 160, _t("alaranjado/dourado")), (160, 205, _t("amarelado/dourado")),
                         (205, 255, _t("esverdeado")), (255, 320, _t("ciano/azul-esverdeado")), (320, 360, _t("azulado")),
                         (0, 25, _t("azulado")), (25, 80, _t("magenta/arroxeado"))):
        if a0 <= ang < a1:
            return nome
    return _t("alterado")


def _concluir(res):
    eds = res.edicoes
    m = {e.nome: e.medidas for e in eds}

    def mediana_outras(nome, k):
        v = [m[o][k] for o in m if o != nome and k in m[o]]
        return float(np.median(v)) if v else None

    def consenso(nome, k):
        """Valor de referencia: com 3+ edicoes, a mediana de TODAS (a maioria); com 2, a outra."""
        if len(m) >= 3:
            v = [m[o][k] for o in m if k in m[o]]
        else:
            v = [m[o][k] for o in m if o != nome and k in m[o]]
        return float(np.median(v)) if v else None

    def melhor_outra(nome, k):
        v = [m[o][k] for o in m if o != nome and k in m[o]]
        return max(v) if v else None
    for e in eds:
        x = e.medidas
        ach = e.achados
        # enquadramento
        if "falta" in x:
            cortes = ["%s %s%%" % (lado, core.num(v, 1)) for lado, v in x["falta"].items() if v >= 1.2]
            x["enquadramento"] = _t("cortado (") + ", ".join(cortes) + ")" if cortes else _t("completo")
            if cortes:
                ach.append(_t("Mostra menos imagem que outra edição: falta ") + ", ".join(cortes) + ".")
        # grao / textura (DNR)
        # grao/textura contra a edicao que MAIS preserva (o DNR e perda em relacao ao que o filme tem)
        t, t_o = x.get("textura"), melhor_outra(e.nome, "textura")
        r, r_o = x.get("ruido"), melhor_outra(e.nome, "ruido")
        if t is not None and t_o:
            x["textura_rel"] = t / t_o
        if r is not None and r_o:
            x["grao_rel"] = r / r_o
        mais_res = x.get("linhas", 0) > 1.25 * (mediana_outras(e.nome, "linhas") or 1e9)
        dnr = "nenhum"
        tr, gr = x.get("textura_rel"), x.get("grao_rel")
        if tr is not None and gr is not None:
            if tr < 0.3 and gr < 0.3:
                dnr = "forte"
            elif tr < 0.5 and gr < 0.45:
                dnr = "moderado"
            elif tr < 0.7 and gr < 0.6:
                dnr = "leve"
        x["dnr"] = dnr
        if dnr != "nenhum":
            ach.append(_t("Na mesma escala, tem %s do grão e %s da textura fina da edição que mais preserva%s: sinal de "
                       "redução de ruído (DNR) %s.") % (_pct(gr), _pct(tr), _t(" — mesmo tendo mais resolução") if mais_res
                                                       else "", _t(dnr)))
        elif tr is not None and tr >= 1.0 and len(m) >= 2 and all(
                (m[o].get("textura") or 0) < 0.6 * t for o in m if o != e.nome):
            ach.append(_t("É a que mais preserva grão e textura fina (as outras têm menos de 60% disso)."))
        # resolucao nativa
        if mais_res:
            ach.append(_t("Resolução nativa maior (%s linhas úteis na área comum, contra %s).") % (
                core.num(x["linhas"]), core.num(mediana_outras(e.nome, "linhas"))))
        if x.get("corte", 0.5) < 0.33:
            ach.append(_t("O espectro cai num penhasco em %s ciclo/pixel: provável ampliação de uma fonte de menos "
                       "resolução.") % core.num(x["corte"], 2))
            x["ampliada"] = True
        # cor e niveis
        dY = x.get("Y", 0) - (consenso(e.nome, "Y") or x.get("Y", 0))
        dsh = x.get("p10", 0) - (consenso(e.nome, "p10") or x.get("p10", 0))
        dcb = x.get("cb", 0) - (consenso(e.nome, "cb") or x.get("cb", 0))
        dcr = x.get("cr", 0) - (consenso(e.nome, "cr") or x.get("cr", 0))
        sat_o = consenso(e.nome, "sat")
        tom = _tom(dcb, dcr)
        cor = []
        if tom:
            cor.append(tom)
        if dY <= -8:
            cor.append(_t("mais escura"))
        elif dY >= 8:
            cor.append(_t("mais clara"))
        if dsh <= -6 and dY > -8:
            cor.append(_t("sombras mais fechadas"))
        if sat_o and x.get("sat"):
            sr = x["sat"] / sat_o
            if sr >= 1.25:
                cor.append(_t("mais saturada"))
            elif sr <= 0.8:
                cor.append(_t("menos saturada"))
        if len(m) >= 3:
            x["cor"] = (_t("alterada (") + ", ".join(cor) + ")") if cor else _t("parecida com as outras")
        else:
            x["cor"] = (_t("diferente (") + ", ".join(cor) + ")") if cor else _t("parecida com a outra")
        x["desvio_cor"] = {"brilho": dY, "sombras": dsh, "cb": dcb, "cr": dcr}
        if cor:
            rel_cor = _t("que a maioria das edições") if len(m) >= 3 else \
                _t("que %s") % next(o for o in m if o != e.nome)
            ach.append("Cor/brilho: " + ", ".join(cor) + " " + rel_cor +
                       _t(" (brilho %+.0f, sombras %+.0f em 0–255).") % (dY, dsh))
        po = mediana_outras(e.nome, "preto")
        if po is not None and x.get("preto", 0) > max(0.02, 3 * po):
            ach.append(_t("Pretos esmagados: %s da área comum é preto chapado (nas outras, %s).") % (
                _pct(x["preto"]), _pct(po)))
        bo = mediana_outras(e.nome, "branco")
        if bo is not None and x.get("branco", 0) > max(0.02, 3 * bo):
            ach.append(_t("Brancos estourados: %s da área comum (nas outras, %s).") % (_pct(x["branco"]), _pct(bo)))
        if x.get("limitada"):
            ach.append(_t("A captura estava em níveis de vídeo (16–235): expandi antes de comparar."))
        if not ach:
            ach.append(_t("Nada fora do normal em relação às outras edições."))
    if len(m) == 2 and any(e.medidas.get("cor", "").startswith(_t("diferente")) for e in eds):
        res.avisos.append(_t("Com só duas edições, cor e brilho são a diferença ENTRE elas: a medida não diz qual é a "
                          "fiel. Uma terceira edição (ou o que as análises dizem) desempata."))


def _pct(v):
    if v is None:
        return "—"
    if v > 5:
        return _t("mais de 500%")
    return "%s%%" % core.num(100 * v)


# ----------------------------------------------------------------- texto para a IA
def resumo_texto(res):
    """Fatos medidos, em texto simples, para a IA local usar (e citar como 'MEDIDO')."""
    linhas = ["Comparação de %d quadro(s) iguais nas capturas (escala comum de ≈%d linhas):" % (
        len(res.pares), res.escala_comum)]
    for e in res.edicoes:
        x = e.medidas
        linhas.append("- %s (%s): DNR medido: %s; grão %s e textura fina %s em relação às outras; enquadramento: %s; "
                      "cor: %s. %s" % (e.nome, x.get("resolucao", "?"), x.get("dnr", "?"), _pct(x.get("grao_rel")),
                                       _pct(x.get("textura_rel")), x.get("enquadramento", "?"), x.get("cor", "?"),
                                       " ".join(e.achados)))
    for a in res.avisos:
        linhas.append(_t("Aviso: ") + a)
    return "\n".join(linhas)
