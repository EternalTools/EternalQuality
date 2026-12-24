# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_placar.py - notas por criterio, nota final e o texto "por que venceu".

Criterios (pesos padrao; mudam em Opcoes). O audio NAO entra: a musica vem depois, pelo EternalDub.

  resolucao   35  Detalhe verdadeiro (o que as outras copias confirmam), por faixa de frequencia; sem outra fonte
                  alinhada, o espectro do proprio arquivo (corte/penhasco = ampliacao).
  compressao  20  Blocos de compressao (degrau na grade 8x8) e bits por pixel.
  ruido       10  Energia que so aquela copia tem nas faixas que as outras confirmam (ruido, chuvisco, mosquitos);
                  sem outra fonte, o ruido medido nas partes lisas.
  movimento   15  Quadros mesclados (conversao de padrao), pente queimado, cadencia pior que a das outras.
  imagem      15  Imagem completa: quanto da cena aparece (corte das bordas), logo/marca d'agua, proporcao errada.
  cores        5  Pretos esmagados / brancos estourados / saturacao muito diferente das outras copias.
"""
from __future__ import annotations

import math

import numpy as np

import EternalQuality_core as core
from EternalQuality_idioma import _t

PESOS_PADRAO = {"resolucao": 35, "compressao": 20, "ruido": 10, "movimento": 15, "imagem": 15, "cores": 5}
NOMES = {"resolucao": _t("Resolução real"), "compressao": _t("Compressão"), "ruido": _t("Ruído e artefatos"),
         "movimento": _t("Movimento"), "imagem": _t("Imagem completa"), "cores": _t("Cores e níveis")}
EXPLICA = {
    "resolucao": _t("Detalhe de verdade (confirmado pelas outras cópias), em linhas de TV por altura da imagem."),
    "compressao": _t("Blocos de compressão visíveis e quantos bits cada pixel recebe."),
    "ruido": _t("Ruído, chuvisco e \"mosquitos\" que só esta cópia tem."),
    "movimento": _t("Quadros mesclados (conversão PAL↔NTSC), pente queimado, quadros repetidos."),
    "imagem": _t("Quanto da cena aparece, logo de TV/marca d'água, proporção da tela."),
    "cores": _t("Pretos esmagados, brancos estourados, cores desbotadas."),
}


def _pct(x, casas=0):
    return core.num(100.0 * x, casas) + "%"


def _tvl(x):
    return "%d" % int(round(x / 10.0) * 10) if x and x == x else "?"


# ----------------------------------------------------------------- detalhe (espectro cruzado)
def _resolucao_util(S, N, centros, edges):
    """Maior frequencia (TVL) com sinal verificado >= ruido, interpolando o cruzamento (SNR suavizado entre
    faixas vizinhas: a estimativa de uma faixa so e ruidosa)."""
    snr = np.asarray(S) / np.maximum(np.asarray(N), 1e-12)
    l = np.log(np.maximum(snr, 1e-9))
    if len(l) >= 3:
        l = np.convolve(np.pad(l, 1, mode="edge"), np.ones(3) / 3.0, mode="valid")
    snr = np.exp(l)
    ok = np.nonzero(snr >= 1.0)[0]
    if len(ok) == 0:
        return float(edges[0])
    b = int(ok[-1])
    if b + 1 < len(snr) and snr[b + 1] > 0:
        l0, l1 = math.log(max(snr[b], 1e-9)), math.log(max(snr[b + 1], 1e-9))
        fr = l0 / (l0 - l1) if l0 != l1 else 0.0
        return float(centros[b] + (centros[b + 1] - centros[b]) * max(0.0, min(1.0, fr)))
    return float(edges[b + 1])


def _avaliar_detalhe(res, idx):
    """
    Notas de resolucao e ruido pelo espectro cruzado. idx = fontes com detalhe medido.
    3 fontes ou mais ("chapeu"): sinal e ruido separados por fonte -> resolucao util verificada de cada uma.
    2 fontes ("par"): so a coerencia entre as duas e conhecida (sinal e ruido nao se separam por fonte): a nota
    compara a energia de detalhe de cada uma SO nas faixas em que as duas concordam, e a resolucao "em comum" e a
    mesma para as duas (cada uma ainda tem a sua resolucao pelo proprio espectro).
    """
    edges = res.tela["faixas"]
    centros = np.asarray(res.tela["centros"])
    larg = np.diff(edges)
    S = {i: np.asarray(res.participantes[i].tela["detalhe"]["S"]) for i in idx}
    N = {i: np.asarray(res.participantes[i].tela["detalhe"]["N"]) for i in idx}
    P = {i: np.asarray(res.participantes[i].tela["detalhe"]["P"]) for i in idx}
    w = larg * (1.0 + centros / 250.0)
    out = {}
    if len(idx) == 2:
        i, j = idx
        g2 = {s: np.clip(S[i][s] / np.maximum(P[i][s], 1e-12), 0, 1) for s in range(3)}
        coer = {s: _resolucao_util(g2[s], 1 - g2[s], centros, edges) for s in range(3)}
        Pmax = np.maximum(P[i][0], P[j][0])
        usar = g2[0] >= 0.1
        for k in idx:
            r = np.sqrt(np.clip(P[k][0] / np.maximum(Pmax, 1e-12), 0, 1))
            den = float(np.sum((w * g2[0])[usar])) or 1.0
            out[k] = {"modo": "par", "detalhe": float(np.sum((w * g2[0] * r)[usar]) / den),
                      "tvl_comum_h": coer[1], "tvl_comum_v": coer[2], "tvl_comum": coer[0],
                      "frac_ruido": None, "energia_nao_verificavel": 0.0, "curva": r.tolist(),
                      "coerencia": g2[0].tolist()}
        m = max(out[k]["detalhe"] for k in idx) or 1.0
        for k in idx:
            out[k]["detalhe"] /= m
        return out
    for i in idx:
        out[i] = {"modo": "chapeu", "tvl_h": _resolucao_util(S[i][1], N[i][1], centros, edges),
                  "tvl_v": _resolucao_util(S[i][2], N[i][2], centros, edges),
                  "tvl": _resolucao_util(S[i][0], N[i][0], centros, edges)}
    Smax = np.max([S[i][0] for i in idx], axis=0)
    # faixas "verificaveis": pelo menos duas fontes com sinal >= ruido (acima disso a estimativa de cada uma e so
    # ruido estatistico e nao serve para comparar)
    conf = np.sum([S[i][0] >= N[i][0] for i in idx], axis=0) >= 2
    if not conf.any():
        conf = centros <= centros[min(2, len(centros) - 1)]
    for i in idx:
        r = np.sqrt(np.clip(S[i][0] / np.maximum(Smax, 1e-12), 0, 1))
        den = float(np.sum(w[conf])) or 1.0
        out[i]["detalhe"] = float(np.sum(w[conf] * r[conf]) / den)
        sel = conf & (centros >= 100)
        if sel.any():
            out[i]["frac_ruido"] = float(np.sum(N[i][0][sel]) / max(1e-12, np.sum(P[i][0][sel])))
        else:
            out[i]["frac_ruido"] = None
        # detalhe que so esta copia tem acima da resolucao das outras (nao verificavel)
        outras = [out[j]["tvl"] for j in idx if j != i]
        lim = max(outras) if outras else 0
        acima = centros > lim * 1.15
        if acima.any():
            e_acima = float(np.sum(P[i][0][acima]))
            e_total = float(np.sum(P[i][0][centros >= 100])) or 1.0
            out[i]["energia_nao_verificavel"] = e_acima / e_total
        else:
            out[i]["energia_nao_verificavel"] = 0.0
        out[i]["curva"] = r.tolist()
    m = max(out[k]["detalhe"] for k in idx) or 1.0
    ef = {k: math.sqrt(max(1.0, out[k]["tvl_h"]) * max(1.0, out[k]["tvl_v"])) for k in idx}
    mef = max(ef.values()) or 1.0
    for k in idx:
        # metade pela curva de detalhe (quanto de cada faixa sobrou), metade pela resolucao util (onde acaba)
        out[k]["detalhe"] = 0.5 * out[k]["detalhe"] / m + 0.5 * ef[k] / mef
    m = max(out[k]["detalhe"] for k in idx) or 1.0
    for k in idx:
        out[k]["detalhe"] /= m
    return out


# ----------------------------------------------------------------- notas
def calcular(res, pesos=None):
    pesos = dict(PESOS_PADRAO, **{k: float(v) for k, v in (pesos or {}).items() if k in PESOS_PADRAO})
    res.pesos = pesos
    parts = res.participantes
    n = len(parts)
    comparaveis = [i for i in range(n) if parts[i].mapa is not None and parts[i].mapa.cobertura >= 0.3]
    det_idx = [i for i in comparaveis if parts[i].tela.get("detalhe")]
    det = _avaliar_detalhe(res, det_idx) if len(det_idx) >= 2 and res.tela.get("faixas") else {}
    notas = []
    obs = []
    for i, p in enumerate(parts):
        c, o = {}, []
        tec, nat, mov, tela = p.tec, p.nat, p.mov, p.tela
        # --- resolucao
        if i in det:
            d = det[i]
            c["resolucao"] = 100.0 * d["detalhe"]
            nat["modo_detalhe"] = d["modo"]
            nat["curva_detalhe"] = d["curva"]
            nat["frac_ruido"] = d["frac_ruido"]
            nat["nao_verificavel"] = d["energia_nao_verificavel"]
            if d["modo"] == "chapeu":
                nat["tvl_h"], nat["tvl_v"], nat["tvl"] = d["tvl_h"], d["tvl_v"], d["tvl"]
                nat["fonte_resolucao"] = _t("verificada pelas outras cópias")
            else:
                nat["tvl_h"], nat["tvl_v"] = nat.get("tvl_h_nativo", 0), nat.get("tvl_v_nativo", 0)
                nat["tvl"] = min(nat["tvl_h"], nat["tvl_v"])
                nat["tvl_comum"] = d["tvl_comum"]
                nat["tvl_comum_h"], nat["tvl_comum_v"] = d["tvl_comum_h"], d["tvl_comum_v"]
                nat["fonte_resolucao"] = _t("espectro do arquivo (com 2 fontes só o detalhe em comum é verificável)")
        else:
            nat["tvl_h"], nat["tvl_v"] = nat.get("tvl_h_nativo", 0), nat.get("tvl_v_nativo", 0)
            nat["tvl"] = min(nat["tvl_h"], nat["tvl_v"]) if nat["tvl_h"] and nat["tvl_v"] else 0
            nat["fonte_resolucao"] = _t("espectro do arquivo")
            # sem comparacao: resolucao pelo espectro, relativa a melhor
            c["resolucao"] = None
        if nat.get("ampliado"):
            oe = nat.get("origem_estimada") or [0, 0]
            o.append(_t("AMPLIADO: o detalhe acaba bem antes do limite do arquivo nas duas direções — a imagem de "
                     "origem tinha ≈ %d×%d pixels (%s × %s linhas)") % (oe[0], oe[1], _tvl(nat.get("tvl_h_nativo")),
                                                                     _tvl(nat.get("tvl_v_nativo"))))
        if nat.get("modo_detalhe") == "chapeu":
            aw, ah = tec["area_wh"]
            grade_h = aw / max(1e-6, tela.get("dar_certa") or tec["dar_ativa"])
            nat["ocupacao"] = [(nat.get("tvl_h") or 0) / max(1.0, grade_h), (nat.get("tvl_v") or 0) / max(1.0, ah)]
        her = nat.get("herdado")
        if her:
            o.append(_t("Degrau periódico a cada %s px fora da grade do codec: blocos de uma compressão anterior "
                     "(cópia de uma cópia, provavelmente ampliada)") % core.num(her["periodo"], 1))
        ia = [a for a in tec.get("assinaturas", []) if _t("IA") in a or "Topaz" in a or _t("etiqueta") in a]
        if ia:
            o.append(_t("Etiquetas indicam processamento: ") + "; ".join(ia))
        if nat.get("nao_verificavel", 0) > 0.25 and tec["altura"] >= 1.6 * max(
                [parts[j].tec["altura"] for j in comparaveis if j != i] or [0]) and (nat.get("ruido") or 9) < 1.0:
            o.append(_t("Detalhe acima do que as outras cópias mostram e quase sem ruído: pode ser um scan novo do "
                     "filme OU reconstrução por IA (não dá para confirmar)"))
        # --- compressao
        if tec.get("sem_perda"):
            c["compressao"] = 100.0
        else:
            B = nat.get("blocos", 0.0)
            # calibrado com MPEG-2/XviD/H.264 de um DVD: ~0,25 = DVD bom; 0,5 = blocos aparecem; 1,0 = muitos
            pen_b = 60.0 * min(1.0, max(0.0, (B - 0.15) / 0.85)) ** 0.8
            px = min(tec["largura"] * tec["altura"], 720 * 576)
            bpp_sd = tec["bitrate"] / max(1.0, px * tec["fps"]) * tec["eficiencia"]
            pen_bpp = max(0.0, min(25.0, (0.30 - bpp_sd) / 0.30 * 25.0))
            c["compressao"] = max(0.0, 100.0 - pen_b - pen_bpp)
            tec["bpp_sd"] = bpp_sd
            if B >= 0.5:
                o.append(_t("Blocos de compressão visíveis (degrau %s maior nas bordas da grade 8×8)") % _pct(B))
        # --- ruido
        if nat.get("frac_ruido") is not None:
            fr = nat["frac_ruido"]
            c["ruido"] = max(0.0, 100.0 * (1.0 - fr) ** 0.8)
        elif nat.get("ruido") is not None:
            c["ruido"] = max(0.0, 100.0 - max(0.0, nat["ruido"] - 1.0) * 12.0)
        else:
            c["ruido"] = 80.0
        # --- movimento
        pen = 0.0
        m = mov.get("mesclados", 0.0) or 0.0
        if m >= 0.05:
            pen += min(70.0, 300.0 * m)
            o.append(_t("%s dos quadros são MESCLAS de dois quadros (conversão de padrão PAL↔NTSC mal feita: "
                     "fantasmas no movimento)") % _pct(m))
        if mov.get("pente"):
            pen += 45.0
            o.append(_t("Entrelaçamento queimado na imagem (pente nas bordas quando há movimento)"))
        notas_unicos = [parts[j].mov.get("unicos_por_s") for j in comparaveis if j != i and
                        parts[j].mov.get("unicos_por_s")]
        u = mov.get("unicos_por_s")
        if u and notas_unicos:
            med = float(np.median(notas_unicos))
            if u < 0.85 * med:
                pen += min(30.0, 60.0 * (1 - u / med))
                o.append(_t("Menos instantes de movimento por segundo que as outras (%s contra %s): cópia "
                         "desentrelaçada/convertida que perdeu parte do movimento, ou quadros repetidos")
                         % (core.num(u, 1), core.num(med, 1)))
        c["movimento"] = max(0.0, 100.0 - pen)
        # --- imagem completa
        pen = 0.0
        mostra = tela.get("mostra")
        if mostra is not None and mostra < 0.995:
            pen += min(50.0, (1.0 - mostra) * 200.0)
            cortes = []
            if tela.get("mostra_larg", 1) < 0.985:
                cortes.append(_t("%s a menos na largura") % _pct(1 - tela["mostra_larg"], 1))
            if tela.get("mostra_alt", 1) < 0.985:
                cortes.append(_t("%s a menos na altura") % _pct(1 - tela["mostra_alt"], 1))
            if cortes:
                o.append(_t("Mostra menos da cena que a cópia mais completa (%s)") % ", ".join(cortes))
        lg = tela.get("logo")
        if lg:
            pen += 35.0
            o.append(_t("Logo / marca d'água fixa no %s") % lg["onde"])
        if tela.get("proporcao_errada"):
            pen += 15.0
            o.append(_t("Proporção errada: o arquivo diz %s, a imagem é %s (fica %s %s). Dá para consertar SEM PERDA "
                     "mudando só a marca de proporção no MKV") % (
                         _proporcao(tec["dar_ativa"]), _proporcao(tela["dar_certa"]),
                         _t("esticada") if tela["proporcao_q"] > 1 else _t("achatada"), _pct(abs(tela["proporcao_q"] - 1), 1)))
        elif tec.get("proporcao_suspeita") and "proporcao_q" not in tela:
            o.append(_t("Proporção talvez errada: %d×%d com pixel quadrado (DVD sem a marca de proporção?)")
                     % (tec["largura"], tec["altura"]))
        if tec.get("barras"):
            o.append(_t("Barras pretas: ") + tec["barras"])
        c["imagem"] = max(0.0, 100.0 - pen)
        # --- cores e niveis
        pen = 0.0
        niv = nat.get("niveis") or {}
        outros_niv = [parts[j].nat.get("niveis") for j in comparaveis if j != i and parts[j].nat.get("niveis")]
        if niv and outros_niv:
            for k, nome in (("preto", _t("Pretos esmagados")), ("branco", _t("Brancos estourados"))):
                med = float(np.median([x[k] for x in outros_niv]))
                ex = niv[k] - med
                if ex > 0.03:
                    pen += min(40.0, ex * 400.0)
                    o.append(_t("%s (%s da imagem no limite, contra %s nas outras)") % (nome, _pct(niv[k], 1), _pct(med, 1)))
            sat_med = float(np.median([x["saturacao"] for x in outros_niv]))
            if sat_med > 4 and niv["saturacao"] < 0.75 * sat_med:
                pen += 15.0
                o.append(_t("Cores desbotadas (saturação %s das outras)") % _pct(niv["saturacao"] / sat_med))
            elif sat_med > 4 and niv["saturacao"] > 1.4 * sat_med:
                pen += 8.0
                o.append(_t("Cores exageradas (saturação %s das outras)") % _pct(niv["saturacao"] / sat_med))
        c["cores"] = max(0.0, 100.0 - pen)
        if p.mapa is not None and p.mapa.outra_edicao and p.mapa.cobertura >= 0.3:
            o.append(_t("Outra edição do clipe: só %s bate com a referência") % _pct(p.mapa.cobertura))
        if mov.get("entrelacado_conteudo") and not mov.get("pente"):
            o.append(_t("Imagem entrelaçada em %d%% dos quadros com movimento: o player precisa desentrelaçar (o "
                     "Ambário faz isso sozinho)") % round(100 * (mov.get("frac_entrelacado") or 0)))
        total = sum(pesos[k] * (c[k] or 0) for k in pesos) / max(1e-9, sum(pesos.values()))
        if p.mapa is not None and p.mapa.cobertura < 0.3:
            total *= 0.5
            o.append(_t("O clipe da referência quase não aparece aqui: nota pela metade"))
        notas.append({"total": total, "criterios": c})
        obs.append(o)
    # ampliada pela comparacao: tem bem mais pixels que outra copia, mas nao mais detalhe confirmado
    for i in comparaveis:
        ni, ti = parts[i].nat, parts[i].tec
        if ni.get("modo_detalhe") != "chapeu" or ni.get("ampliado"):
            continue
        for j in comparaveis:
            nj, tj = parts[j].nat, parts[j].tec
            if j == i or nj.get("modo_detalhe") != "chapeu":
                continue
            if ti["area_wh"][1] >= 1.3 * tj["area_wh"][1] and (ni.get("tvl") or 0) <= 1.1 * (nj.get("tvl") or 0):
                ni["ampliado_por_comparacao"] = parts[j].letra
                obs[i].append(_t("AMPLIADA: tem %d linhas de imagem contra %d de %s, mas não mais detalhe confirmado "
                              "(≈ %s contra %s linhas úteis)") % (ti["area_wh"][1], tj["area_wh"][1], parts[j].letra,
                                                                  _tvl(ni.get("tvl")), _tvl(nj.get("tvl"))))
                break
    ocups = [min(parts[i].nat["ocupacao"]) for i in comparaveis if parts[i].nat.get("ocupacao")]
    if len(ocups) >= 2 and max(ocups) <= 0.65:
        aviso = (_t("Todas as cópias têm bem menos detalhe que os pixels do arquivo (a melhor usa ≈ %s da resolução): "
                 "o master deste clipe já é suave — a diferença entre elas está na compressão e no que cada uma "
                 "perdeu a mais.") % _pct(max(ocups)))
        if aviso not in res.avisos:
            res.avisos.append(aviso)
    # fontes sem detalhe cruzado: nota de resolucao pelo espectro do arquivo, relativa a melhor
    tvls = [math.sqrt(max(1.0, parts[i].nat["tvl_h"]) * max(1.0, parts[i].nat["tvl_v"])) for i in range(n)]
    mx = max(tvls) if tvls else 1.0
    for i in range(n):
        if notas[i]["criterios"].get("resolucao") is None:
            notas[i]["criterios"]["resolucao"] = 100.0 * tvls[i] / mx
            c = notas[i]["criterios"]
            notas[i]["total"] = sum(pesos[k] * c[k] for k in pesos) / max(1e-9, sum(pesos.values()))
            if parts[i].mapa is not None and parts[i].mapa.cobertura < 0.3:
                notas[i]["total"] *= 0.5
    res.notas = notas
    for i, p in enumerate(parts):
        p.nat["observacoes"] = obs[i]
    res.ordem = sorted(range(n), key=lambda i: -notas[i]["total"])
    res.porque, res.contra = porque(res)


def _proporcao(x):
    for r, nome in ((4 / 3, "4:3"), (16 / 9, "16:9"), (5 / 4, "5:4"), (3 / 2, "3:2"), (1.85, "1,85:1"),
                    (2.35, "2,35:1"), (2.39, "2,39:1"), (1.66, "1,66:1"), (11 / 8, "11:8"), (14 / 9, "14:9")):
        if abs(x / r - 1) < 0.012:
            return nome
    return core.num(x, 2) + ":1"


def _frase(c, W, S, pW, pS, res):
    """Frase concreta para o criterio c, do vencedor W contra o segundo S (participantes)."""
    a, b = pW.letra, pS.letra

    def res_nota(i, k):
        return res.notas[i]["criterios"][k]
    if c == "resolucao":
        if pW.nat.get("modo_detalhe") == "par":
            f = (_t("Mais detalhe na faixa que as duas cópias têm em comum (até ≈ %s linhas): %s guarda só %s da "
                 "energia de detalhe de %s") % (_tvl(pW.nat.get("tvl_comum")), b,
                                               _pct(res_nota(S, "resolucao") / max(1e-9, res_nota(W, "resolucao"))),
                                               a))
        else:
            f = _t("Mais detalhe de verdade: ≈ %s × %s linhas úteis (horizontal × vertical) contra %s × %s de %s") % (
                _tvl(pW.nat.get("tvl_h")), _tvl(pW.nat.get("tvl_v")), _tvl(pS.nat.get("tvl_h")),
                _tvl(pS.nat.get("tvl_v")), b)
        if pS.nat.get("ampliado"):
            f += _t(" (%s é ampliado)") % b
        return f
    if c == "compressao":
        return _t("Compressão mais leve: %s de bloco contra %s; %s Mb/s em %s contra %s Mb/s em %s") % (
            _pct(pW.nat.get("blocos", 0)), _pct(pS.nat.get("blocos", 0)), core.num(pW.tec["bitrate"] / 1e6, 1),
            pW.tec["nome_codec"], core.num(pS.tec["bitrate"] / 1e6, 1), pS.tec["nome_codec"])
    if c == "ruido":
        if pW.nat.get("frac_ruido") is not None and pS.nat.get("frac_ruido") is not None:
            return _t("Menos ruído/artefatos: %s da energia de detalhe é ruído, contra %s em %s") % (
                _pct(pW.nat["frac_ruido"]), _pct(pS.nat["frac_ruido"]), b)
        return _t("Menos ruído (%s contra %s níveis)") % (core.num(pW.nat.get("ruido") or 0, 1),
                                                       core.num(pS.nat.get("ruido") or 0, 1))
    if c == "movimento":
        partes = []
        if (pS.mov.get("mesclados") or 0) >= 0.05:
            partes.append(_t("%s tem %s de quadros mesclados") % (b, _pct(pS.mov["mesclados"])))
        if pS.mov.get("pente"):
            partes.append(_t("%s tem pente queimado") % b)
        if not partes:
            partes.append(_t("cadência mais fiel"))
        return _t("Movimento mais limpo: ") + "; ".join(partes)
    if c == "imagem":
        partes = []
        if pS.tela.get("logo") and not pW.tela.get("logo"):
            partes.append(_t("sem logo (%s tem logo no %s)") % (b, pS.tela["logo"]["onde"]))
        if (pW.tela.get("mostra") or 0) > (pS.tela.get("mostra") or 0) + 0.005:
            partes.append(_t("mostra mais da cena (%s contra %s)") % (_pct(pW.tela["mostra"]), _pct(pS.tela["mostra"])))
        if pS.tela.get("proporcao_errada") and not pW.tela.get("proporcao_errada"):
            partes.append(_t("proporção certa (%s está em %s em vez de %s)") % (
                b, _proporcao(pS.tec["dar_ativa"]), _proporcao(pS.tela["dar_certa"])))
        return _t("Imagem mais completa: ") + ("; ".join(partes) if partes else _t("enquadramento melhor"))
    if c == "cores":
        return _t("Níveis e cores mais fiéis (menos pretos esmagados/brancos estourados)")
    return NOMES[c]


def porque(res):
    if len(res.ordem) < 2:
        return ([], [])
    W, S = res.ordem[0], res.ordem[1]
    pW, pS = res.participantes[W], res.participantes[S]
    cW, cS = res.notas[W]["criterios"], res.notas[S]["criterios"]
    tot = sum(res.pesos.values())
    difs = []
    for k, w in res.pesos.items():
        d = (cW[k] - cS[k]) * w / tot
        difs.append((d, k))
    a_favor = [(d, k) for d, k in sorted(difs, reverse=True) if d >= 0.4]
    contra = [(d, k) for d, k in sorted(difs) if d <= -0.4]
    pro = [_t("%s  (+%s pontos)") % (_frase(k, W, S, pW, pS, res), core.num(d, 1)) for d, k in a_favor]
    dif_total = res.notas[W]["total"] - res.notas[S]["total"]
    if dif_total < 1.0:
        pro.insert(0, _t("Empate técnico com %s: as duas cópias são praticamente iguais na imagem (diferença de %s "
                      "ponto). Qualquer uma serve; %s ficou na frente por pouco.") % (pS.letra, core.num(dif_total, 1),
                                                                                   pW.letra))
    con = []
    for d, k in contra:
        con.append(_t("%s: %s é melhor (%s pontos)") % (NOMES[k], pS.letra, core.num(d, 1)))
    return pro, con


def resumo_vencedor(res):
    if not res.ordem:
        return ""
    W = res.ordem[0]
    p = res.participantes[W]
    t = _t("%s · %s — nota %s") % (p.letra, p.fonte.nome, core.num(res.notas[W]["total"], 1))
    if len(res.ordem) > 1:
        S = res.ordem[1]
        t += " (2º: %s, %s)" % (res.participantes[S].letra, core.num(res.notas[S]["total"], 1))
    return t
