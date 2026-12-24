# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_pesquisa.py - pesquisa de RELEASES com IA (EternalQuality 1.1).

Sem precisar de arquivo nenhum: a pessoa escreve o titulo (ou cola o link do TMDB) e a IA pesquisa na internet -
analises (DVDBeaver, Blu-ray.com, caps-a-holic, DVD Savant...), foruns (Blu-ray.com, AVSForum, Home Theater Forum,
Classic Horror Film Board, Reddit, foruns italianos/franceses/japoneses...) e bases (dvdcompare.net) - quais edicoes
em midia fisica existem (DVD, Blu-ray, UHD, LaserDisc...) e qual tem a melhor IMAGEM: master/scan, DNR (reducao de
ruido exagerada, "cera"), realce de bordas, cor alterada, corte de enquadramento, compressao, versao/cortes. No fim,
recomenda uma edicao e diz o porque, com as fontes.

A IA e o Claude pela API da Anthropic (https://api.anthropic.com/v1/messages), com as ferramentas de servidor
`web_search` e `web_fetch` (a busca e a leitura das paginas acontecem no servidor da Anthropic; aqui so chega o
resultado). Precisa de uma chave de API (console.anthropic.com) - guardada criptografada pelo Windows (DPAPI).

So biblioteca padrao (urllib, json): nada novo para instalar.

Fluxo da conversa (streaming SSE):
  * cada bloco chega aos pedacos (content_block_start / delta / stop) e e remontado igual ao que veio, para poder
    ser devolvido sem mudanca quando a API para no meio (stop_reason "pause_turn": buscas longas) - a conversa
    continua com a mensagem do assistente como veio;
  * os pedidos de busca/leitura (server_tool_use) e os resultados viram o "rastro" mostrado na tela;
  * o texto final traz um bloco ```json com o veredito estruturado (ESQUEMA abaixo), que a janela mostra.
"""
from __future__ import annotations

import base64
import datetime as _dt
import json
import os
import re
import socket
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import EternalQuality_core as core
from EternalQuality_idioma import _t, atual

API_URL = os.environ.get("ETERNALQUALITY_API_URL", "https://api.anthropic.com/v1/messages")
API_VERSAO = "2023-06-01"
TMDB_URL = os.environ.get("ETERNALQUALITY_TMDB_URL", "https://api.themoviedb.org/3")
PASTA_PESQUISAS = core.PASTA_DADOS / "pesquisas"
ESPERA_BASE = 5          # segundos antes de tentar de novo (429/529), dobrando a cada vez

MODELOS = [("claude-sonnet-5-5", _t("Claude Sonnet 5.5 (recomendado: bom e mais barato)")),
           ("claude-opus-5-5", _t("Claude Opus 5.5 (mais caprichado, mais caro)")),
           ("claude-haiku-5-5", _t("Claude Haiku 5.5 (rápido e barato, menos minucioso)"))]
MODELO_PADRAO = "claude-sonnet-5-5"

# versoes das ferramentas: a mais nova primeiro; se a API recusar (modelo/conta sem suporte), usa a basica
FERRAMENTAS = [
    ("web_search_20260318", "web_fetch_20260318"),
    ("web_search_20250305", "web_fetch_20250910"),
]

TIPOS = {"filme": _t("filme"), "clipes": _t("coletânea de videoclipes"), "show": _t("show / concerto filmado"),
         "serie": _t("série / desenho"), "outro": "outro"}

ESQUEMA = """{
  "titulo": "título como a pesquisa identificou",
  "titulo_original": "...",
  "ano": 1958,
  "tipo": "filme | coletânea de videoclipes | show | série",
  "identificacao": "como você teve certeza de que é esta obra (diretor, elenco, TMDB/IMDb)",
  "resumo": "3 a 6 frases: o panorama das edições e a conclusão",
  "recomendacao": {
    "release": "id da edição recomendada (ex.: r3)",
    "por_que": "o porquê, concreto (DNR, master, enquadramento, compressão...)",
    "alternativa": "id de uma 2ª opção ou vazio",
    "confianca": "alta | média | baixa",
    "observacao": "ressalvas (ex.: só há relatos de uma fonte)"
  },
  "releases": [
    {
      "id": "r1",
      "formato": "Blu-ray | UHD Blu-ray | DVD | LaserDisc | VHS | digital",
      "pais": "Japão",
      "selo": "distribuidora / selo",
      "ano_lancamento": 2019,
      "codigos": "EAN, nº de catálogo, região, se achou",
      "sistema": "PAL | NTSC | 1080p24 | 2160p...",
      "proporcao": "2.35:1 (anamórfico) ...",
      "duracao": "1h43min (e se é versão integral/cortada/americana)",
      "master": "de onde vem a imagem: scan novo 4K/2K do negativo, master HD antigo, cópia de cinema, upscale...",
      "dnr": "nenhum | leve | moderado | forte | desconhecido",
      "realce_bordas": "nenhum | leve | moderado | forte | desconhecido",
      "cor": "fiel | alterada (explique) | desconhecido",
      "enquadramento": "completo | cortado (explique) | errado | desconhecido",
      "compressao": "boa | regular | ruim | desconhecido",
      "nota_imagem": 7.5,
      "pontos_fortes": ["..."],
      "pontos_fracos": ["..."],
      "veredito": "1 a 2 frases",
      "fontes": [1, 4]
    }
  ],
  "sobre_minhas_copias": "se a pessoa listou cópias que tem: a qual edição cada uma provavelmente corresponde e se vale procurar outra",
  "fontes": [
    {"n": 1, "titulo": "...", "url": "https://...", "tipo": "análise | fórum | comparação de capturas | base de dados | loja", "data": "2025-03", "o_que_diz": "1 frase"}
  ],
  "lacunas": "o que não deu para confirmar ou onde as fontes discordam"
}"""

SISTEMA = """Você é o pesquisador de mídia física do EternalQuality, um programa de um arquivista brasileiro que \
preserva filmes, shows e videoclipes sem perda de qualidade. A pessoa quer saber QUAL EDIÇÃO EM MÍDIA FÍSICA \
(DVD, Blu-ray, UHD, LaserDisc, VHS...) tem a melhor IMAGEM de uma obra, para focar nela.

Como pesquisar:
- Use a busca na web várias vezes e leia (web_fetch) as páginas que importam. Não responda de memória: todo fato \
sobre uma edição precisa vir de uma página que você achou agora.
- Primeiro identifique a obra com certeza (título original, ano, diretor; o link do TMDB/IMDb ajuda) e liste as \
edições que existem (dvdcompare.net é ótimo para a lista, as especificações, a duração e os cortes; Blu-ray.com e \
lojas para EAN/selo).
- Depois procure como cada edição É DE VERDADE: análises técnicas (DVDBeaver, caps-a-holic, Blu-ray.com, DVD \
Savant / Trailers From Hell, The Digital Bits, Rewind, DVDTalk, Home Theater Forum) e principalmente RELATOS DE \
USUÁRIOS em fóruns (fóruns do Blu-ray.com e AVSForum, Home Theater Forum, Criterion Forum, Classic Horror Film \
Board, Reddit r/boutiquebluray, r/dvdcollection, r/criterion, blogs de colecionadores, e fóruns e sites do país de \
origem da obra NA LÍNGUA DE LÁ: italiano para filmes italianos, francês, alemão, espanhol, japonês...). Faça \
buscas nessas línguas também.
- O que importa (só a imagem; o áudio é tratado depois): de onde vem o master (scan novo do negativo, master HD \
antigo, upscale de vídeo), DNR/redução de ruído exagerada (pele de cera, grão sumido, detalhe apagado, rastros), \
realce de bordas (halos), cor e brilho alterados (filtro dourado/teal-laranja, imagem escura demais), \
enquadramento (proporção errada, corte das laterais/em cima/embaixo, pan & scan), compressão (blocos, bitrate \
baixo), entrelaçamento/conversão de padrão (NTSC feito de PAL), velocidade PAL (4% mais rápido), versões e cortes.
- Separe com cuidado o que vale para cada edição: muitos discos de países diferentes usam o MESMO master (diga \
isso quando as fontes indicarem). Não junte relatos de edições diferentes.
- Um DVD pode ser melhor que um Blu-ray (quando o Blu-ray tem DNR forte ou cor estragada): avalie sem preconceito \
de formato, pelo que as pessoas viram.
- Seja honesto sobre a incerteza: diga quando há só um relato, quando as fontes discordam, ou quando não achou \
nada sobre uma edição. Não invente EAN, selo, nota nem link.

Responda em português do Brasil. Escreva primeiro um texto curto com a conclusão. No FIM, um único bloco ```json \
(JSON válido, sem comentários) seguindo este esquema:
""" + ESQUEMA



class ErroPesquisa(core.ErroQualidade):
    pass


# ----------------------------------------------------------------- chave da API (guardada com o DPAPI do Windows)
def _dpapi(dados, proteger):
    import ctypes
    from ctypes import wintypes

    class BLOB(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(dados, len(dados))
    entrada = BLOB(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    saida = BLOB()
    crypt32 = ctypes.windll.crypt32
    f = crypt32.CryptProtectData if proteger else crypt32.CryptUnprotectData
    ok = f(ctypes.byref(entrada), None, None, None, None, 0, ctypes.byref(saida))
    if not ok:
        raise OSError(_t("DPAPI falhou"))
    try:
        return ctypes.string_at(saida.pbData, saida.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(saida.pbData)


def _arq_segredo(nome):
    return core.PASTA_DADOS / ("segredo_%s.bin" % nome)


def gravar_segredo(nome, valor):
    """Guarda uma chave (no Windows, criptografada para o usuario do Windows pelo DPAPI; nunca no config.json)."""
    arq = _arq_segredo(nome)
    valor = (valor or "").strip()
    if not valor:
        try:
            arq.unlink()
        except OSError:
            pass
        return
    arq.parent.mkdir(parents=True, exist_ok=True)
    dados = valor.encode("utf-8")
    dados = (b"DPAPI1" + _dpapi(dados, True)) if core.WINDOWS else (b"TEXTO1" + dados)
    tmp = arq.with_suffix(".tmp")
    with open(tmp, "wb") as f:
        f.write(dados)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, arq)


def ler_segredo(nome):
    try:
        dados = _arq_segredo(nome).read_bytes()
    except OSError:
        return ""
    try:
        if dados.startswith(b"DPAPI1") and core.WINDOWS:
            return _dpapi(dados[6:], False).decode("utf-8")
        if dados.startswith(b"TEXTO1"):
            return dados[6:].decode("utf-8")
    except (OSError, UnicodeDecodeError):
        pass
    return ""


def gravar_chave(chave):
    gravar_segredo("anthropic", chave)


def ler_chave():
    """Chave da API: a variavel ANTHROPIC_API_KEY (se existir) ou a guardada pelo programa."""
    return os.environ.get("ANTHROPIC_API_KEY", "").strip() or ler_segredo("anthropic")


def chave_mascarada(chave):
    return (chave[:10] + "…" + chave[-4:]) if len(chave) > 18 else ("•" * len(chave))


# ----------------------------------------------------------------- HTTP
def _contexto_ssl():
    try:
        return ssl.create_default_context()
    except Exception:
        return None


def _requisicao(url, corpo=None, cabecalhos=None, metodo=None, timeout=60):
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method=metodo or ("POST" if dados else "GET"))
    for k, v in (cabecalhos or {}).items():
        req.add_header(k, v)
    if dados is not None:
        req.add_header("content-type", "application/json")
    return urllib.request.urlopen(req, timeout=timeout, context=_contexto_ssl() if url.startswith("https") else None)


def _cab_api(chave):
    return {"x-api-key": chave, "anthropic-version": API_VERSAO, "user-agent": "EternalQuality/%s" % core.VERSAO}


def _erro_http(e):
    """HTTPError da API -> texto claro em portugues."""
    try:
        corpo = json.loads(e.read().decode("utf-8", "replace") or "{}")
    except Exception:
        corpo = {}
    msg = ((corpo.get("error") or {}).get("message") or "").strip()
    tipo = (corpo.get("error") or {}).get("type") or ""
    if e.code == 401:
        return _t("A chave da API foi recusada (401). Confira a chave em Opções ▸ Pesquisa com IA."), tipo, msg
    if e.code == 403:
        return _t("A chave não tem permissão para isso (403): %s") % msg, tipo, msg
    if e.code == 404:
        return _t("Modelo ou endereço não encontrado (404): %s") % msg, tipo, msg
    if e.code == 429:
        return _t("Limite de uso da API atingido (429). Espere um pouco ou confira o saldo/limites no console."), tipo, msg
    if e.code in (500, 502, 503, 529):
        return _t("A API da Anthropic está sobrecarregada ou fora do ar (%d). Tente de novo em alguns minutos.") % e.code, \
            tipo, msg
    return _t("A API respondeu %d: %s") % (e.code, msg or tipo), tipo, msg


def testar_chave(chave, timeout=20):
    """Confere a chave sem gastar tokens (lista os modelos). Devolve (ok, texto)."""
    url = API_URL.rsplit("/messages", 1)[0] + "/models?limit=20"
    try:
        with _requisicao(url, cabecalhos=_cab_api(chave), timeout=timeout) as r:
            dados = json.loads(r.read().decode("utf-8"))
        ids = [m.get("id") for m in dados.get("data", [])]
        return True, _t("Chave OK. Modelos disponíveis: %s") % (", ".join(i for i in ids if i) or "?")
    except urllib.error.HTTPError as e:
        return False, _erro_http(e)[0]
    except (urllib.error.URLError, socket.timeout, OSError) as e:
        return False, _t("Sem conexão com a API: %s") % e


# ----------------------------------------------------------------- TMDB (opcional)
RE_TMDB = re.compile(r"themoviedb\.org/(movie|tv)/(\d+)|^\s*tmdb[:\s#]*(\d+)\s*$|^\s*(movie|tv)/(\d+)\s*$", re.I)


def id_tmdb(texto):
    """'https://www.themoviedb.org/movie/23439-le-fatiche-di-ercole' -> ('movie', 23439); 'tmdb:23439' -> ('movie', ...)."""
    m = RE_TMDB.search(texto or "")
    if not m:
        return None
    if m.group(2):
        return (m.group(1).lower(), int(m.group(2)))
    if m.group(3):
        return ("movie", int(m.group(3)))
    return (m.group(4).lower(), int(m.group(5)))


def dados_tmdb(tipo, num, chave, timeout=20):
    """Ficha do TMDB (titulo original, ano, duracao, diretor, IMDb). chave = API key v3 ou token de leitura v4."""
    url = "%s/%s/%d?language=pt-BR&append_to_response=external_ids,credits" % (TMDB_URL, tipo, num)
    cab = {"accept": "application/json"}
    if chave.startswith("eyJ"):
        cab["Authorization"] = "Bearer " + chave
    else:
        url += "&api_key=" + urllib.parse.quote(chave)
    with _requisicao(url, cabecalhos=cab, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8"))
    data = d.get("release_date") or d.get("first_air_date") or ""
    diretores = [c.get("name") for c in (d.get("credits") or {}).get("crew", []) if c.get("job") == "Director"]
    elenco = [c.get("name") for c in (d.get("credits") or {}).get("cast", [])[:5]]
    return {"tmdb": "%s/%d" % (tipo, num), "titulo": d.get("title") or d.get("name") or "",
            "titulo_original": d.get("original_title") or d.get("original_name") or "",
            "ano": data[:4], "duracao_min": d.get("runtime"), "idioma_original": d.get("original_language"),
            "paises": [p.get("iso_3166_1") for p in d.get("production_countries", [])],
            "diretor": ", ".join(x for x in diretores if x), "elenco": ", ".join(x for x in elenco if x),
            "imdb": (d.get("external_ids") or {}).get("imdb_id") or d.get("imdb_id") or ""}


# ----------------------------------------------------------------- o pedido
@dataclass
class Pedido:
    titulo: str
    tipo: str = "filme"
    ano: str = ""
    minhas_copias: str = ""          # descricao das copias que a pessoa tem (ou vazio)
    observacoes: str = ""            # o que a pessoa ja ouviu falar / quer saber
    tmdb: dict = None                # ficha do TMDB, se houver
    links: list = None               # links que a pessoa quer que sejam lidos (1.2)
    medidas: str = ""                # o que o EternalQuality mediu nas capturas (1.2)


def mensagem_do_pedido(p):
    linhas = ["Obra: %s" % p.titulo.strip()]
    if p.ano:
        linhas.append("Ano: %s" % p.ano)
    linhas.append("Tipo: %s" % TIPOS.get(p.tipo, p.tipo))
    t = id_tmdb(p.titulo)
    if t:
        linhas.append("Link do TMDB: https://www.themoviedb.org/%s/%d (pode abrir)" % t)
    if p.tmdb:
        ficha = ", ".join("%s: %s" % (k, v) for k, v in p.tmdb.items() if v)
        linhas.append("Ficha do TMDB: %s" % ficha)
        if p.tmdb.get("imdb"):
            linhas.append("IMDb: https://www.imdb.com/title/%s/" % p.tmdb["imdb"])
    if p.observacoes.strip():
        linhas.append("\nO que a pessoa já ouviu falar / quer saber:\n%s" % p.observacoes.strip())
    if p.minhas_copias.strip():
        linhas.append("\nCópias que a pessoa JÁ TEM (dados lidos dos arquivos pelo EternalQuality):\n%s"
                      % p.minhas_copias.strip())
    if p.links:
        linhas.append("\nLeia também estas páginas que a pessoa escolheu (pode abrir com web_fetch):\n%s"
                      % "\n".join(p.links))
    if p.medidas:
        linhas.append("\nMEDIDAS que o EternalQuality fez em capturas das edições (fatos sobre aqueles quadros):\n%s"
                      % p.medidas)
    linhas.append("\nPesquise as edições em mídia física desta obra e diga qual tem a melhor imagem, com o porquê. "
                  "Hoje é %s." % _dt.date.today().isoformat())
    return "\n".join(linhas)


# ----------------------------------------------------------------- streaming (SSE)
class Montador:
    """Remonta a mensagem do assistente a partir dos eventos do streaming, bloco por bloco, igual a resposta normal."""

    def __init__(self, ao_evento=None):
        self.blocos = {}
        self.json_parcial = {}
        self.parada = None
        self.uso = {}
        self.id = None
        self.ao_evento = ao_evento or (lambda *_: None)

    def evento(self, tipo, d):
        if tipo == "message_start":
            m = d.get("message") or {}
            self.id = m.get("id")
            self.uso = dict(m.get("usage") or {})
        elif tipo == "content_block_start":
            i = d["index"]
            b = dict(d.get("content_block") or {})
            self.blocos[i] = b
            t = b.get("type")
            if t in ("server_tool_use", "tool_use"):
                self.json_parcial[i] = ""
            elif t == "web_search_tool_result":
                cont = b.get("content")
                if isinstance(cont, list):
                    self.ao_evento("resultados", [(r.get("title", ""), r.get("url", "")) for r in cont
                                                  if isinstance(r, dict) and r.get("url")])
                elif isinstance(cont, dict) and cont.get("error_code"):
                    self.ao_evento("aviso", _t("busca falhou: %s") % cont.get("error_code"))
            elif t == "web_fetch_tool_result":
                cont = b.get("content") or {}
                if cont.get("type") == "web_fetch_tool_result_error":
                    self.ao_evento("aviso", _t("não abriu a página: %s") % cont.get("error_code"))
                else:
                    self.ao_evento("lido", (((cont.get("content") or {}).get("title")) or "", cont.get("url", "")))
        elif tipo == "content_block_delta":
            i = d["index"]
            delta = d.get("delta") or {}
            b = self.blocos.setdefault(i, {"type": "text", "text": ""})
            dt = delta.get("type")
            if dt == "text_delta":
                b["text"] = b.get("text", "") + delta.get("text", "")
                self.ao_evento("texto", delta.get("text", ""))
            elif dt == "input_json_delta":
                self.json_parcial[i] = self.json_parcial.get(i, "") + delta.get("partial_json", "")
            elif dt == "citations_delta":
                b.setdefault("citations", []).append(delta.get("citation"))
            elif dt == "thinking_delta":
                b["thinking"] = b.get("thinking", "") + delta.get("thinking", "")
            elif dt == "signature_delta":
                b["signature"] = delta.get("signature", "")
        elif tipo == "content_block_stop":
            i = d["index"]
            b = self.blocos.get(i) or {}
            if i in self.json_parcial:
                txt = self.json_parcial.pop(i)
                try:
                    b["input"] = json.loads(txt) if txt.strip() else (b.get("input") or {})
                except ValueError:
                    b["input"] = b.get("input") or {}
                if b.get("type") == "server_tool_use":
                    entrada = b.get("input") or {}
                    if b.get("name") == "web_search":
                        self.ao_evento("busca", entrada.get("query", ""))
                    elif b.get("name") == "web_fetch":
                        self.ao_evento("abrindo", entrada.get("url", ""))
                    else:
                        self.ao_evento("ferramenta", b.get("name", ""))
        elif tipo == "message_delta":
            self.parada = (d.get("delta") or {}).get("stop_reason") or self.parada
            for k, v in (d.get("usage") or {}).items():
                self.uso[k] = v
        elif tipo == "error":
            err = d.get("error") or {}
            raise ErroPesquisa(_t("A API interrompeu a resposta: %s") % (err.get("message") or err.get("type") or d))

    def conteudo(self):
        return [self.blocos[i] for i in sorted(self.blocos)]


def _ler_sse(resp, montador, cancelar=None):
    """Le o fluxo SSE linha a linha (event:/data:) e entrega ao montador."""
    evento, dados = None, []
    while True:
        if cancelar is not None and cancelar.is_set():
            resp.close()
            raise core.Cancelado()
        linha = resp.readline()
        if not linha:
            break
        linha = linha.decode("utf-8", "replace").rstrip("\r\n")
        if not linha:
            if dados:
                try:
                    d = json.loads("\n".join(dados))
                except ValueError:
                    d = {}
                montador.evento(evento or d.get("type", ""), d)
            evento, dados = None, []
            continue
        if linha.startswith(":"):
            continue
        if linha.startswith("event:"):
            evento = linha[6:].strip()
        elif linha.startswith("data:"):
            dados.append(linha[5:].lstrip())
    if dados:
        try:
            montador.evento(evento or "", json.loads("\n".join(dados)))
        except ValueError:
            pass


# ----------------------------------------------------------------- a pesquisa
@dataclass
class Resultado:
    pedido: dict
    modelo: str
    texto: str = ""
    dados: dict = None                      # o JSON do fim (veredito estruturado)
    rastro: list = field(default_factory=list)   # [(tipo, texto, url)]
    citacoes: list = field(default_factory=list)  # [(titulo, url, trecho)]
    uso: dict = field(default_factory=dict)
    buscas: int = 0
    leituras: int = 0
    quando: str = ""
    segundos: float = 0.0
    ferramentas: str = ""
    arquivo: str = ""
    capturas: dict = None                     # ResultadoCapturas.para_dict() (1.2)
    recortes: list = field(default_factory=list)  # PNG (bytes) lado a lado; gravados ao lado do JSON

    def para_dict(self):
        return {"programa": "EternalQuality %s" % core.VERSAO, "quando": self.quando, "modelo": self.modelo,
                "ferramentas": self.ferramentas, "pedido": self.pedido, "texto": self.texto, "dados": self.dados,
                "rastro": self.rastro, "citacoes": self.citacoes, "uso": self.uso, "buscas": self.buscas,
                "leituras": self.leituras, "segundos": round(self.segundos, 1), "capturas": self.capturas,
                "recortes": [os.path.basename(x) for x in getattr(self, "_recortes_gravados", [])]}

    @classmethod
    def de_dict(cls, d):
        r = cls(pedido=d.get("pedido") or {}, modelo=d.get("modelo", ""))
        for k in ("texto", "dados", "uso", "buscas", "leituras", "quando", "segundos", "ferramentas", "capturas"):
            setattr(r, k, d.get(k) if d.get(k) is not None else getattr(r, k))
        r.rastro = [tuple(x) for x in d.get("rastro") or []]
        r.citacoes = [tuple(x) for x in d.get("citacoes") or []]
        return r


def extrair_json(texto):
    """O ultimo bloco ```json ... ``` do texto (ou o ultimo objeto {...} grande). None se nao houver."""
    blocos = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", texto or "", re.S)
    candidatos = list(reversed(blocos))
    if not candidatos:
        i = (texto or "").find("{")
        j = (texto or "").rfind("}")
        if 0 <= i < j:
            candidatos = [texto[i:j + 1]]
    for c in candidatos:
        for tentativa in (c, re.sub(r",\s*([}\]])", r"\1", c)):     # virgula sobrando antes de } ou ]
            try:
                d = json.loads(tentativa)
                if isinstance(d, dict):
                    return d
            except ValueError:
                continue
    return None


def texto_sem_json(texto):
    return re.sub(r"```(?:json)?\s*\{.*?\}\s*```", "", texto or "", flags=re.S).strip()


def pesquisar(pedido, chave, modelo=MODELO_PADRAO, cancelar=None, ao_evento=None, max_buscas=20, max_leituras=12,
              max_tokens=16000, max_continuacoes=8, timeout=300):
    """
    Faz a pesquisa inteira (com as continuacoes de "pause_turn") e devolve um Resultado.
    ao_evento(tipo, dado): "busca" (consulta), "abrindo" (url), "lido" (titulo, url), "resultados" ([(t, url)]),
    "texto" (pedaco), "aviso" (texto), "rodada" (n).
    """
    if not chave:
        raise ErroPesquisa(_t("Falta a chave da API da Anthropic. Crie uma em console.anthropic.com (API Keys) e cole em "
                           "Opções ▸ Pesquisa com IA."))
    ev = ao_evento or (lambda *_: None)
    inicio = time.monotonic()
    res = Resultado(pedido={"titulo": pedido.titulo, "tipo": pedido.tipo, "ano": pedido.ano,
                            "minhas_copias": pedido.minhas_copias, "observacoes": pedido.observacoes,
                            "tmdb": pedido.tmdb},
                    modelo=modelo, quando=time.strftime("%Y-%m-%d %H:%M:%S"))

    def rastrear(tipo, dado):
        if tipo == "busca":
            res.buscas += 1
            res.rastro.append(("busca", dado, ""))
        elif tipo == "abrindo":
            res.leituras += 1
            res.rastro.append(("leitura", "", dado))
        elif tipo == "lido":
            res.rastro.append(("lido", dado[0], dado[1]))
        elif tipo == "aviso":
            res.rastro.append(("aviso", dado, ""))
        ev(tipo, dado)

    mensagens = [{"role": "user", "content": mensagem_do_pedido(pedido)}]
    versao = 0
    uso_total = {}
    for rodada in range(max_continuacoes + 1):
        busca_t, fetch_t = FERRAMENTAS[versao]
        corpo = {"model": modelo, "max_tokens": max_tokens, "system": no_idioma(SISTEMA), "stream": True,
                 "messages": mensagens,
                 "tools": [{"type": busca_t, "name": "web_search", "max_uses": max_buscas},
                           {"type": fetch_t, "name": "web_fetch", "max_uses": max_leituras,
                            "max_content_tokens": 30000, "citations": {"enabled": True}}]}
        res.ferramentas = "%s + %s" % (busca_t, fetch_t)
        ev("rodada", rodada + 1)
        montador = Montador(rastrear)
        tentativas = 0
        while True:
            try:
                with _requisicao(API_URL, corpo, {**_cab_api(chave), "accept": "text/event-stream"},
                                 timeout=timeout) as resp:
                    _ler_sse(resp, montador, cancelar)
                break
            except urllib.error.HTTPError as e:
                texto, tipo, msg = _erro_http(e)
                # ferramenta nova nao suportada por este modelo/conta: usa a versao basica
                if e.code == 400 and versao + 1 < len(FERRAMENTAS) and re.search(r"web_(search|fetch)|tool", msg, re.I):
                    versao += 1
                    busca_t, fetch_t = FERRAMENTAS[versao]
                    corpo["tools"][0]["type"], corpo["tools"][1]["type"] = busca_t, fetch_t
                    res.ferramentas = "%s + %s" % (busca_t, fetch_t)
                    rastrear("aviso", _t("usando a versão básica das ferramentas de busca (%s)") % msg[:120])
                    montador = Montador(rastrear)
                    continue
                if e.code in (429, 500, 502, 503, 529) and tentativas < 3:
                    tentativas += 1
                    espera = ESPERA_BASE * 2 ** tentativas
                    rastrear("aviso", _t("%s — tentando de novo em %d s") % (texto, espera))
                    for _ in range(int(espera * 5)):
                        if cancelar is not None and cancelar.is_set():
                            raise core.Cancelado()
                        time.sleep(0.2)
                    montador = Montador(rastrear)
                    continue
                raise ErroPesquisa(texto)
            except (urllib.error.URLError, socket.timeout, ConnectionError, ssl.SSLError) as e:
                if tentativas < 2:
                    tentativas += 1
                    rastrear("aviso", _t("conexão caiu (%s) — tentando de novo") % e)
                    montador = Montador(rastrear)
                    time.sleep(ESPERA_BASE * 0.6)
                    continue
                raise ErroPesquisa(_t("Sem conexão com a API da Anthropic: %s") % e)
        for k, v in (montador.uso or {}).items():
            if isinstance(v, (int, float)):
                uso_total[k] = uso_total.get(k, 0) + v
            elif isinstance(v, dict):
                alvo = uso_total.setdefault(k, {})
                for k2, v2 in v.items():
                    if isinstance(v2, (int, float)):
                        alvo[k2] = alvo.get(k2, 0) + v2
        conteudo = montador.conteudo()
        for b in conteudo:
            for c in b.get("citations") or []:
                if isinstance(c, dict) and c.get("url"):
                    item = (c.get("title") or "", c.get("url"), (c.get("cited_text") or "")[:200])
                    if item not in res.citacoes:
                        res.citacoes.append(item)
        mensagens.append({"role": "assistant", "content": conteudo})
        if montador.parada == "pause_turn":
            continue          # a API pausou a busca longa: manda de volta como veio e ela continua
        if montador.parada == "max_tokens":
            rastrear("aviso", _t("a resposta passou do limite de tamanho; pedindo para terminar"))
            mensagens.append({"role": "user", "content": "Continue de onde parou e termine com o bloco ```json."})
            continue
        break
    res.uso = uso_total
    # o texto final = todos os blocos de texto das mensagens do assistente
    partes = []
    for m in mensagens:
        if m["role"] == "assistant":
            partes += [b.get("text", "") for b in m["content"] if b.get("type") == "text"]
    res.texto = "".join(partes).strip()
    res.dados = extrair_json(res.texto)
    res.segundos = time.monotonic() - inicio
    if res.dados is None:
        rastrear("aviso", _t("a IA não devolveu o resumo estruturado (JSON); o texto dela está abaixo"))
    return res


# ----------------------------------------------------------------- historico
def _slug(texto):
    s = core.chave_texto(texto)[:40] or "pesquisa"
    return s


def gravar_resultado(res, pasta=None):
    pasta = Path(pasta) if pasta else PASTA_PESQUISAS
    pasta.mkdir(parents=True, exist_ok=True)
    nome = "%s - %s.json" % (time.strftime("%Y-%m-%d %H%M%S"), _slug(res.pedido.get("titulo", "")))
    caminho = pasta / nome
    res._recortes_gravados = []
    for i, png in enumerate(res.recortes or []):
        cam_png = caminho.with_name(_t("%s - quadro %d.png") % (caminho.stem, i + 1))
        with open(cam_png, "wb") as f:
            f.write(png)
        res._recortes_gravados.append(str(cam_png))
    tmp = caminho.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(res.para_dict(), f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)
    res.arquivo = str(caminho)
    return str(caminho)


def historico(pasta=None, limite=200):
    """[(caminho, titulo, quando)] das pesquisas gravadas, da mais nova para a mais velha."""
    pasta = Path(pasta) if pasta else PASTA_PESQUISAS
    out = []
    if not pasta.is_dir():
        return out
    for p in sorted(pasta.glob("*.json"), reverse=True)[:limite]:
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            dados = d.get("dados") or {}
            out.append((str(p), dados.get("titulo") or (d.get("pedido") or {}).get("titulo", "?"), d.get("quando", "")))
        except (OSError, ValueError):
            continue
    return out


def abrir_resultado(caminho):
    with open(caminho, encoding="utf-8") as f:
        d = json.load(f)
    r = Resultado.de_dict(d)
    r.arquivo = str(caminho)
    for nome in d.get("recortes") or []:
        try:
            with open(os.path.join(os.path.dirname(caminho), nome), "rb") as f:
                r.recortes.append(f.read())
        except OSError:
            pass
    return r


# ----------------------------------------------------------------- minhas copias (o que o programa leu dos arquivos)
def descrever_fontes(fontes, resultado_comparacao=None):
    """Texto com o que se sabe das copias que a pessoa tem (para a IA reconhecer a edicao de cada uma)."""
    linhas = []
    notas = {}
    if resultado_comparacao is not None and resultado_comparacao.ordem:
        for i, p in enumerate(resultado_comparacao.participantes):
            notas[p.fonte.caminho] = (resultado_comparacao.notas[i]["total"], p.nat.get("observacoes") or [])
    for f in fontes:
        v = f.video
        partes = ["- %s" % f.nome]
        if f.tipo == "dvd" and f.dvd_titulo is not None:
            t = f.dvd_titulo
            partes.append(_t("DVD-Video %s %s, título %d de %d, %s, %d capítulos") % (
                t.padrao, t.aspecto, t.numero, len(f.dvd_titulos), core.fmt_tempo(t.duracao, False), len(t.capitulos)))
            if t.audios:
                partes.append(_t("áudios: %s") % ", ".join(t.audios))
            if t.legendas:
                partes.append(_t("legendas: %s") % ", ".join(t.legendas))
            outros = [x for x in f.dvd_titulos if x is not t]
            if outros:
                partes.append(_t("outros títulos: %s") % "; ".join("%s (%s)" % (core.fmt_tempo(x.duracao, False),
                                                                             ", ".join(x.audios[:3]))
                                                               for x in outros[:4]))
        else:
            partes.append("%s, %s" % (f.nome_formato or f.formato, core.fmt_tempo(f.duracao, False)))
            if f.audios:
                partes.append(_t("áudios: %s") % " | ".join(f.audios[:6]))
        if v is not None:
            partes.append(_t("vídeo: %s") % f.resumo())
        if f.bitrate_total:
            partes.append(_t("%s Mb/s no total") % core.num(f.bitrate_total / 1e6, 1))
        if f.assinaturas:
            partes.append(_t("programas: %s") % "; ".join(f.assinaturas[:4]))
        tit = f.tags.get("title") or f.tags.get("TITLE")
        if tit:
            partes.append(_t("título nas etiquetas: %s") % tit[:80])
        if f.caminho in notas:
            nota, obs = notas[f.caminho]
            partes.append(_t("nota de imagem no EternalQuality: %s%s") % (core.num(nota, 1),
                                                                       ("; " + "; ".join(obs[:3])) if obs else ""))
        linhas.append(" · ".join(partes))
    return "\n".join(linhas)


# ----------------------------------------------------------------- relatorio HTML
def relatorio_html(res):
    import html as _h

    def e(x):
        return _h.escape(str(x if x is not None else ""))
    d = res.dados or {}
    ped = res.pedido or {}
    import EternalQuality_relatorio as rel
    h = [_t("<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\"><title>EternalQuality · releases · %s"
         "</title><style>%s .rel{margin:10px 0} .selo{display:inline-block;padding:1px 8px;border-radius:9px;"
         "font-size:12px;margin-right:6px;background:#2c313b} .bom{background:#1f6f45} .medio{background:#6b5a12}"
         " .ruim{background:#6b2323} .rec{border-color:#3ddc84}</style></head><body><main>")
         % (e(d.get("titulo") or ped.get("titulo")), rel.CSS)]
    h.append(_t('<div class="cab">%s<div><div class="sub">EternalQuality · avaliação de edições (%s)</div>'
             '<h1>%s</h1><div class="sub">%s%s · %s · %d buscas, %d páginas lidas</div></div></div>'
             '<div class="linha-vermelha"></div>') % (
                 rel._logo_svg(), e(res.modelo), e(d.get("titulo") or ped.get("titulo")),
                 e(d.get("titulo_original") and d.get("titulo_original") != d.get("titulo") and
                   ("(" + d["titulo_original"] + ") ") or ""), e(d.get("ano") or ped.get("ano") or ""),
                 e(res.quando), res.buscas, res.leituras))
    h.append(conteudo_html(res, e))
    h.append(_t("<footer>Feito pelo EternalQuality %s com o %s e busca na web. A IA resume o que achou; confira nas "
             "fontes.</footer></main></body></html>") % (e(core.VERSAO), e(res.modelo)))
    return "".join(h)


# As opções fixas que a IA devolve (o esquema do JSON é sempre em português) e que só são traduzidas ao mostrar
OPCOES_DA_IA = ("nenhum", "leve", "moderado", "forte", "desconhecido", "fiel", "alterada", "completo", "cortado",
                "errado", "boa", "regular", "ruim", "alta", "média", "baixa", "análise", "fórum",
                "comparação de capturas", "base de dados", "loja")


def mostrar_opcao(valor):
    """'forte' -> 'strong' em inglês; o que vem depois da opção ("cortado (em cima)") fica como a IA escreveu."""
    texto = str(valor or "")
    for opcao in OPCOES_DA_IA:
        if texto.lower() == opcao or texto.lower().startswith((opcao + " ", opcao + ",", opcao + ";")):
            return _t(opcao) + texto[len(opcao):]
    return texto


def _selo(valor, bom=("nenhum", "fiel", "completo", "boa"), ruim=("forte", "alterada", "cortado", "errado", "ruim")):
    v = (valor or "").lower()
    if not v or v.startswith("desconhec"):
        return "selo", "?"
    if any(v.startswith(b) for b in bom):
        return "selo bom", valor
    if any(v.startswith(r) for r in ruim):
        return "selo ruim", valor
    return "selo medio", valor


def capturas_html(res, e, imagem=None):
    """Tabela do que foi medido nas capturas. imagem(i, png) -> src da <img> (janela: recurso; relatorio: base64)."""
    c = res.capturas
    if not c:
        return ""
    h = [_t('<h2>Medido nas capturas</h2><p class="sub">%d quadro(s) iguais alinhados na tela de %s; grão e textura '
         'comparados na mesma escala (≈%s linhas), em relação à outra edição que mais preserva (100%% = igual). '
         'Medida, não opinião.</p>') % (
             c.get("pares", 0), e(c.get("referencia")), c.get("escala_comum"))]
    h.append(_t('<table class="ficha"><tr><th>Edição</th><th>Captura</th><th>DNR</th><th>Grão</th><th>Textura fina</th>'
             '<th>Enquadramento</th><th>Cor</th></tr>'))

    def pct(v):
        return "—" if v is None else (_t("mais de 500%") if v > 5 else "%s%%" % core.num(100 * v))
    for ed in c.get("edicoes", []):
        x = ed.get("medidas") or {}
        cls, _ = _selo(x.get("dnr") or "")
        h.append('<tr><td><b>%s</b></td><td>%s</td><td><span class="%s">&nbsp;%s&nbsp;</span></td><td>%s</td>'
                 '<td>%s</td><td>%s</td><td>%s</td></tr>' % (
                     e(ed.get("nome")), e(x.get("resolucao")), cls, e(mostrar_opcao(x.get("dnr"))), e(pct(x.get("grao_rel"))),
                     e(pct(x.get("textura_rel"))), e(x.get("enquadramento")), e(x.get("cor"))))
    h.append("</table>")
    for ed in c.get("edicoes", []):
        h.append("<p><b>%s:</b> %s</p>" % (e(ed.get("nome")), e(" ".join(ed.get("achados") or []))))
    for a in c.get("avisos") or []:
        h.append('<div class="aviso">%s</div>' % e(a))
    if imagem is not None:
        for i, png in enumerate(res.recortes[:6]):
            h.append('<p><img src="%s" width="%d"></p>' % (imagem(i, png), 760))
    return "".join(h)


def _src_base64(i, png):
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def conteudo_html(res, e=None, imagem=_src_base64):
    """O miolo do resultado (usado na janela e no relatorio)."""
    import html as _h
    e = e or (lambda x: _h.escape(str(x if x is not None else "")))
    d = res.dados or {}
    h = []
    medido = capturas_html(res, e, imagem)
    fontes = {int(f.get("n")): f for f in d.get("fontes") or [] if str(f.get("n", "")).isdigit()}
    rec = d.get("recomendacao") or {}
    rels = d.get("releases") or []
    por_id = {r.get("id"): r for r in rels}
    if not d:
        if res.texto:
            h.append(_t('<div class="cartao"><p>A IA não devolveu o resumo estruturado. O texto completo:</p><div>%s</div>'
                     '</div>') % e(res.texto).replace("\n", "<br>"))
        return "".join(h) + medido
    if d.get("resumo"):
        h.append('<div class="cartao"><p>%s</p></div>' % e(d["resumo"]))
    r = por_id.get(rec.get("release"))
    if r:
        h.append(_t('<div class="cartao vencedor rec"><div class="sub">EDIÇÃO RECOMENDADA · confiança %s</div>'
                 '<div class="titulo" style="font-size:20px;font-weight:700">%s</div><p>%s</p>%s%s</div>') % (
                     e(mostrar_opcao(rec.get("confianca", "?"))), e(rotulo_release(r)), e(rec.get("por_que", "")),
                     (_t('<p class="sub">2ª opção: %s</p>') % e(rotulo_release(por_id[rec["alternativa"]])))
                     if rec.get("alternativa") in por_id else "",
                     ('<p class="sub">%s</p>' % e(rec["observacao"])) if rec.get("observacao") else ""))
    h.append(medido)
    if d.get("sobre_minhas_copias"):
        h.append(_t('<h2>Suas cópias</h2><div class="cartao"><p>%s</p></div>') % e(d["sobre_minhas_copias"]))
    if rels:
        h.append(_t("<h2>Edições encontradas</h2>"))
    for r in sorted(rels, key=lambda x: -(x.get("nota_imagem") or -1) if isinstance(x.get("nota_imagem"), (int, float))
                    else 1):
        selos = []
        for rot, chave in (("DNR", "dnr"), (_t("realce"), "realce_bordas"), (_t("cor"), "cor"), (_t("enquadr."), "enquadramento"),
                           (_t("compressão"), "compressao")):
            cls, val = _selo(r.get(chave) or "", bom=("nenhum", "fiel", "completo", "boa"),
                             ruim=("forte", "alterada", "cortado", "errado", "ruim"))
            if chave == "dnr" and (r.get(chave) or "").lower().startswith(("leve",)):
                cls = "selo medio"
            selos.append('<span class="%s">&nbsp;%s: %s&nbsp;</span>' % (cls, e(rot), e(mostrar_opcao(val))))
        nota = r.get("nota_imagem")
        fts = ", ".join('<a href="%s">[%s]</a>' % (e(fontes[n].get("url", "")), n) for n in r.get("fontes") or []
                        if isinstance(n, int) and n in fontes)
        h.append('<div class="cartao rel%s"><div style="font-size:16px;font-weight:700">%s%s</div>'
                 '<div style="margin:6px 0">%s</div><table class="ficha">%s</table>%s%s<p>%s</p>%s</div>' % (
                     " rec" if r is por_id.get(rec.get("release")) else "", e(rotulo_release(r)),
                     (_t(' · imagem <span class="nota">%s/10</span>') % e(nota)) if isinstance(nota, (int, float)) else "",
                     " &nbsp;".join(selos),
                     "".join("<tr><td>%s</td><td>%s</td></tr>" % (e(rot), e(r.get(k))) for rot, k in (
                         ("Master", "master"), (_t("Sistema"), "sistema"), (_t("Proporção"), "proporcao"),
                         (_t("Duração / versão"), "duracao"), (_t("Códigos"), "codigos")) if r.get(k)),
                     (_t('<b>A favor:</b><ul class="pro">%s</ul>') % "".join("<li>%s</li>" % e(x) for x in r["pontos_fortes"]))
                     if r.get("pontos_fortes") else "",
                     (_t('<b>Contra:</b><ul class="contra">%s</ul>') % "".join("<li>%s</li>" % e(x) for x in r["pontos_fracos"]))
                     if r.get("pontos_fracos") else "",
                     e(r.get("veredito", "")), (_t('<p class="sub">Fontes: %s</p>') % fts) if fts else ""))
    if d.get("lacunas"):
        h.append(_t('<h2>O que não deu para confirmar</h2><div class="aviso">%s</div>') % e(d["lacunas"]))
    if fontes:
        h.append("<h2>Fontes</h2><ol>")
        for n in sorted(fontes):
            f = fontes[n]
            h.append('<li value="%d"><a href="%s">%s</a> <span class="sub">%s%s</span><br>%s</li>' % (
                n, e(f.get("url", "")), e(f.get("titulo") or f.get("url")), e(mostrar_opcao(f.get("tipo", ""))),
                (" · " + e(f.get("data"))) if f.get("data") else "", e(f.get("o_que_diz", ""))))
        h.append("</ol>")
    lidas = [(t, u) for k, t, u in res.rastro if k == "lido" and u]
    buscas = [t for k, t, u in res.rastro if k == "busca"]
    if buscas or lidas:
        h.append(_t('<h2>Rastro da pesquisa</h2><p class="sub">Buscas: %s</p>') % e(" · ".join(buscas)))
        if lidas:
            h.append(_t('<p class="sub">Páginas lidas inteiras:</p><ul>%s</ul>') % "".join(
                '<li><a href="%s">%s</a></li>' % (e(u), e(t or u)) for t, u in lidas))
    uso = res.uso or {}
    if res.modelo.startswith("ollama:"):
        h.append(_t('<p class="sub">IA local %s (grátis, no seu PC) · %s tokens lidos, %s escritos · %d link(s) · %s</p>')
                 % (e(res.modelo[7:]), core.num(uso.get("input_tokens", 0)), core.num(uso.get("output_tokens", 0)),
                    res.leituras, core.fmt_duracao(res.segundos)))
    elif res.modelo == "medida":
        h.append(_t('<p class="sub">Só medida (sem IA) · %s</p>') % core.fmt_duracao(res.segundos))
    else:
        h.append(_t('<p class="sub">%s · %s tokens de entrada, %s de saída · %d buscas (US$ 10 por 1.000 buscas, mais '
                 'os tokens) · %s</p>') % (e(res.modelo), core.num(uso.get("input_tokens", 0)),
                                          core.num(uso.get("output_tokens", 0)), res.buscas,
                                          core.fmt_duracao(res.segundos)))
    return "".join(h)


def no_idioma(instrucoes):
    """As instruções da IA são em português; com a interface em inglês, ela responde em inglês. As chaves do JSON e
    as opções fixas do esquema continuam em português (o programa lê por elas; mostrar_opcao traduz na tela)."""
    if atual() != "en":
        return instrucoes
    return re.sub(r"(Responda|Escreva) em português do Brasil", "Write in English", instrucoes) + (
        "\n\nIMPORTANT: the person reads English. Write every free text (summary, reasons, strengths, weaknesses, "
        "verdicts, countries, gaps...) in English. Keep the JSON keys and the fixed options of the schema (nenhum, "
        "leve, moderado, forte, desconhecido, fiel, alterada, completo, cortado, errado, boa, regular, ruim, alta, "
        "média, baixa...) exactly as given, in Portuguese; an explanation after one of them is in English.")


def rotulo_release(r):
    partes = [r.get("formato") or "?"]
    for k in ("pais", "selo", "ano_lancamento"):
        v = str(r.get(k) or "").strip()
        if v and v not in ("?", "-", "—") and not v.lower().startswith("desconhec"):
            partes.append(v)
    return " · ".join(partes)


def gravar_relatorio(res, caminho):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(relatorio_html(res))
    os.replace(tmp, caminho)
    return caminho
