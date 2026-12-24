# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_ia_local.py - a IA local, gratis e sem conta (1.2): um modelo aberto rodando no Ollama, no PC.

O Ollama (ollama.com, gratis) roda o modelo no proprio computador e atende em http://localhost:11434. Sem placa de
video, roda no processador: o padrao e o Qwen3-VL 4B (3,3 GB; le texto e imagem). Nada sai do PC - so os LINKS que
a pessoa colar sao baixados (pelo EternalQuality, nao pela IA), para a IA ler o texto deles.

A IA local nao pesquisa sozinha: avalia o material que a pessoa da -
  * links de analises/foruns (a pagina e baixada e so os paragrafos que falam de imagem vao para a IA);
  * texto colado;
  * capturas: medidas pelo EternalQuality_capturas (DNR, cor, enquadramento) - a IA recebe os NUMEROS, que nao
    dependem dela; as imagens tambem podem ir (lento sem placa de video).
A resposta sai no mesmo formato (JSON) da pesquisa com o Claude, e a janela mostra igual.

So biblioteca padrao (urllib, json, html.parser).
"""
from __future__ import annotations

import base64
import html.parser
import io
import json
import os
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

import EternalQuality_core as core
import EternalQuality_pesquisa as pesq
from EternalQuality_idioma import _t

OLLAMA_URL = os.environ.get("ETERNALQUALITY_OLLAMA_URL", "http://localhost:11434")
MODELOS = [("qwen3-vl:4b", _t("Qwen3-VL 4B · 3,3 GB · recomendado sem placa de vídeo")),
           ("qwen3-vl:2b", _t("Qwen3-VL 2B · 1,9 GB · mais rápido, mais simples")),
           ("qwen3-vl:8b", _t("Qwen3-VL 8B · 6,1 GB · melhor, bem lento sem placa de vídeo"))]
MODELO_PADRAO = "qwen3-vl:4b"
CONTEXTO_PADRAO = 12288
LIMITE_PAGINA = 6000          # caracteres de cada pagina que vao para a IA
LIMITE_TEXTO = 18000          # caracteres no total (paginas + texto colado)

PALAVRAS = re.compile(
    r"(?<![a-zà-ÿ])(?:dnr|noise reduc|grain|grainy|waxy|smooth|scrub|filter|transfer|master|remaster|restor|scan|4k|2k|"
    r"colou?r|grading|teal|golden|yellow|tint|dark|bright|contrast|black|crush|crop|framing|aspect|ratio|letterbox|"
    r"pan ?& ?scan|compress|bitrate|artifact|edge enhanc|halo|sharpen|ringing|detail|soft|resolution|upscal|"
    r"interlac|pal|ntsc|speed ?up|runtime|cut|uncut|version|blu-?ray|bd|dvd|uhd|laserdisc|"
    r"grana|riduzione del rumore|riversament|restaur|colori|inquadratura|nitidezza|dettagl|"
    r"grain|réduction de bruit|recadr|couleur|étalonnage|piqué|définition|"
    r"ruido|grano|reducción|encuadre|nitidez|detalle|"
    r"ノイズ|画質|色)", re.I)


class ErroLocal(pesq.ErroPesquisa):
    pass


# ----------------------------------------------------------------- Ollama
def _json(url, corpo=None, timeout=10, metodo=None):
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method=metodo or ("POST" if dados else "GET"))
    if dados is not None:
        req.add_header("content-type", "application/json")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def _erro_ollama(e):
    if isinstance(e, urllib.error.HTTPError):
        try:
            msg = json.loads(e.read().decode("utf-8", "replace")).get("error", "")
        except Exception:
            msg = ""
        if e.code == 404 and "not found" in msg:
            return _t("O modelo não está no Ollama (%s). Use “Preparar a IA local…” para baixar.") % msg
        return _t("O Ollama respondeu %d: %s") % (e.code, msg)
    return (_t("Não achei o Ollama em %s. Ele precisa estar instalado (ollama.com, grátis) e aberto — o ícone fica perto "
            "do relógio do Windows.") % OLLAMA_URL)


def estado(url=None, timeout=4):
    """{"ok", "versao", "modelos": [nomes], "erro"} - nunca levanta."""
    url = (url or OLLAMA_URL).rstrip("/")
    try:
        v = _json(url + "/api/version", timeout=timeout).get("version", "?")
        tags = _json(url + "/api/tags", timeout=timeout)
        nomes = [m.get("name") or m.get("model") for m in tags.get("models", [])]
        return {"ok": True, "versao": v, "modelos": [n for n in nomes if n], "erro": ""}
    except (urllib.error.URLError, socket.timeout, ConnectionError, OSError, ValueError) as e:
        return {"ok": False, "versao": "", "modelos": [], "erro": _erro_ollama(e)}


def tem_modelo(modelos, modelo):
    alvo = modelo if ":" in modelo else modelo + ":latest"
    return any(m == modelo or m == alvo for m in modelos)


def baixar_modelo(modelo, url=None, ao_progresso=None, cancelar=None):
    """Baixa o modelo pelo proprio Ollama (POST /api/pull, com progresso). ao_progresso(fracao 0..1 ou None, texto)."""
    url = (url or OLLAMA_URL).rstrip("/")
    ao = ao_progresso or (lambda *_: None)
    req = urllib.request.Request(url + "/api/pull", data=json.dumps({"model": modelo, "stream": True}).encode(),
                                 method="POST")
    req.add_header("content-type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            for linha in r:
                if cancelar is not None and cancelar.is_set():
                    raise core.Cancelado()
                linha = linha.strip()
                if not linha:
                    continue
                d = json.loads(linha.decode("utf-8"))
                if d.get("error"):
                    raise ErroLocal(_t("O Ollama não conseguiu baixar %s: %s") % (modelo, d["error"]))
                tot, feito = d.get("total"), d.get("completed")
                frac = (feito / tot) if tot and feito is not None else None
                ao(frac, d.get("status", ""))
                if d.get("status") == "success":
                    return True
    except (urllib.error.URLError, socket.timeout, ConnectionError) as e:
        raise ErroLocal(_erro_ollama(e))
    return True


# ----------------------------------------------------------------- paginas (links)
class _Texto(html.parser.HTMLParser):
    PULAR = {"script", "style", "noscript", "nav", "footer", "header", "form", "svg", "aside", "button", "select"}
    BLOCO = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "blockquote", "td", "section", "article"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes, self.pular, self.titulo, self._no_titulo = [], 0, "", False

    def handle_starttag(self, tag, attrs):
        if tag in self.PULAR:
            self.pular += 1
        elif tag in self.BLOCO:
            self.partes.append("\n")
        if tag == "title":
            self._no_titulo = True

    def handle_endtag(self, tag):
        if tag in self.PULAR and self.pular:
            self.pular -= 1
        elif tag in self.BLOCO:
            self.partes.append("\n")
        if tag == "title":
            self._no_titulo = False

    def handle_data(self, data):
        if self._no_titulo:
            self.titulo += data
        elif not self.pular:
            self.partes.append(data)


def texto_de_html(conteudo):
    p = _Texto()
    try:
        p.feed(conteudo)
    except Exception:
        pass
    txt = "".join(p.partes)
    pars = [re.sub(r"[ \t\r\f\v ]+", " ", x).strip() for x in re.split(r"\n\s*\n|\n", txt)]
    return p.titulo.strip(), [x for x in pars if len(x) > 1]


def relevante(paragrafos, limite=LIMITE_PAGINA):
    """So os paragrafos que falam de imagem/edicao (com o vizinho seguinte), na ordem, ate o limite."""
    if sum(len(x) for x in paragrafos) <= limite:
        return "\n".join(paragrafos)
    marcados = set()
    for i, p in enumerate(paragrafos):
        if len(p) >= 40 and PALAVRAS.search(p):
            marcados.update((i, i + 1))
    out, total = [], 0
    for i in sorted(marcados):
        if i >= len(paragrafos):
            continue
        p = paragrafos[i]
        if total + len(p) > limite:
            break
        out.append(p)
        total += len(p) + 1
    return "\n".join(out) if out else "\n".join(paragrafos)[:limite]


def baixar_pagina(url, timeout=25):
    """(titulo, texto relevante). Levanta ErroLocal com uma explicacao se o site recusar."""
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/131.0 Safari/537.36 EternalQuality/%s" % core.VERSAO,
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9,*/*;q=0.5",
        "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8,it;q=0.7,fr;q=0.6"})
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=pesq._contexto_ssl()
                                    if url.startswith("https") else None) as r:
            bruto = r.read(6 * 1024 * 1024)
            tipo = r.headers.get("content-type", "")
            cs = r.headers.get_content_charset() or ""
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 429, 503):
            raise ErroLocal(_t("%s recusou o download (%d — proteção contra robôs). Abra no navegador, copie o texto e "
                            "cole em “Texto colado”.") % (urllib.parse.urlsplit(url).netloc, e.code))
        raise ErroLocal(_t("%s respondeu %d.") % (url, e.code))
    except (urllib.error.URLError, socket.timeout, ConnectionError, OSError) as e:
        raise ErroLocal(_t("Não consegui abrir %s: %s") % (url, getattr(e, "reason", e)))
    if not cs:
        m = re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', bruto[:4000], re.I)
        cs = m.group(1).decode("ascii", "ignore") if m else "utf-8"
    try:
        conteudo = bruto.decode(cs, "replace")
    except LookupError:
        conteudo = bruto.decode("utf-8", "replace")
    if "html" in tipo or "<html" in conteudo[:2000].lower():
        titulo, pars = texto_de_html(conteudo)
    else:
        titulo, pars = "", [x.strip() for x in conteudo.splitlines() if x.strip()]
    texto = relevante(pars)
    if len(texto) < 200:
        raise ErroLocal(_t("%s veio quase sem texto (página montada por JavaScript ou bloqueada). Copie o texto no "
                        "navegador e cole em “Texto colado”.") % urllib.parse.urlsplit(url).netloc)
    return (titulo or url), texto


# ----------------------------------------------------------------- o pedido e a resposta
ESQUEMA_JSON = {
    "type": "object",
    "properties": {
        "titulo": {"type": "string"},
        "ano": {"type": "string"},
        "resumo": {"type": "string"},
        "recomendacao": {"type": "object", "properties": {
            "release": {"type": "string"}, "por_que": {"type": "string"}, "alternativa": {"type": "string"},
            "confianca": {"type": "string", "enum": ["alta", "média", "baixa"]}, "observacao": {"type": "string"}},
            "required": ["release", "por_que", "confianca"]},
        "releases": {"type": "array", "items": {"type": "object", "properties": {
            "id": {"type": "string"}, "formato": {"type": "string"}, "pais": {"type": "string"},
            "selo": {"type": "string"}, "ano_lancamento": {"type": "string"}, "master": {"type": "string"},
            "dnr": {"type": "string", "enum": ["nenhum", "leve", "moderado", "forte", "desconhecido"]},
            "realce_bordas": {"type": "string", "enum": ["nenhum", "leve", "moderado", "forte", "desconhecido"]},
            "cor": {"type": "string"}, "enquadramento": {"type": "string"}, "compressao": {"type": "string"},
            "nota_imagem": {"type": "number"},
            "pontos_fortes": {"type": "array", "items": {"type": "string"}},
            "pontos_fracos": {"type": "array", "items": {"type": "string"}},
            "veredito": {"type": "string"},
            "fontes": {"type": "array", "items": {"type": "integer"}}},
            "required": ["id", "formato", "dnr", "veredito"]}},
        "sobre_minhas_copias": {"type": "string"},
        "lacunas": {"type": "string"}},
    "required": ["titulo", "resumo", "recomendacao", "releases", "lacunas"]}

SISTEMA = """Você é o avaliador de edições do EternalQuality, um programa de um arquivista brasileiro. A pessoa quer \
saber qual edição em mídia física (DVD, Blu-ray...) de uma obra tem a melhor IMAGEM. Você recebe SÓ este material: \
trechos de análises e fóruns que a pessoa escolheu (numerados [1], [2]...), texto colado por ela e, às vezes, \
MEDIDAS feitas pelo programa em capturas das edições.

Regras:
- Use apenas o material recebido. Não invente edições, selos, códigos nem opiniões que não estão nele. Se faltar \
informação, diga em "lacunas".
- As MEDIDAS são fatos sobre aqueles quadros (DNR = grão e textura fina muito abaixo das outras na mesma escala; \
cor; enquadramento). Use-as e diga quando concordam ou discordam dos relatos.
- Um DVD pode ter imagem melhor que um Blu-ray quando o Blu-ray tem DNR forte, cor estragada ou corte.
- Em "fontes" de cada edição, ponha os números [n] dos trechos que falam dela.
- Escreva em português do Brasil, curto e direto. "nota_imagem" de 0 a 10. Os ids das edições: r1, r2, r3..."""


class PedidoLocal:
    def __init__(self, pedido, links=None, texto_colado="", capturas=None, imagens=False):
        self.pedido = pedido                 # pesq.Pedido (titulo, ano, tipo, observacoes, minhas_copias)
        self.links = [x.strip() for x in (links or []) if x.strip()]
        self.texto_colado = texto_colado or ""
        self.capturas = capturas             # EternalQuality_capturas.ResultadoCapturas ou None
        self.imagens = imagens               # mandar tambem os recortes para a IA ver


def montar_mensagem(pl, trechos):
    """trechos: [(n, titulo, url, texto)]."""
    p = pl.pedido
    linhas = ["Obra: %s" % p.titulo.strip()]
    if p.ano:
        linhas.append("Ano: %s" % p.ano)
    linhas.append("Tipo: %s" % pesq.TIPOS.get(p.tipo, p.tipo))
    if p.observacoes.strip():
        linhas.append("O que a pessoa já ouviu falar: %s" % p.observacoes.strip())
    if p.minhas_copias.strip():
        linhas.append("\nCópias que a pessoa já tem (lidas dos arquivos):\n%s" % p.minhas_copias.strip())
    if pl.capturas is not None:
        import EternalQuality_capturas as cap
        linhas.append("\nMEDIDAS DO PROGRAMA NAS CAPTURAS:\n%s" % cap.resumo_texto(pl.capturas))
    for n, titulo, url, texto in trechos:
        linhas.append("\n[%d] %s%s\n%s" % (n, titulo, (" (%s)" % url) if url else "", texto))
    if not trechos and pl.capturas is None:
        linhas.append("\n(Nenhum material além do título: diga isso nas lacunas e não invente.)")
    linhas.append("\nAvalie as edições citadas e diga qual tem a melhor imagem, com o porquê. Responda só com o JSON.")
    return "\n".join(linhas)


def avaliar(pl, modelo=MODELO_PADRAO, url=None, cancelar=None, ao_evento=None, contexto=CONTEXTO_PADRAO,
            timeout=1800):
    """Baixa os links, manda tudo para o modelo local e devolve um pesq.Resultado (dados = o JSON da IA)."""
    url = (url or OLLAMA_URL).rstrip("/")
    ev = ao_evento or (lambda *_: None)
    inicio = time.monotonic()
    p = pl.pedido
    res = pesq.Resultado(pedido={"titulo": p.titulo, "tipo": p.tipo, "ano": p.ano, "minhas_copias": p.minhas_copias,
                                 "observacoes": p.observacoes, "links": pl.links,
                                 "texto_colado": pl.texto_colado[:2000]},
                         modelo="ollama:" + modelo, quando=time.strftime("%Y-%m-%d %H:%M:%S"))
    res.ferramentas = _t("IA local (Ollama)")
    # 1. links -> trechos
    trechos, fontes, total = [], [], 0
    for link in pl.links:
        if cancelar is not None and cancelar.is_set():
            raise core.Cancelado()
        ev("abrindo", link)
        res.leituras += 1
        try:
            titulo, texto = baixar_pagina(link)
        except ErroLocal as e:
            res.rastro.append(("aviso", str(e), link))
            ev("aviso", str(e))
            continue
        texto = texto[:max(0, LIMITE_TEXTO - total)]
        if not texto:
            res.rastro.append(("aviso", _t("limite de texto atingido; %s ficou de fora") % link, link))
            continue
        total += len(texto)
        n = len(trechos) + 1
        trechos.append((n, titulo, link, texto))
        fontes.append({"n": n, "titulo": titulo, "url": link, "tipo": _t("link informado"),
                       "o_que_diz": _t("%d caracteres lidos") % len(texto)})
        res.rastro.append(("lido", titulo, link))
        ev("lido", (titulo, link))
    if pl.texto_colado.strip():
        n = len(trechos) + 1
        txt = pl.texto_colado.strip()[:max(2000, LIMITE_TEXTO - total)]
        trechos.append((n, _t("Texto colado pela pessoa"), "", txt))
        fontes.append({"n": n, "titulo": _t("Texto colado"), "url": "", "tipo": _t("texto colado"),
                       "o_que_diz": _t("%d caracteres") % len(txt)})
    # 2. a IA
    mensagem = {"role": "user", "content": montar_mensagem(pl, trechos)}
    if pl.imagens and pl.capturas is not None and pl.capturas.recortes:
        mensagem["images"] = [_png_reduzido(png) for png in pl.capturas.recortes[:3]]
        ev("aviso", _t("mandando %d imagem(ns) para a IA (sem placa de vídeo, cada uma leva um tempo)") %
           len(mensagem["images"]))
    corpo = {"model": modelo, "stream": True, "think": False, "keep_alive": "10m",
             "format": ESQUEMA_JSON, "options": {"temperature": 0.2, "num_ctx": int(contexto)},
             "messages": [{"role": "system", "content": pesq.no_idioma(SISTEMA)}, mensagem]}
    ev("rodada", 1)
    ev("aviso", _t("a IA local está lendo (%d caracteres)…") % len(mensagem["content"]))
    req = urllib.request.Request(url + "/api/chat", data=json.dumps(corpo).encode("utf-8"), method="POST")
    req.add_header("content-type", "application/json")
    texto, final = [], {}
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            for linha in r:
                if cancelar is not None and cancelar.is_set():
                    r.close()
                    raise core.Cancelado()
                linha = linha.strip()
                if not linha:
                    continue
                d = json.loads(linha.decode("utf-8"))
                if d.get("error"):
                    raise ErroLocal(_t("A IA local deu erro: %s") % d["error"])
                pedaco = (d.get("message") or {}).get("content", "")
                if pedaco:
                    texto.append(pedaco)
                    ev("tokens", len(texto))
                if d.get("done"):
                    final = d
                    break
    except urllib.error.HTTPError as e:
        raise ErroLocal(_erro_ollama(e))
    except (urllib.error.URLError, socket.timeout, ConnectionError) as e:
        raise ErroLocal(_erro_ollama(e))
    res.texto = "".join(texto).strip()
    res.dados = pesq.extrair_json(res.texto) or _tentar_json(res.texto)
    res.uso = {"input_tokens": final.get("prompt_eval_count", 0), "output_tokens": final.get("eval_count", 0)}
    res.segundos = time.monotonic() - inicio
    if res.dados is not None:
        # as fontes sao as que NOS demos (a IA pequena pode inventar links); numeros invalidos saem
        validos = {f["n"] for f in fontes}
        res.dados["fontes"] = fontes
        for r in res.dados.get("releases") or []:
            r["fontes"] = [n for n in (r.get("fontes") or []) if isinstance(n, int) and n in validos]
    else:
        res.rastro.append(("aviso", _t("a IA local não devolveu um JSON válido; o texto dela está abaixo"), ""))
    return res


def _tentar_json(texto):
    try:
        d = json.loads(texto)
        return d if isinstance(d, dict) else None
    except ValueError:
        return None


def _png_reduzido(png, lado=1024):
    from PIL import Image
    im = Image.open(io.BytesIO(png))
    if im.width > lado:
        im = im.resize((lado, int(round(im.height * lado / im.width))), Image.Resampling.LANCZOS)
    b = io.BytesIO()
    im.save(b, "PNG")
    return base64.b64encode(b.getvalue()).decode("ascii")
