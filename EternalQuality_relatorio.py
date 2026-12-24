# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_relatorio.py - relatorio HTML autocontido da comparacao (abre em qualquer navegador, sem internet).

Tem: o vencedor e o porque, o placar por criterio, a LUPA (o mesmo instante em todas as fontes: o quadro inteiro de
cada uma como ela e, e o mesmo pedaco das fontes alinhadas, para ampliar), o grafico do detalhe por faixa, a ficha
tecnica de cada fonte, onde o clipe estava em cada arquivo e como foi exportado. No fim, o JSON com todas as medidas
(<script type="application/json" id="dados-eternalquality">), para outros programas lerem.
"""
from __future__ import annotations

import base64
import html
import json
import math
import os

import EternalQuality_core as core
import EternalQuality_exportar as exp
import EternalQuality_localizar as loc
import EternalQuality_placar as placar
from EternalQuality_idioma import _t

CORES = ["#3ddc84", "#4aa3ff", "#ff9f43", "#ffd43b", "#ff5c5c", "#4dd0e1", "#c084fc", "#f472b6", "#a3e635",
         "#fb7185"]

CSS = """
:root { --fundo:#15171c; --painel:#1d2027; --borda:#2c313b; --texto:#e8e8e8; --apagado:#8a8f98; --verde:#3ddc84;
        --azul:#4aa3ff; --laranja:#ff9f43; --amarelo:#ffd43b; --vermelho:#ff5c5c; --ciano:#4dd0e1; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--fundo); color: var(--texto); font: 15px/1.5 "Segoe UI", system-ui, sans-serif; }
main { max-width: 1240px; margin: 0 auto; padding: 28px 24px 60px; }
h1 { font-size: 26px; margin: 0 0 2px; } h2 { font-size: 19px; margin: 34px 0 10px; border-bottom: 1px solid var(--borda); padding-bottom: 6px; }
h3 { font-size: 15px; margin: 18px 0 6px; color: var(--ciano); }
.sub { color: var(--apagado); font-size: 13px; }
.cab { display: flex; gap: 16px; align-items: center; }
.cab svg { flex: none; }
.linha-vermelha { height: 3px; width: 180px; background: var(--vermelho); border-radius: 2px; margin: 10px 0 18px; }
.cartao { background: var(--painel); border: 1px solid var(--borda); border-radius: 12px; padding: 16px 18px; }
.vencedor { border-color: var(--verde); }
.vencedor .titulo { font-size: 21px; font-weight: 700; }
.letra { display: inline-flex; width: 28px; height: 28px; border-radius: 8px; align-items: center;
         justify-content: center; font-weight: 800; color: #111; margin-right: 8px; }
ul.pro li::marker { content: "✓  "; color: var(--verde); } ul.contra li::marker { content: "–  "; color: var(--laranja); }
ul { margin: 6px 0 6px 4px; padding-left: 22px; }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
th, td { padding: 7px 8px; border-bottom: 1px solid #262a33; text-align: left; vertical-align: top; }
th { color: var(--apagado); font-weight: 600; }
td.n { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.barra { background: #262a33; border-radius: 5px; height: 9px; width: 120px; display: inline-block; vertical-align: middle; }
.barra > i { display: block; height: 100%; border-radius: 5px; background: var(--verde); }
.nota { font-weight: 700; }
.c-bom { color: var(--verde); } .c-medio { color: var(--amarelo); } .c-ruim { color: var(--vermelho); }
.grade { display: grid; gap: 10px; }
.lupa figure { margin: 0; background: #0f1115; border: 1px solid var(--borda); border-radius: 10px; padding: 8px; }
.lupa figcaption { font-size: 12.5px; color: var(--apagado); margin-top: 4px; }
.lupa img { display: block; max-width: 100%; height: auto; border-radius: 4px; }
.recortes img { image-rendering: pixelated; cursor: zoom-in; width: 100%; }
.recortes.z2 img { cursor: zoom-out; }
.recortes-caixa { overflow: auto; }
.antes-depois { position: relative; margin: 8px 0 14px; border: 1px solid var(--borda); border-radius: 10px;
               overflow: hidden; background: #0f1115; user-select: none; }
.antes-depois img { display: block; width: 100%; height: auto; }
.antes-depois .cima { position: absolute; inset: 0; clip-path: inset(0 50% 0 0); }
.antes-depois .linha { position: absolute; top: 0; bottom: 0; left: 50%; width: 2px; margin-left: -1px;
                       background: rgba(255,255,255,.92); pointer-events: none; }
.antes-depois .linha::after { content: "◀ ▶"; position: absolute; top: 50%; left: 50%; transform: translate(-50%,-50%);
                              width: 34px; height: 34px; border-radius: 50%; border: 2px solid #fff; background: rgba(15,17,21,.65);
                              color: #fff; font-size: 9px; display: flex; align-items: center; justify-content: center; }
.antes-depois .rot { position: absolute; top: 10px; padding: 4px 10px; border-radius: 7px; background: rgba(15,17,21,.75);
                     font-size: 13px; pointer-events: none; }
.antes-depois .rot.esq { left: 10px; } .antes-depois .rot.dir { right: 10px; }
.antes-depois input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: ew-resize; }
.aviso { border-left: 4px solid var(--amarelo); background: #2a2614; padding: 8px 12px; border-radius: 6px; margin: 8px 0; }
.ficha td:first-child { color: var(--apagado); width: 220px; }
.obs li { margin: 2px 0; }
.mono { font-family: Consolas, "Cascadia Mono", monospace; font-size: 12.5px; word-break: break-all; }
.legenda { display: flex; flex-wrap: wrap; gap: 14px; font-size: 13px; margin: 6px 0; }
.legenda span::before { content: ""; display: inline-block; width: 14px; height: 4px; border-radius: 2px; margin-right: 6px;
                        vertical-align: middle; background: var(--c); }
.metodo p { color: #c9ccd2; margin: 6px 0; font-size: 14px; }
footer { margin-top: 40px; color: var(--apagado); font-size: 12.5px; }
@media print { body { background: #fff; color: #111; } .cartao, .lupa figure { background: #fff; border-color: #ccc; }
  th { color: #555; } .sub, footer { color: #555; } }
"""

JS = """
document.querySelectorAll('.antes-depois').forEach(function (c) {
  var r = c.querySelector('input'), cima = c.querySelector('.cima'), linha = c.querySelector('.linha');
  r.addEventListener('input', function () {
    var f = r.value / 10;
    cima.style.clipPath = 'inset(0 ' + (100 - f) + '% 0 0)';
    linha.style.left = f + '%';
  });
});
document.querySelectorAll('.recortes').forEach(function (g) {
  g.addEventListener('click', function () {
    var z = g.classList.contains('z2') ? (g.classList.remove('z2'), g.classList.add('z3'), 3) :
            g.classList.contains('z3') ? (g.classList.remove('z3'), 1) : (g.classList.add('z2'), 2);
    g.querySelectorAll('img').forEach(function (im) { im.style.width = (100 * z) + '%'; });
  });
});
"""


def _e(x):
    return html.escape(str(x if x is not None else ""))


def _img(png_bytes, alt=""):
    return '<img alt="%s" src="data:image/png;base64,%s">' % (_e(alt), base64.b64encode(png_bytes).decode("ascii"))


def _antes_depois(res, lp):
    """
    1.5: deslizador antes/depois com o 1o e o 2o colocados, nas telas comuns ALINHADAS (o mesmo ponto da imagem
    dos dois lados da linha). Sem as telas alinhadas (resultado antigo) ou com uma copia so, nada.
    """
    al = lp.get("alinhadas") or {}
    letras = [res.participantes[i].letra for i in res.ordem if res.participantes[i].letra in al][:2]
    if len(letras) < 2:
        return ""
    nomes = {p.letra: p.fonte.nome for p in res.participantes}
    pos = {res.participantes[i].letra: n + 1 for n, i in enumerate(res.ordem)}
    rot = ['<span class="rot %s"><b>%s</b> · %dº · %s</span>' % (lado, _e(l), pos[l], _e(nomes.get(l, "")))
           for lado, l in zip(("esq", "dir"), letras)]
    return ('<div class="antes-depois">%s<div class="cima">%s</div><div class="linha"></div>%s'
            '<input type="range" min="0" max="1000" value="500" aria-label="%s"></div>') % (
        _img(al[letras[1]], letras[1]), _img(al[letras[0]], letras[0]), "".join(rot),
        _e(_t("Arraste para comparar")))


def _cor_nota(v):
    return "c-bom" if v >= 80 else ("c-medio" if v >= 60 else "c-ruim")


def _logo_svg(s=56):
    """Logo (o mesmo desenho do icone): tela azul com a lupa e as barras de qualidade."""
    return """<svg width="%d" height="%d" viewBox="0 0 100 100"><rect x="2" y="2" width="96" height="96" rx="20" fill="#1d2027"/>
<rect x="14" y="18" width="62" height="44" rx="7" fill="#14202e" stroke="#4aa3ff" stroke-width="4.5"/>
<rect x="22" y="44" width="8" height="11" rx="2" fill="#ff9f43"/><rect x="34" y="36" width="8" height="19" rx="2" fill="#ffd43b"/>
<rect x="46" y="27" width="8" height="28" rx="2" fill="#3ddc84"/>
<line x1="17" y1="79" x2="58" y2="79" stroke="#ff5c5c" stroke-width="4.5" stroke-linecap="round"/>
<circle cx="72" cy="70" r="14" fill="none" stroke="#3ddc84" stroke-width="5"/><line x1="82" y1="80" x2="91" y2="89" stroke="#3ddc84" stroke-width="6" stroke-linecap="round"/>
</svg>""" % (s, s)


def grafico_detalhe(res, largura=1000, altura=330):
    """Curva de detalhe (fracao da melhor fonte, por faixa) - SVG."""
    centros = res.tela.get("centros")
    if not centros:
        return ""
    parts = res.participantes
    linhas = [(p.letra, p.nat.get("curva_detalhe")) for p in parts if p.nat.get("curva_detalhe")]
    if not linhas:
        return ""
    m_esq, m_dir, m_cima, m_baixo = 54, 20, 18, 42
    W, H = largura - m_esq - m_dir, altura - m_cima - m_baixo
    x0, x1 = math.log(min(centros)), math.log(max(centros))

    def X(c):
        return m_esq + W * (math.log(c) - x0) / max(1e-9, x1 - x0)

    def Y(v):
        return m_cima + H * (1 - max(0.0, min(1.05, v)) / 1.05)
    partes = [_t('<svg viewBox="0 0 %d %d" width="100%%" role="img" aria-label="Detalhe por faixa">') % (largura, altura)]
    for v in (0, 0.25, 0.5, 0.75, 1.0):
        partes.append('<line x1="%d" x2="%d" y1="%.1f" y2="%.1f" stroke="#2c313b"/>' % (m_esq, m_esq + W, Y(v), Y(v)))
        partes.append('<text x="%d" y="%.1f" fill="#8a8f98" font-size="12" text-anchor="end">%d%%</text>'
                      % (m_esq - 8, Y(v) + 4, round(v * 100)))
    for c in centros:
        partes.append('<text x="%.1f" y="%d" fill="#8a8f98" font-size="11" text-anchor="middle">%d</text>'
                      % (X(c), m_cima + H + 18, round(c)))
    partes.append(_t('<text x="%d" y="%d" fill="#8a8f98" font-size="12" text-anchor="middle">linhas de TV por altura da '
                  'imagem (detalhe mais fino →)</text>') % (m_esq + W / 2, altura - 4))
    for k, (letra, curva) in enumerate(linhas):
        cor = CORES[(ord(letra) - 65) % len(CORES)]
        pts = " ".join("%.1f,%.1f" % (X(c), Y(v)) for c, v in zip(centros, curva))
        partes.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2.6" stroke-linejoin="round"/>'
                      % (pts, cor))
        for c, v in zip(centros, curva):
            partes.append('<circle cx="%.1f" cy="%.1f" r="3" fill="%s"/>' % (X(c), Y(v), cor))
    partes.append("</svg>")
    leg = "".join('<span style="--c:%s">%s</span>' % (CORES[(ord(l) - 65) % len(CORES)], _e(l)) for l, _ in linhas)
    return '<div class="legenda">%s</div>%s' % (leg, "".join(partes))


def _ficha(res, i):
    p = res.participantes[i]
    t, n, m, tl = p.tec, p.nat, p.mov, p.tela
    f = p.fonte
    linhas = []

    def add(rot, val):
        if val not in (None, "", []):
            linhas.append("<tr><td>%s</td><td>%s</td></tr>" % (_e(rot), val))
    add(_t("Arquivo"), '<span class="mono">%s</span>' % _e(f.caminho))
    add(_t("Contêiner"), _e(f.nome_formato or f.formato))
    if f.dvd_titulo is not None:
        dt = f.dvd_titulo
        add("DVD", _e(_t("título %d de %d · %s · %s · %d capítulos") % (dt.numero, len(f.dvd_titulos), dt.padrao,
                                                                    dt.aspecto, len(dt.capitulos))))
    add(_t("Vídeo"), _e("%s%s · %d×%d · %s · %s" % (t["nome_codec"], (" (" + t["perfil"] + ")") if t["perfil"] else "",
                                                 t["largura"], t["altura"], t["subamostragem"] or t["pix_fmt"],
                                                 "%d bits" % t["bits"])))
    add(_t("Proporção"), _e(_t("pixel %s · tela %s%s") % (core.num(t["sar"], 4), placar._proporcao(t["dar"]),
                                                  (_t(" · imagem útil %s") % placar._proporcao(tl["dar_certa"]))
                                                  if tl.get("dar_certa") else "")))
    add(_t("Quadros por segundo"), _e("%s · %s" % (core.num(t["fps"], 3), m.get("varredura", ""))))
    add(_t("Bitrate do vídeo no trecho"), _e(_t("%s Mb/s%s · %s bits/pixel (≈ %s em MPEG-2)") % (
        core.num(t["bitrate"] / 1e6, 2), "" if t["bitrate_medido"] else _t(" (declarado)"), core.num(t["bpp"], 3),
        core.num(t["bpp_eq"], 3))))
    if t.get("gop"):
        add(_t("Quadro-chave a cada"), _e("%s s" % core.num(t["gop"], 2)))
    add(_t("Área útil"), _e(_t("%d×%d px (%s do quadro)%s") % (t["area_wh"][0], t["area_wh"][1], placar._pct(t["area_frac"]),
                                                     (" · " + t["barras"]) if t["barras"] else "")))
    if tl.get("mostra") is not None:
        add(_t("Da cena mostrada"), _e(_t("%s da cópia mais completa") % placar._pct(tl["mostra"], 1)))
    add(_t("Resolução útil"), _e(_t("≈ %s × %s linhas (H × V) · %s") % (placar._tvl(n.get("tvl_h")), placar._tvl(n.get("tvl_v")),
                                                              n.get("fonte_resolucao", ""))))
    if n.get("tvl_comum"):
        add(_t("Detalhe em comum com a outra cópia"), _e(_t("até ≈ %s linhas") % placar._tvl(n["tvl_comum"])))
    add(_t("Espectro do arquivo"), _e(_t("corte em %s × %s linhas%s") % (
        placar._tvl(n.get("tvl_h_nativo")), placar._tvl(n.get("tvl_v_nativo")),
        _t(" · AMPLIADO (corte abrupto)") if n.get("ampliado") else _t(" · sem sinal de ampliação"))))
    add(_t("Blocos (grade 8×8)"), _e("%s horizontal · %s vertical" % (placar._pct(n.get("blocos_h", 0)),
                                                                  placar._pct(n.get("blocos_v", 0)))))
    if n.get("ruido") is not None:
        add(_t("Ruído nas partes lisas"), _e(_t("%s níveis (σ)") % core.num(n["ruido"], 2)))
    if n.get("frac_ruido") is not None:
        add(_t("Ruído/artefato no detalhe"), _e(_t("%s da energia") % placar._pct(n["frac_ruido"])))
    if m.get("unicos_por_s"):
        add(_t("Movimento"), _e(_t("%s instantes/s · %s quadros mesclados · %s repetidos") % (
            core.num(m["unicos_por_s"], 1), placar._pct(m.get("mesclados", 0)), placar._pct(m.get("repetidos", 0)))))
    niv = n.get("niveis")
    if niv:
        add(_t("Níveis"), _e(_t("pretos no limite %s · brancos no limite %s · saturação %s") % (
            placar._pct(niv["preto"], 1), placar._pct(niv["branco"], 1), core.num(niv["saturacao"], 1))))
    if f.audios:
        add(_t("Áudio (não entra na nota)"), _e(" | ".join(f.audios)))
    if t.get("assinaturas"):
        add(_t("Programas / origem"), _e("; ".join(t["assinaturas"])))
    if p.mapa is not None:
        add(_t("Onde está o clipe"), _e(loc.resumo_mapa(p.mapa, f)) if p.mapa.metodo != _t("referência") else
            _e(_t("referência: %s → %s") % (core.fmt_tempo(p.trecho[0]), core.fmt_tempo(p.trecho[1]))))
    add(_t("Tamanho do arquivo"), _e(core.tamanho_legivel(f.tamanho)))
    obs = n.get("observacoes") or []
    obs_html = ('<ul class="obs">%s</ul>' % "".join("<li>%s</li>" % _e(o) for o in obs)) if obs else \
        _t('<p class="sub">Nenhum defeito encontrado.</p>')
    return _t('<table class="ficha">%s</table><h3>Observações</h3>%s') % ("".join(linhas), obs_html)


def montar(res, export=None):
    parts = res.participantes
    W = res.ordem[0] if res.ordem else 0
    pW = parts[W]
    h = [_t("<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"),
         "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
         "<title>EternalQuality · %s</title><style>%s</style></head><body><main>" % (_e(res.clipe or _t("comparação")), CSS)]
    h.append(_t('<div class="cab">%s<div><div class="sub">EternalQuality · comparação de fontes · só a IMAGEM conta '
             '(o áudio vem depois, pelo EternalDub)</div><h1>%s</h1><div class="sub">%s · %d fonte%s · %s · %s</div>'
             '</div></div><div class="linha-vermelha"></div>') % (
                 _logo_svg(), _e(res.clipe or _t("Comparação")), _e(res.quando), len(parts), "" if len(parts) == 1 else "s",
                 _e(res.ffmpeg), _e(core.fmt_duracao(res.segundos))))
    for a in res.avisos:
        h.append('<div class="aviso">%s</div>' % _e(a))
    # vencedor
    cor = CORES[(ord(pW.letra) - 65) % len(CORES)]
    h.append('<div class="cartao vencedor"><div class="sub">MELHOR IMAGEM</div><div class="titulo">'
             '<span class="letra" style="background:%s">%s</span>%s</div><div class="sub mono">%s</div>' % (
                 cor, _e(pW.letra), _e(pW.fonte.nome), _e(pW.fonte.caminho)))
    h.append(_t('<p>Nota <b class="%s" style="font-size:20px">%s</b> de 100 · %s</p>') % (
        _cor_nota(res.notas[W]["total"]), core.num(res.notas[W]["total"], 1),
        _e(pW.fonte.resumo() + " · " + core.num(pW.tec["bitrate"] / 1e6, 1) + " Mb/s")))
    if res.porque:
        h.append(_t('<b>Por que venceu (contra o 2º colocado, %s):</b><ul class="pro">%s</ul>') % (
            _e(parts[res.ordem[1]].letra), "".join("<li>%s</li>" % _e(x) for x in res.porque)))
    if res.contra:
        h.append(_t('<b>Onde perde:</b><ul class="contra">%s</ul>') % "".join("<li>%s</li>" % _e(x) for x in res.contra))
    if export:
        h.append(_t('<h3>Exportado sem perda</h3><p class="mono">%s</p><ul>%s</ul>') % (
            _e(export.get("saida")), "".join("<li>%s</li>" % _e(x) for x in export.get("linhas", []))))
    h.append("</div>")
    # placar
    crit = list(placar.PESOS_PADRAO)
    h.append(_t("<h2>Placar</h2><table><tr><th>#</th><th>Fonte</th><th>Nota</th>%s<th>Resolução útil</th>"
             "<th>Vídeo</th></tr>") % "".join(_t('<th title="%s">%s<br><span class="sub">peso %s</span></th>') % (
                 _e(placar.EXPLICA[c]), _e(placar.NOMES[c]), core.num(res.pesos.get(c, 0))) for c in crit))
    for pos, i in enumerate(res.ordem):
        p = parts[i]
        nt = res.notas[i]
        cor = CORES[(ord(p.letra) - 65) % len(CORES)]
        h.append(_t('<tr><td>%dº</td><td><span class="letra" style="background:%s">%s</span>%s<div class="sub">%s</div>'
                 '</td><td class="n"><span class="nota %s">%s</span><br><span class="barra"><i style="width:%d%%">'
                 '</i></span></td>%s<td class="n">%s × %s</td><td>%s<div class="sub">%s Mb/s</div></td></tr>') % (
                     pos + 1, cor, _e(p.letra), _e(p.fonte.nome), _e(os.path.dirname(p.fonte.caminho)),
                     _cor_nota(nt["total"]), core.num(nt["total"], 1), round(nt["total"]),
                     "".join('<td class="n %s">%s</td>' % (_cor_nota(nt["criterios"][c]), core.num(nt["criterios"][c]))
                             for c in crit),
                     placar._tvl(p.nat.get("tvl_h")), placar._tvl(p.nat.get("tvl_v")), _e(p.fonte.resumo()),
                     core.num(p.tec["bitrate"] / 1e6, 1)))
    h.append("</table>")
    # lupa
    if res.lupas:
        h.append(_t("<h2>Lupa: o mesmo instante em todas as fontes</h2><p class=\"sub\">Primeiro, o 1º e o 2º "
                 "colocados, alinhados, um sobre o outro: arraste a linha para comparar. Depois, o quadro inteiro "
                 "como cada cópia é (com a proporção certa) e o mesmo pedaço das cópias alinhadas, sem "
                 "suavizar: clique para ampliar 2× e 3×.</p>"))
        letras = [p.letra for p in parts]
        for lp in res.lupas:
            ls = [l for l in letras if l in lp["inteiras"]]
            col = "repeat(%d, 1fr)" % max(1, min(len(ls), 4))
            h.append(_t("<h3>%s do clipe (tempo da referência)</h3>") % _e(core.fmt_tempo(lp["t_ref"])))
            h.append(_antes_depois(res, lp))
            h.append('<div class="grade lupa" style="grid-template-columns:%s">' % col)
            for l in ls:
                h.append("<figure>%s<figcaption><b>%s</b> · %s</figcaption></figure>" % (
                    _img(lp["inteiras"][l], l), _e(l), _e(parts[letras.index(l)].fonte.nome)))
            h.append("</div>")
            h.append('<div class="grade lupa" style="grid-template-columns:%s;margin-top:10px">' % col)
            for l in ls:
                if l in lp["recortes"]:
                    h.append(_t('<figure><div class="recortes-caixa"><div class="recortes">%s</div></div><figcaption>'
                             '<b>%s</b> · recorte alinhado %d×%d da tela comum</figcaption></figure>') % (
                                 _img(lp["recortes"][l], l), _e(l), lp["posicao"][2], lp["posicao"][3]))
            h.append("</div>")
    # detalhe
    g = grafico_detalhe(res)
    if g:
        modo = _t("três cantos (cada fonte confirmada pelas outras)") if len(
            [p for p in parts if p.nat.get("modo_detalhe") == "chapeu"]) else _t("par (só o detalhe em comum)")
        h.append(_t("<h2>Detalhe por faixa</h2><p class=\"sub\">Quanto do detalhe de cada faixa de frequência cada "
                 "cópia guarda, comparado com a melhor naquela faixa (100%%). Método: %s. Detalhe que só uma cópia "
                 "tem não conta (pode ser ruído, blocos ou um logo).</p><div class=\"cartao\">%s</div>")
                 % (_e(modo), g))
    # fichas
    h.append(_t("<h2>Ficha de cada fonte</h2>"))
    for i in res.ordem:
        p = parts[i]
        cor = CORES[(ord(p.letra) - 65) % len(CORES)]
        h.append(_t('<div class="cartao" style="margin-bottom:14px"><div class="titulo"><span class="letra" '
                 'style="background:%s">%s</span><b>%s</b> · nota %s</div>%s</div>') % (
                     cor, _e(p.letra), _e(p.fonte.nome), core.num(res.notas[i]["total"], 1), _ficha(res, i)))
    # metodo
    h.append(_t("""<h2>Como foi medido</h2><div class="metodo">
<p><b>Os mesmos quadros em todas as fontes.</b> O clipe é achado em cada arquivo por uma impressão digital da imagem
(1 quadro a cada 0,5 s, reduzido a 32×24) e ajustado ao quadro; num DVD, os capítulos com a duração certa são
conferidos primeiro. As medidas são feitas em %d momentos do clipe, de preferência em cenas paradas.</p>
<p><b>Tela comum.</b> Cada fonte é alinhada à de mais pixels (escala e posição ao centésimo de pixel). Daí saem
quanto da cena cada cópia mostra e se a proporção marcada no arquivo está errada.</p>
<p><b>Detalhe verdadeiro.</b> Em cada faixa de frequência, o que é igual entre as cópias é a cena; o que só uma
cópia tem é ruído, bloco, chuvisco ou logo. Com 3 ou mais fontes, o "chapéu de três cantos" separa sinal e ruído de
cada uma; com 2, só o detalhe em comum é verificável. A resolução útil é onde o sinal confirmado fica abaixo do
ruído, em linhas de TV por altura da imagem (DVD ≈ 500, VHS ≈ 240).</p>
<p><b>Ampliação.</b> Uma imagem ampliada tem um "penhasco" no espectro: a energia cai de repente e fica num piso.
Blocos de uma compressão anterior que aparecem fora da grade 8×8 também denunciam cópia de cópia.</p>
<p><b>Nada foi recodificado.</b> A análise só lê quadros; a exportação é cópia de setores (DVD), de pacotes (motor do
EternalCut) ou de bytes alinhados ao GOP (VOB/MPG), sempre conferida.</p></div>""") % int(
        res.tela.get("momentos") or 0))
    dados = exp.proveniencia(res, export)
    h.append('<script type="application/json" id="dados-eternalquality">%s</script>'
             % json.dumps(dados, ensure_ascii=False).replace("</", "<\\/"))
    h.append(_t("<footer>EternalQuality %s · família EternalTools · %s</footer>") % (_e(core.VERSAO), _e(res.quando)))
    h.append("<script>%s</script></main></body></html>" % JS)
    return "".join(h)


def gravar(res, caminho, export=None):
    texto = montar(res, export)
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texto)
    os.replace(tmp, caminho)
    return caminho
