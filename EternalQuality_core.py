# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_core.py - nucleo do EternalQuality (tudo que NAO e janela e NAO e metrica).

O EternalQuality compara FONTES do mesmo clipe (um VOB, um AVI, um MKV do YouTube, um capitulo de DVD, um trecho de
uma live...) e diz qual tem a melhor IMAGEM. O audio nao entra na nota: a musica boa vem depois, pelo EternalDub.

Regras da casa (iguais as das outras ferramentas Eternal):
  * NADA e recodificado. A analise so LE quadros (FFmpeg -> numpy) e numeros (ffprobe). Exportar o vencedor e copia:
    de setores (DVD), de pacotes (MKV/MP4, motor do EternalCut) ou de bytes alinhados ao GOP (VOB/MPG sem IFO).
  * Os horarios sao os do proprio arquivo: tempo 0 = primeiro horario do arquivo (o FFmpeg busca `-ss T` em
    start_time + T e, com `-copyts`, devolve os horarios originais; t = pts - start_time). Num DVD, o tempo e o do
    TITULO (soma das celulas do IFO) e cada trecho continuo de celulas e lido pelos bytes exatos.
  * Leitura de quadros para analise sempre com `-fps_mode passthrough` (armadilha #12 das notas: sem isso o FFmpeg
    duplica/descarta quadros num rawvideo e os horarios ficam desencontrados).

Este modulo tem: o FFmpeg (achar, versao, identidade), rodar programas com cancelamento, as FONTES (arquivo ou DVD),
a leitura de quadros como numpy, a lista de pacotes (bitrate do trecho, quadros-chave), a area util (bordas pretas)
e o cache em ~/.eternalquality.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np

import EternalQuality_dvd as dvd
from EternalQuality_idioma import VIRGULA, _t

VERSAO = "1.4.1"
NOME = "EternalQuality"
WINDOWS = sys.platform == "win32"
CRIAR_SEM_JANELA = 0x08000000 if WINDOWS else 0
PASTA_DADOS = Path(os.environ.get("ETERNALQUALITY_DADOS") or (Path.home() / ".eternalquality"))
CACHE_DIR = PASTA_DADOS / "cache"

EXT_VIDEO = (".mkv", ".mp4", ".m4v", ".webm", ".mov", ".avi", ".ts", ".m2ts", ".mts", ".mpg", ".mpeg", ".vob",
             ".wmv", ".asf", ".flv", ".3gp", ".ogv", ".divx", ".dv", ".mxf", ".rm", ".rmvb", ".f4v", ".m2v")


class ErroQualidade(RuntimeError):
    """Erro que vai para a tela como esta (texto pronto em portugues)."""


class Cancelado(Exception):
    pass


# ----------------------------------------------------------------- FFmpeg
def pasta_do_programa():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _candidatos_ffmpeg(nome):
    """Mesma ordem do EternalDub/EternalCut: pasta do programa > PATH > pastas comuns do Windows (winget/gyan)."""
    exe = nome + (".exe" if WINDOWS else "")
    base = pasta_do_programa()
    proprios = [base / exe, base / "ffmpeg" / exe, base / "ffmpeg" / "bin" / exe, base / "bin" / exe]
    comuns = []
    if WINDOWS:
        local = os.environ.get("LOCALAPPDATA", "")
        if local:
            comuns.append(Path(local) / "Microsoft" / "WinGet" / "Links" / exe)
            try:
                comuns += sorted((Path(local) / "Microsoft" / "WinGet" / "Packages").glob(
                    "Gyan.FFmpeg*/ffmpeg-*/bin/" + exe), reverse=True)
            except OSError:
                pass
        for raiz in (os.environ.get("ProgramFiles", r"C:\Program Files"), "C:\\"):
            comuns += [Path(raiz) / "ffmpeg" / "bin" / exe, Path(raiz) / "ffmpeg" / exe]
        comuns.append(Path.home() / ".eternaltube" / "bin" / exe)
    return [str(x) for x in proprios], [str(x) for x in comuns]


@dataclass
class Ferramentas:
    ffmpeg: str = "ffmpeg"
    ffprobe: str = "ffprobe"


def achar_ferramentas(salvas=None):
    salvas = salvas or {}
    f = Ferramentas()
    for nome in ("ffmpeg", "ffprobe"):
        salvo = salvas.get(nome) or ""
        proprios, comuns = _candidatos_ffmpeg(nome)
        if salvo and (os.path.isfile(salvo) or shutil.which(salvo)):
            escolhido = salvo
        else:
            escolhido = (next((c for c in proprios if os.path.isfile(c)), None) or shutil.which(nome)
                         or next((c for c in comuns if os.path.isfile(c)), None) or nome)
        setattr(f, nome, escolhido)
    return f


def ffmpeg_ok(f):
    return bool(shutil.which(f.ffmpeg) or os.path.isfile(f.ffmpeg)) and \
        bool(shutil.which(f.ffprobe) or os.path.isfile(f.ffprobe))


def _texto(b):
    return (b or b"").decode("utf-8", "replace")


_RECURSOS = {}


def versao_ffmpeg(f):
    chave = (f.ffmpeg, "versao")
    if chave not in _RECURSOS:
        try:
            p = subprocess.run([f.ffmpeg, "-hide_banner", "-version"], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=CRIAR_SEM_JANELA,
                               timeout=20)
            linha = _texto(p.stdout).strip().splitlines()[0]
            _RECURSOS[chave] = " ".join(linha.split()[:3])
        except Exception:
            _RECURSOS[chave] = "ffmpeg (?)"
    return _RECURSOS[chave]


def identidade_ffmpeg(f):
    """Versao + arquivo: entra na chave do cache (versoes diferentes podem decodificar diferente)."""
    chave = (f.ffmpeg, "identidade")
    if chave not in _RECURSOS:
        caminho = shutil.which(f.ffmpeg) or f.ffmpeg
        try:
            st = os.stat(caminho)
            extra = "%d|%d" % (st.st_size, int(st.st_mtime))
        except OSError:
            extra = ""
        _RECURSOS[chave] = "%s|%s|%s" % (versao_ffmpeg(f), os.path.abspath(caminho), extra)
    return _RECURSOS[chave]


def args_passthrough(f):
    """`-fps_mode passthrough` (FFmpeg 5.1+) ou `-vsync passthrough` (FFmpeg 4.x / 5.0)."""
    chave = (f.ffmpeg, "fps_mode")
    if chave not in _RECURSOS:
        try:
            p = subprocess.run([f.ffmpeg, "-hide_banner", "-v", "error", "-f", "lavfi", "-i",
                                "color=s=16x16:d=0.1", "-fps_mode", "passthrough", "-f", "null", "-"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                               creationflags=CRIAR_SEM_JANELA, timeout=30)
            _RECURSOS[chave] = p.returncode == 0
        except Exception:
            _RECURSOS[chave] = True
    return ["-fps_mode", "passthrough"] if _RECURSOS[chave] else ["-vsync", "passthrough"]


def tem_filtro(f, nome):
    chave = (f.ffmpeg, "filtro", nome)
    if chave not in _RECURSOS:
        try:
            p = subprocess.run([f.ffmpeg, "-hide_banner", "-h", "filter=" + nome], stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=CRIAR_SEM_JANELA,
                               timeout=20)
            txt = (_texto(p.stdout) + _texto(p.stderr)).lower()
            _RECURSOS[chave] = "unknown filter" not in txt and nome in txt
        except Exception:
            _RECURSOS[chave] = False
    return _RECURSOS[chave]


def problemas_ffmpeg(f):
    if not ffmpeg_ok(f):
        return [_t("O FFmpeg não foi encontrado (ffmpeg e ffprobe). Instale com:  winget install Gyan.FFmpeg  "
                "ou indique o caminho em Opções.")]
    return []


# ----------------------------------------------------------------- rodar programas
def matar(p):
    """Encerra o programa (no Windows, a arvore inteira: o ffmpeg.exe de alguns instaladores e um atalho)."""
    if p.poll() is not None:
        return
    if WINDOWS:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, creationflags=CRIAR_SEM_JANELA,
                           timeout=10)
        except Exception:
            pass
    try:
        p.kill()
    except OSError:
        pass


def executar(cmd, ao_ler=None, cancelar=None, ao_linha_erro=None, bloco=1 << 20):
    """
    Roda um programa lendo a saida em pedacos (ao_ler(bytes)) e o texto de erro linha a linha (ao_linha_erro(str)).
    `cancelar` (threading.Event) encerra o programa em ~0,2 s e levanta Cancelado. Devolve (rc, texto_de_erro).
    """
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                             creationflags=CRIAR_SEM_JANELA)
    except FileNotFoundError:
        raise ErroQualidade(_t("Programa não encontrado: %s\nInstale o FFmpeg (winget install Gyan.FFmpeg) ou indique "
                            "o caminho em Opções.") % cmd[0])
    erros = []

    def ler_erros():
        for linha in iter(p.stderr.readline, b""):
            t = _texto(linha)
            if len(erros) < 4000:
                erros.append(t)
            elif len(erros) == 4000:
                erros.append("...\n")
            if ao_linha_erro:
                try:
                    ao_linha_erro(t)
                except Exception:
                    pass
    t_err = threading.Thread(target=ler_erros, daemon=True)
    t_err.start()
    motivo = {"v": None}

    def vigiar():
        while p.poll() is None:
            if cancelar is not None and cancelar.is_set():
                motivo["v"] = "cancelado"
                matar(p)
                return
            time.sleep(0.2)
    t_vig = threading.Thread(target=vigiar, daemon=True)
    t_vig.start()
    try:
        while True:
            dados = p.stdout.read1(bloco) if hasattr(p.stdout, "read1") else p.stdout.read(bloco)
            if not dados:
                break
            if ao_ler:
                ao_ler(dados)
            if cancelar is not None and cancelar.is_set():
                motivo["v"] = "cancelado"
                break
    finally:
        if p.poll() is None:
            matar(p)
        rc = p.wait()
        t_err.join(10)
        t_vig.join(1)
        for fh in (p.stdout, p.stderr):
            try:
                fh.close()
            except Exception:
                pass
    if motivo["v"] == "cancelado":
        raise Cancelado()
    return rc, "".join(erros)


def rodar(cmd, cancelar=None, ao_linha_erro=None):
    partes = []
    rc, err = executar(cmd, partes.append, cancelar, ao_linha_erro)
    return rc, b"".join(partes), err


# ----------------------------------------------------------------- textos
def fmt_tempo(t, decimos=True):
    """Segundos -> '3:45.2' ou '1:02:03.4' (tempo dentro do arquivo)."""
    if t is None:
        return "–"
    sinal = "-" if t < 0 else ""
    t = abs(float(t))
    q = int(round(t * 10)) if decimos else int(round(t))
    s, d = (divmod(q, 10) if decimos else (q, 0))
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    base = ("%d:%02d:%02d" % (h, m, s)) if h else ("%d:%02d" % (m, s))
    return sinal + base + ((VIRGULA + "%d" % d) if decimos else "")


def fmt_quadro(t):
    """Segundos -> '3:45,24' (centesimos: da para ver a diferenca de um quadro de DVD, 0,04 s)."""
    if t is None:
        return "–"
    sinal = "-" if t < 0 else ""
    q = int(round(abs(float(t)) * 100))
    s, c = divmod(q, 100)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    return sinal + (("%d:%02d:%02d" % (h, m, s)) if h else ("%d:%02d" % (m, s))) + (VIRGULA + "%02d" % c)


def fmt_duracao(t):
    t = float(t or 0)
    m, s = divmod(int(round(t)), 60)
    h, m = divmod(m, 60)
    if h:
        return "%d h %02d min" % (h, m)
    return "%d min %02d s" % (m, s) if m else ("%s s" % num(t, 1))


def ler_tempo(texto):
    """'3:45.2', '3:45,2', '1:02:03', '225.5', '225,5' -> segundos (float). Levanta ValueError."""
    t = str(texto or "").strip().replace(",", ".")
    if not t:
        raise ValueError(_t("tempo vazio"))
    partes = t.split(":")
    if len(partes) > 3:
        raise ValueError(_t("tempo inválido: %s") % texto)
    total = 0.0
    for p in partes:
        total = total * 60 + float(p)
    return total


def num(x, casas=0):
    """Numero no jeito brasileiro: 1.234,5."""
    if x is None:
        return "–"
    s = ("{:,.%df}" % casas).format(float(x))
    if VIRGULA == ".":                           # em inglês, o jeito do próprio Python: 1,234.5
        return s
    return s.replace(",", "§").replace(".", VIRGULA).replace("§", ".")


def tamanho_legivel(n):
    n = float(n or 0)
    for un in ("bytes", "KB", "MB", "GB", "TB"):
        if n < 1024 or un == "TB":
            return ("%s %s" % (num(n, 0 if un == "bytes" else 1), un))
        n /= 1024.0


def chave_texto(s):
    """Para achar fontes pelo nome: sem acentos, sem pontuacao, minusculas ('T.V.' = 'tv')."""
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    # letras cirilicas que parecem latinas (pastas de torrent: 'А-HA' com A cirilico)
    s = s.translate(str.maketrans("АВЕКМНОРСТХаеорсухіІ", "ABEKMHOPCTXaeopcyxiI"))
    s = s.casefold()
    return re.sub(r"[^0-9a-z]+", "", s)


def palavras(s):
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.translate(str.maketrans("АВЕКМНОРСТХаеорсухіІ", "ABEKMHOPCTXaeopcyxiI")).casefold()
    return [w for w in re.split(r"[^0-9a-z]+", s) if w]


def nome_de_arquivo_seguro(s, limite=150):
    s = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", str(s or "")).strip(" .")
    s = re.sub(r"\s+", " ", s)
    return (s[:limite].rstrip(" .") or "EternalQuality")


# ----------------------------------------------------------------- fontes
def _flt(x):
    try:
        v = float(x)
        return v if v == v else None
    except (TypeError, ValueError):
        return None


def _razao(texto):
    if not texto or texto in ("0/0", "N/A"):
        return None
    try:
        if ":" in str(texto):
            a, b = str(texto).split(":")
            r = Fraction(int(a), int(b))
        else:
            r = Fraction(str(texto))
        return r if r > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


@dataclass
class Video:
    idx: int = 0
    codec: str = ""
    nome_codec: str = ""
    perfil: str = ""
    nivel: int = 0
    largura: int = 0
    altura: int = 0
    sar: Fraction = None          # proporcao do pixel (None = nao informado -> quadrado)
    dar: float = 0.0
    fps: Fraction = None
    pix_fmt: str = ""
    bits: int = 8
    campos: str = ""              # field_order do ffprobe
    cor_faixa: str = ""
    cor_matriz: str = ""
    cor_primarias: str = ""
    cor_transferencia: str = ""
    bitrate_declarado: int = 0
    tag: str = ""
    n_quadros: int = 0

    @property
    def entrelacado_declarado(self):
        return (self.campos or "progressive") not in ("progressive", "unknown", "")

    @property
    def fps_f(self):
        return float(self.fps) if self.fps else 25.0

    @property
    def subamostragem(self):
        p = self.pix_fmt or ""
        if "444" in p or p.startswith(("rgb", "bgr", "gbr")):
            return "4:4:4"
        if "422" in p:
            return "4:2:2"
        if "411" in p:
            return "4:1:1"
        if "410" in p:
            return "4:1:0"
        return "4:2:0" if p else ""

    @property
    def faixa_limitada(self):
        return self.cor_faixa not in ("pc", "full", "jpeg") and not self.pix_fmt.startswith("yuvj")


NOMES_CODEC = {
    "mpeg2video": "MPEG-2", "mpeg1video": "MPEG-1", "mpeg4": _t("MPEG-4 Parte 2"), "h264": "H.264/AVC",
    "hevc": "H.265/HEVC", "vp9": "VP9", "vp8": "VP8", "av1": "AV1", "wmv1": "WMV7", "wmv2": "WMV8",
    "wmv3": "WMV9", "vc1": "VC-1", "msmpeg4v3": "DivX 3 (MS-MPEG4 v3)", "msmpeg4v2": "MS-MPEG4 v2",
    "msmpeg4v1": "MS-MPEG4 v1", "h263": "H.263", "flv1": "Sorenson Spark (FLV)", "rv40": "RealVideo 4",
    "rv30": "RealVideo 3", "rv20": "RealVideo 2", "dvvideo": "DV", "mjpeg": "Motion JPEG", "prores": "ProRes",
    "ffv1": _t("FFV1 (sem perda)"), "theora": "Theora", "svq3": "Sorenson 3", "cinepak": "Cinepak",
    "indeo5": "Indeo 5", "indeo3": "Indeo 3", "dnxhd": "DNxHD", "huffyuv": _t("HuffYUV (sem perda)"),
    "utvideo": _t("Ut Video (sem perda)"), "rawvideo": _t("sem compressão"),
}


@dataclass
class Pedaco:
    """Um trecho do tempo da fonte que o FFmpeg le como um arquivo so."""
    t0: float
    t1: float
    url: str
    entrada: list = field(default_factory=list)    # opcoes antes do -i (protocolos)
    inicio_pts: float = 0.0                         # start_time desse arquivo/URL
    mapa: str = "0:v:0"


@dataclass
class Fonte:
    caminho: str
    nome: str
    tipo: str = "arquivo"            # arquivo / dvd
    formato: str = ""
    nome_formato: str = ""
    duracao: float = 0.0
    tamanho: int = 0
    mtime: float = 0.0
    video: Video = None
    audios: list = field(default_factory=list)
    legendas: int = 0
    capitulos: list = field(default_factory=list)   # [(ini, fim, titulo)] no tempo da fonte
    tags: dict = field(default_factory=dict)
    pedacos: list = field(default_factory=list)
    dvd_titulo: object = None
    dvd_titulos: list = field(default_factory=list)
    assinaturas: list = field(default_factory=list)  # codificador/programas achados (x264 CRF 20, XviD...)
    inicio_arquivo: float = 0.0
    bitrate_total: int = 0

    @property
    def chave(self):
        """Identidade estavel (caminho + tamanho + data + titulo do DVD)."""
        base = "%s|%d|%d|%s" % (os.path.normcase(os.path.abspath(self.caminho)), self.tamanho, int(self.mtime),
                                self.dvd_titulo.numero if self.dvd_titulo else "")
        return hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]

    def pedaco_em(self, t):
        """(pedaco, tempo dentro dele) para o tempo t da fonte."""
        if not self.pedacos:
            raise ErroQualidade(_t("Fonte sem vídeo: %s") % self.caminho)
        for p in self.pedacos:
            if t < p.t1 - 1e-3:
                return p, max(0.0, t - p.t0)
        p = self.pedacos[-1]
        return p, max(0.0, t - p.t0)

    @property
    def pasta(self):
        return os.path.dirname(os.path.abspath(self.caminho)) if self.tipo == "arquivo" else \
            os.path.abspath(self.caminho)

    def resumo(self):
        v = self.video
        if v is None:
            return _t("sem vídeo")
        partes = [NOMES_CODEC.get(v.codec, v.codec.upper()), "%d×%d" % (v.largura, v.altura)]
        if v.sar and v.sar != 1:
            partes.append("pixel %d:%d" % (v.sar.numerator, v.sar.denominator))
        partes.append(_t("%s qps") % num(v.fps_f, 3 if abs(v.fps_f - round(v.fps_f)) > 0.001 else 0))
        if v.entrelacado_declarado:
            partes.append(_t("entrelaçado"))
        return " · ".join(partes)

    def para_dict(self):
        v = self.video
        d = {"caminho": self.caminho, "nome": self.nome, "tipo": self.tipo, "formato": self.formato,
             "duracao": self.duracao, "tamanho": self.tamanho, "audios": self.audios,
             "assinaturas": self.assinaturas, "capitulos": self.capitulos}
        if self.dvd_titulo is not None:
            d["dvd"] = {"titulo": self.dvd_titulo.numero, "capitulos": len(self.dvd_titulo.capitulos),
                        "padrao": self.dvd_titulo.padrao, "aspecto": self.dvd_titulo.aspecto}
        if v is not None:
            d["video"] = {"codec": v.codec, "perfil": v.perfil, "largura": v.largura, "altura": v.altura,
                          "sar": str(v.sar) if v.sar else "1", "dar": round(v.dar, 4), "fps": str(v.fps),
                          "pix_fmt": v.pix_fmt, "campos": v.campos, "faixa": v.cor_faixa, "matriz": v.cor_matriz,
                          "bitrate_declarado": v.bitrate_declarado, "tag": v.tag}
        return d


def _ffprobe_json(ferr, entrada, url, cancelar=None, extra=None):
    cmd = [ferr.ffprobe, "-v", "error"] + list(entrada) + ["-show_format", "-show_streams", "-show_chapters"] + \
        list(extra or []) + ["-of", "json", url]
    rc, out, err = rodar(cmd, cancelar)
    if rc != 0:
        raise ErroQualidade(_t("Não consegui abrir:\n%s\n\n%s") % (url, err.strip()[-1500:]))
    try:
        return json.loads(_texto(out) or "{}")
    except ValueError:
        raise ErroQualidade(_t("O ffprobe devolveu uma resposta estranha para:\n%s") % url)


def _video_do_json(j):
    melhor = None
    for s in j.get("streams", []) or []:
        if s.get("codec_type") != "video":
            continue
        if (s.get("disposition") or {}).get("attached_pic"):
            continue          # capa embutida (armadilha #17)
        if s.get("codec_name") in ("png", "mjpeg", "bmp", "gif") and (s.get("disposition") or {}).get("attached_pic"):
            continue
        melhor = s
        break
    if melhor is None:
        return None
    s = melhor
    v = Video(idx=int(s.get("index", 0)), codec=s.get("codec_name", "") or "",
              nome_codec=s.get("codec_long_name", "") or "", perfil=s.get("profile", "") or "",
              nivel=int(_flt(s.get("level")) or 0), largura=int(s.get("width") or 0),
              altura=int(s.get("height") or 0), pix_fmt=s.get("pix_fmt", "") or "",
              campos=s.get("field_order", "") or "", cor_faixa=s.get("color_range", "") or "",
              cor_matriz=s.get("color_space", "") or "", cor_primarias=s.get("color_primaries", "") or "",
              cor_transferencia=s.get("color_transfer", "") or "",
              bitrate_declarado=int(_flt(s.get("bit_rate")) or 0), tag=s.get("codec_tag_string", "") or "",
              n_quadros=int(_flt(s.get("nb_frames")) or 0))
    v.sar = _razao(s.get("sample_aspect_ratio"))
    dar = _razao(s.get("display_aspect_ratio"))
    v.dar = float(dar) if dar else (v.largura * float(v.sar or 1) / v.altura if v.altura else 0.0)
    fps = _razao(s.get("avg_frame_rate"))
    r = _razao(s.get("r_frame_rate"))
    if fps is None or fps > 240 or (r and abs(float(fps) - float(r)) / float(r) > 0.02 and float(r) <= 120):
        fps = r or fps
    v.fps = fps
    m = re.search(r"(\d+)(le|be)?$", v.pix_fmt)
    v.bits = 10 if "10" in v.pix_fmt else 12 if "12" in v.pix_fmt else 16 if "16" in v.pix_fmt else 8
    if m and v.pix_fmt.startswith(("yuv", "gray")) and m.group(1) in ("10", "12", "16"):
        v.bits = int(m.group(1))
    return v


def _audios_do_json(j):
    out = []
    for s in j.get("streams", []) or []:
        if s.get("codec_type") != "audio":
            continue
        canais = int(s.get("channels") or 0)
        taxa = int(_flt(s.get("sample_rate")) or 0)
        br = int(_flt(s.get("bit_rate")) or 0)
        partes = [(s.get("codec_name") or "?").upper().replace("PCM_", "PCM ")]
        if canais:
            partes.append({1: "mono", 2: _t("estéreo")}.get(canais, _t("%d canais") % canais))
        if taxa:
            partes.append("%s kHz" % num(taxa / 1000.0, 1 if taxa % 1000 else 0))
        if br:
            partes.append("%d kb/s" % (br // 1000))
        out.append(" · ".join(partes))
    return out


def assinaturas_do_arquivo(caminho, tags=None, limite=8 << 20):
    """
    Programas/codificadores achados no comeco do arquivo e nas etiquetas: 'x264 (CRF 23)', 'XviD 1.2.1',
    'VirtualDubMod', 'HandBrake', 'Topaz Video AI'... Ajuda a explicar a origem de cada copia.
    """
    achados = []
    try:
        with open(caminho, "rb") as f:
            dados = f.read(limite)
    except OSError:
        dados = b""
    m = re.search(rb"x264 - core (\d+)[^\x00]{0,1500}", dados)
    if m:
        texto = _texto(m.group(0))
        crf = re.search(r"\bcrf=([\d.]+)", texto)
        br = re.search(r"\bbitrate=(\d+)", texto)
        rc = re.search(r"\brc=(\w+)", texto)
        det = "CRF %s" % crf.group(1).rstrip("0").rstrip(".") if crf else \
            ("%s kb/s" % br.group(1) if br else (rc.group(1) if rc else ""))
        achados.append("x264 core %s%s" % (m.group(1).decode(), (" (" + det + ")") if det else ""))
    m = re.search(rb"x265 \(build (\d+)\)[^\x00]{0,1500}", dados)
    if m:
        texto = _texto(m.group(0))
        crf = re.search(r"\bcrf=([\d.]+)", texto)
        achados.append("x265%s" % (" (CRF %s)" % crf.group(1).rstrip("0").rstrip(".") if crf else ""))
    for padrao, nome in ((rb"XviD(\d{4})", "XviD"), (rb"DivX(\d{3,4})(?:Build\d+)?", "DivX"),
                         (rb"FFmpeg|Lavc(\d+\.\d+\.\d+)", "FFmpeg/libavcodec"), (rb"HandBrake", "HandBrake"),
                         (rb"VirtualDubMod", "VirtualDubMod"), (rb"VirtualDub", "VirtualDub"),
                         (rb"MEncoder", "MEncoder"), (rb"[Tt]opaz|Video AI|VEAI|TVAI", "Topaz Video AI"),
                         (rb"Real-?ESRGAN|waifu2x|Video2X", _t("upscaler por IA")), (rb"Avidemux", "Avidemux"),
                         (rb"Nero ?Recode|NeroDigital", "Nero Recode"), (rb"TMPGEnc", "TMPGEnc"),
                         (rb"Format Factory|FormatFactory", "Format Factory"), (rb"Adobe Premiere", "Adobe Premiere"),
                         (rb"Google|YouTube|yt-dlp|youtube", "YouTube")):
        m = re.search(padrao, dados)
        if m and nome not in achados:
            if nome == "DivX" and any(a.startswith("XviD") for a in achados):
                continue          # o XviD grava "DivX503" no fluxo por compatibilidade: nao e DivX
            if nome == "VirtualDub" and "VirtualDubMod" in achados:
                continue
            if nome == "XviD" and m.groups() and m.group(1):
                achados.append("XviD (build %s)" % m.group(1).decode())
            elif nome not in [a.split(" (")[0] for a in achados]:
                achados.append(nome)
    for k, v in (tags or {}).items():
        kl = str(k).lower()
        if kl in ("encoder", "software", "encoded_by", "comment", "writing_application", "writing_library",
                  "handler_name", "purl", "title", "description"):
            t = str(v)
            if re.search(r"topaz|video ai|veai|tvai|esrgan|waifu2x|video2x|upscal|enhanced|remaster|4k|ai\b",
                         t, re.I):
                rot = _t("etiqueta %s: %s") % (k, t[:80])
                if rot not in achados:
                    achados.append(rot)
            elif kl in ("encoder", "software", "writing_application") and t and len(achados) < 8:
                rot = t[:60]
                if rot not in achados and not any(rot.lower().startswith(a.lower().split(" ")[0]) for a in achados):
                    achados.append(rot)
    return achados


def sondar(ferr, caminho, titulo=None, cancelar=None):
    """Abre uma fonte: arquivo de video ou DVD (pasta VIDEO_TS, pasta do disco, IFO ou VOB de titulo)."""
    caminho = os.path.abspath(caminho)
    if not os.path.exists(caminho):
        raise ErroQualidade(_t("Não achei: %s") % caminho)
    if os.path.isdir(caminho):
        if dvd.eh_dvd(caminho):
            return _sondar_dvd(ferr, caminho, titulo, cancelar)
        raise ErroQualidade(_t("A pasta não é um DVD (não tem VIDEO_TS com os IFO):\n%s") % caminho)
    nome = os.path.basename(caminho).upper()
    if (nome.endswith((".IFO", ".BUP")) or re.match(r"^VTS_\d\d_[1-9]\.VOB$", nome)) and dvd.eh_dvd(caminho):
        return _sondar_dvd(ferr, caminho, titulo, cancelar)
    return _sondar_arquivo(ferr, caminho, cancelar)


def _sondar_arquivo(ferr, caminho, cancelar=None):
    j = _ffprobe_json(ferr, [], caminho, cancelar)
    fmt = j.get("format", {}) or {}
    st = os.stat(caminho)
    tags = {str(k): str(v) for k, v in (fmt.get("tags") or {}).items()}
    for s in j.get("streams", []) or []:
        for k, v in (s.get("tags") or {}).items():
            tags.setdefault("%s" % k, str(v))
    inicio = _flt(fmt.get("start_time")) or 0.0
    f = Fonte(caminho=caminho, nome=os.path.basename(caminho), formato=fmt.get("format_name", "") or "",
              nome_formato=fmt.get("format_long_name", "") or "", duracao=_flt(fmt.get("duration")) or 0.0,
              tamanho=st.st_size, mtime=st.st_mtime, video=_video_do_json(j), audios=_audios_do_json(j),
              legendas=sum(1 for s in j.get("streams", []) if s.get("codec_type") == "subtitle"), tags=tags,
              inicio_arquivo=inicio, bitrate_total=int(_flt(fmt.get("bit_rate")) or 0))
    if f.video is None:
        raise ErroQualidade(_t("Este arquivo não tem vídeo (só som?):\n%s") % caminho)
    for c in j.get("chapters", []) or []:
        ini, fim = _flt(c.get("start_time")), _flt(c.get("end_time"))
        if ini is not None and fim is not None and fim > ini:
            f.capitulos.append((max(0.0, ini - inicio), fim - inicio, ((c.get("tags") or {}).get("title") or "")))
    if not f.duracao:
        f.duracao = max([_flt(s.get("duration")) or 0 for s in j.get("streams", [])] or [0.0])
    f.pedacos = [Pedaco(t0=0.0, t1=max(f.duracao, 0.04), url=caminho, entrada=[], inicio_pts=inicio,
                        mapa="0:%d" % f.video.idx)]
    f.assinaturas = assinaturas_do_arquivo(caminho, tags)
    return f


def _sondar_dvd(ferr, caminho, titulo=None, cancelar=None):
    try:
        titulos = dvd.ler_titulos(caminho)
    except dvd.ErroDVD as e:
        raise ErroQualidade(str(e))
    if titulo is None:
        t = dvd.titulo_principal(titulos)
    else:
        t = next((x for x in titulos if x.numero == int(titulo)), None)
        if t is None:
            raise ErroQualidade(_t("O DVD não tem o título %s.") % titulo)
    pedacos = []
    for t0, t1, faixas in t.pedacos():
        partes = []
        for s0, s1 in faixas:
            partes += t.faixas_bytes(s0, s1)
        pedacos.append(Pedaco(t0=t0, t1=t1, url=dvd.url_subfile(partes), entrada=list(dvd.PROTOCOLOS),
                              mapa="0:v:0"))
    # sondar o 1º pedaco (pelo video e pelo audio) e o start_time de cada um
    p0 = pedacos[0]
    j = _ffprobe_json(ferr, p0.entrada, p0.url, cancelar, ["-probesize", "20M", "-analyzeduration", "20M"])
    video = _video_do_json(j)
    if video is None:
        raise ErroQualidade(_t("Não achei o vídeo do título %d do DVD.") % t.numero)
    for p in pedacos:
        if p is p0:
            p.inicio_pts = _flt((j.get("format") or {}).get("start_time")) or 0.0
        else:
            jj = _ffprobe_json(ferr, p.entrada, p.url, cancelar)
            p.inicio_pts = _flt((jj.get("format") or {}).get("start_time")) or 0.0
    pasta = t.pasta
    disco = os.path.dirname(pasta) if os.path.basename(pasta).upper() == "VIDEO_TS" else pasta
    st_ifo = 0.0
    for nome in os.listdir(pasta):
        if nome.upper().startswith("VTS_%02d_" % t.vts):
            try:
                st_ifo = max(st_ifo, os.path.getmtime(os.path.join(pasta, nome)))
            except OSError:
                pass
    f = Fonte(caminho=pasta, nome=_t("%s (DVD, título %d)") % (os.path.basename(disco) or disco, t.numero),
              tipo="dvd", formato="dvd", nome_formato="DVD-Video (VIDEO_TS)", duracao=t.duracao,
              tamanho=t.tamanho_bytes(), mtime=st_ifo, video=video, audios=_audios_do_json(j),
              legendas=sum(1 for s in j.get("streams", []) if s.get("codec_type") == "subtitle"),
              capitulos=[(c.inicio, c.fim, _t("Capítulo %d") % c.n) for c in t.capitulos], pedacos=pedacos,
              dvd_titulo=t, dvd_titulos=titulos, assinaturas=["DVD-Video %s %s" % (t.padrao, t.aspecto)])
    f.bitrate_total = int(f.tamanho * 8 / max(1.0, f.duracao))
    return f


# ----------------------------------------------------------------- leitura de quadros
BYTES_POR_PIXEL = {"gray": 1, "gray16le": 2, "rgb24": 3, "yuv420p": 1.5, "yuv444p": 3}


def cadeia(crop=None, escala=None, flags="area", deint=False, extra_antes=None, extra_depois=None, fmt=None):
    """Filtro de video: [desentrelacar] -> [corte da area util] -> [escala] -> [formato]."""
    partes = []
    if extra_antes:
        partes.append(extra_antes)
    if deint:
        partes.append("bwdif=mode=send_frame:parity=auto:deint=all")
    if crop:
        x, y, w, h = [int(v) for v in crop]
        partes.append("crop=%d:%d:%d:%d" % (w, h, x, y))
    if escala:
        partes.append("scale=%d:%d:flags=%s" % (int(escala[0]), int(escala[1]), flags))
    if extra_depois:
        partes.append(extra_depois)
    if fmt:
        partes.append("format=%s" % fmt)
    return ",".join(partes)


def _tamanho_quadro(w, h, pix):
    if pix == "yuv420p":
        return w * h + 2 * ((w + 1) // 2) * ((h + 1) // 2)
    return int(w * h * BYTES_POR_PIXEL[pix])


def _separar(dados, w, h, pix):
    tq = _tamanho_quadro(w, h, pix)
    n = len(dados) // tq
    if n == 0:
        return None
    a = np.frombuffer(dados[:n * tq], dtype=np.uint8)
    if pix == "gray":
        return a.reshape(n, h, w)
    if pix == "gray16le":
        return a.view("<u2").reshape(n, h, w)
    if pix == "rgb24":
        return a.reshape(n, h, w, 3)
    if pix == "yuv444p":
        return a.reshape(n, 3, h, w)
    return a.reshape(n, tq)          # yuv420p: o chamador separa (Y = primeiros w*h bytes)


RE_SHOWINFO = re.compile(r"\bn:\s*(\d+)\s+pts:\s*(-?\d+|NOPTS)\s+pts_time:\s*(-?[\d.]+|NOPTS|nan)")


FORMATOS_COM_INDICE = ("matroska", "webm", "mov", "mp4", "m4a", "3gp", "mj2")


def ler_quadros(ferr, fonte, t, n=1, vf="", tamanho=None, pix="gray", cancelar=None, tempos=True,
                so_chaves=False, limite_s=None):
    """
    Le `n` quadros a partir do tempo t da fonte. `tamanho` (w, h) = tamanho de SAIDA (depois do vf); sem ele, o
    tamanho codificado. Devolve (array, [tempos na fonte]) — tempos None se tempos=False.

    Busca segura: em arquivos sem indice (VOB/MPG, TS, AVI, DVD) o FFmpeg as vezes cai DEPOIS do ponto pedido
    (a busca do MPEG-PS e por bytes). Por isso a leitura comeca um pouco antes, os quadros de antes de t sao
    descartados pelo horario de cada um, e se ainda assim o 1º quadro vier tarde, tenta de novo de mais longe.
    """
    if tamanho is None:
        tamanho = (fonte.video.largura, fonte.video.altura)
    if limite_s is None and not n:
        raise ValueError("ler_quadros: diga n ou limite_s")
    indexado = any(x in (fonte.formato or "") for x in FORMATOS_COM_INDICE) and fonte.tipo == "arquivo"
    meio = 0.5 / max(1.0, fonte.video.fps_f)
    margens = (0.0, 2.0, 6.0) if indexado else (1.0, 3.0, 8.0)
    ultimo = None
    for margem in margens:
        t_ini = max(0.0, t - margem)
        extra = int(math.ceil((t - t_ini) * fonte.video.fps_f * 1.25)) + 2 if t > t_ini else 0
        q, ts = _ler_quadros_uma_vez(ferr, fonte, t_ini, (n + extra) if n else 0, vf, tamanho, pix, cancelar,
                                     so_chaves, (limite_s + (t - t_ini)) if limite_s else None)
        if q is None:
            ultimo = (None, [])
            continue
        if t_ini >= t - 1e-6 and margem == 0.0:
            out = (q[:n] if n else q, ts[:n] if n else ts)
            return out if tempos else (out[0], None)
        sel = [i for i, x in enumerate(ts) if x >= t - meio]
        if sel and (ts[sel[0]] <= t + meio + 1e-6 or t_ini <= 1e-6):
            i0 = sel[0]
            fim = (i0 + n) if n else len(q)
            out = (q[i0:fim], ts[i0:fim])
            return out if tempos else (out[0], None)
        ultimo = (q[sel[0]:] if sel else q[-1:], [ts[i] for i in sel] if sel else ts[-1:])
    if ultimo is None or ultimo[0] is None:
        return None, []
    return (ultimo[0][:n] if n else ultimo[0], ultimo[1][:n] if n else ultimo[1]) if tempos else \
        (ultimo[0][:n] if n else ultimo[0], None)


def _ler_quadros_uma_vez(ferr, fonte, t, n, vf, tamanho, pix, cancelar, so_chaves, limite_s):
    w, h = int(tamanho[0]), int(tamanho[1])
    ped, tl = fonte.pedaco_em(t)
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-v", "info"]
    cmd += list(ped.entrada)
    if so_chaves:
        cmd += ["-skip_frame", "nokey"]
    if tl > 0.0005:
        cmd += ["-ss", "%.6f" % tl]
    if limite_s:
        cmd += ["-t", "%.3f" % limite_s]
    cmd += ["-noautorotate", "-copyts", "-i", ped.url, "-map", ped.mapa, "-an", "-sn", "-dn"]
    filtro = (vf + "," if vf else "") + "showinfo"
    cmd += ["-vf", filtro]
    if n:
        cmd += ["-frames:v", str(int(n))]
    cmd += args_passthrough(ferr) + ["-pix_fmt", pix, "-f", "rawvideo", "pipe:1"]
    pts = []

    def linha(txt):
        if "showinfo" in txt and "pts_time:" in txt:
            m = RE_SHOWINFO.search(txt)
            if m:
                try:
                    pts.append(float(m.group(3)))
                except ValueError:
                    pts.append(float("nan"))
    rc, dados, err = rodar(cmd, cancelar, linha)
    quadros = _separar(dados, w, h, pix)
    if quadros is None:
        if rc != 0:
            raise ErroQualidade(_t("O FFmpeg não conseguiu ler os quadros de %s em %s:\n%s")
                                % (fonte.nome, fmt_tempo(t), _ultimas_linhas(err)))
        return None, []
    ts = [ped.t0 + (p - ped.inicio_pts) for p in pts[:len(quadros)]]
    while len(ts) < len(quadros):               # (nao deve acontecer) completa pela taxa de quadros
        ts.append((ts[-1] if ts else t) + 1.0 / fonte.video.fps_f)
    return quadros, ts


def _ultimas_linhas(err, n=6):
    linhas = [l for l in (err or "").strip().splitlines() if l.strip() and "showinfo" not in l]
    return "\n".join(linhas[-n:])


def amostrar(ferr, fonte, t0, t1, intervalo, vf="", tamanho=None, pix="gray", so_chaves=False, cancelar=None,
             ao_progresso=None, max_quadros=None):
    """
    Le quadros de t0 a t1 da fonte, um a cada `intervalo` segundos (os quadros de verdade, sem duplicar: filtro
    select), passando por todos os pedacos (DVD). Devolve (array, tempos). Le em fluxo (nao guarda o video todo).
    """
    if tamanho is None:
        tamanho = (fonte.video.largura, fonte.video.altura)
    w, h = int(tamanho[0]), int(tamanho[1])
    tq = _tamanho_quadro(w, h, pix)
    blocos, tempos_todos = [], []
    total = max(1e-6, t1 - t0)
    for ped in fonte.pedacos:
        a, b = max(t0, ped.t0), min(t1, ped.t1)
        if b - a < 1e-3:
            continue
        tl = a - ped.t0
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-nostats", "-v", "info"] + list(ped.entrada)
        if so_chaves:
            cmd += ["-skip_frame", "nokey"]
        if tl > 0.0005:
            cmd += ["-ss", "%.6f" % tl]
        cmd += ["-t", "%.6f" % (b - a), "-noautorotate", "-copyts", "-i", ped.url, "-map", ped.mapa,
                "-an", "-sn", "-dn"]
        # um quadro por "casa" da grade de `intervalo` s (o 1º quadro que cai em cada casa): espacamento medio
        # exato, sem duplicar nem inventar quadros
        sel = ("select='isnan(prev_selected_t)+gt(floor((t+0.001)/%.6f),floor((prev_selected_t+0.001)/%.6f))'"
               % (intervalo, intervalo))
        filtro = ",".join(x for x in (sel if intervalo > 0 else "", vf, "showinfo") if x)
        cmd += ["-vf", filtro] + args_passthrough(ferr) + ["-pix_fmt", pix, "-f", "rawvideo", "pipe:1"]
        pts = []
        sobra = [b""]
        quadros = []

        def linha(txt, pts=pts):
            if "showinfo" in txt and "pts_time:" in txt:
                m = RE_SHOWINFO.search(txt)
                if m:
                    try:
                        pts.append(float(m.group(3)))
                    except ValueError:
                        pts.append(float("nan"))

        def ler(dados, quadros=quadros, ped=ped, a=a):
            buf = sobra[0] + dados
            n = len(buf) // tq
            if n:
                quadros.append(np.frombuffer(buf[:n * tq], dtype=np.uint8).copy())
            sobra[0] = buf[n * tq:]
            if ao_progresso and pts:
                p = pts[-1]
                if p == p:
                    ao_progresso(min(1.0, max(0.0, (ped.t0 + p - ped.inicio_pts - t0) / total)))
        rc, err = executar(cmd, ler, cancelar, linha)
        if quadros:
            arr = np.concatenate(quadros)
            nq = len(arr) // tq
            arr = _separar(arr.tobytes(), w, h, pix)
            ts = [ped.t0 + (p - ped.inicio_pts) for p in pts[:nq]]
            while len(ts) < nq:
                ts.append((ts[-1] if ts else a) + max(intervalo, 1.0 / fonte.video.fps_f))
            blocos.append(arr)
            tempos_todos += ts
        elif rc != 0:
            raise ErroQualidade(_t("O FFmpeg não conseguiu ler %s:\n%s") % (fonte.nome, _ultimas_linhas(err)))
        if max_quadros and sum(len(x) for x in blocos) >= max_quadros:
            break
    if not blocos:
        return None, []
    return np.concatenate(blocos), tempos_todos


# ----------------------------------------------------------------- pacotes (bitrate do trecho)
def pacotes_video(ferr, fonte, t0, t1, cancelar=None):
    """
    Lista de pacotes de video de t0 a t1: bitrate medio do video no trecho, quadros-chave e GOP medio.
    (O bitrate do trecho e o que importa: num DVD de compilacao cada clipe tem o seu.)
    """
    tamanhos, chaves, n = 0, [], 0
    t_min, t_max = None, None
    for ped in fonte.pedacos:
        a, b = max(t0, ped.t0), min(t1, ped.t1)
        if b - a < 1e-3:
            continue
        ia = ped.inicio_pts + (a - ped.t0)
        ib = ped.inicio_pts + (b - ped.t0)
        sel = "v:0" if ped.mapa == "0:v:0" else ped.mapa.split(":")[1]
        cmd = [ferr.ffprobe, "-v", "error"] + list(ped.entrada) + [
            "-select_streams", sel, "-read_intervals", "%.3f%%%.3f" % (ia, ib),
            "-show_entries", "packet=pts_time,dts_time,size,flags", "-of", "compact=p=0", ped.url]
        rc, out, err = rodar(cmd, cancelar)
        for l in _texto(out).splitlines():
            campos = dict(kv.split("=", 1) for kv in l.split("|") if "=" in kv)
            tt = _flt(campos.get("pts_time"))
            if tt is None:
                tt = _flt(campos.get("dts_time"))
            if tt is not None and not (ia - 0.5 <= tt <= ib + 0.5):
                continue
            sz = int(_flt(campos.get("size")) or 0)
            tamanhos += sz
            n += 1
            if tt is not None:
                tf = ped.t0 + tt - ped.inicio_pts
                t_min = tf if t_min is None else min(t_min, tf)
                t_max = tf if t_max is None else max(t_max, tf)
                if "K" in (campos.get("flags") or ""):
                    chaves.append(tf)
    dur = max(1e-3, (t1 - t0))
    chaves.sort()
    gop = float(np.median(np.diff(chaves))) if len(chaves) >= 3 else None
    return {"bytes": tamanhos, "pacotes": n, "bitrate": tamanhos * 8.0 / dur, "chaves": chaves, "gop": gop}


# ----------------------------------------------------------------- area util (bordas pretas)
def _grade_tempos(t0, t1, n, margem=0.04):
    d = t1 - t0
    if d <= 0:
        return [t0]
    a, b = t0 + d * margem, t1 - d * margem
    if n <= 1:
        return [(a + b) / 2]
    return [a + (b - a) * (i + 0.5) / n for i in range(n)]


def area_ativa_de_quadros(quadros, limitada=True):
    """
    Bordas pretas pela UNIAO do que aparece em varios quadros (uma cena escura nao conta como borda; uma faixa
    que fica preta em todos os quadros conta). Devolve (x0, y0, x1, y1) com x1/y1 exclusivos.
    """
    q = np.asarray(quadros, dtype=np.float32)
    n, h, w = q.shape
    base = 16.0 if limitada else 0.0
    lim = base + 20.0
    # por quadro: percentil alto de cada linha/coluna (ignora um ou outro pixel de ruido)
    linhas = np.percentile(q, 97, axis=2) > lim            # (n, h)
    colunas = np.percentile(q, 97, axis=1) > lim           # (n, w)
    min_q = max(1, int(np.ceil(n * 0.04)))
    lin = linhas.sum(axis=0) >= min_q
    col = colunas.sum(axis=0) >= min_q
    if not lin.any() or not col.any():
        return (0, 0, w, h)
    ys = np.nonzero(lin)[0]
    xs = np.nonzero(col)[0]
    return (int(xs[0]), int(ys[0]), int(xs[-1]) + 1, int(ys[-1]) + 1)


def area_ativa(ferr, fonte, t0, t1, n=20, cancelar=None):
    """Area util (sem barras pretas) em pixels codificados: (x0, y0, x1, y1)."""
    v = fonte.video
    w, h = v.largura, v.altura
    escala = None
    if h > 1100:                     # 4K: a deteccao num quadro reduzido a metade basta (precisao de 2 px)
        escala = (w // 2, h // 2)
    lista = []
    for t in _grade_tempos(t0, t1, n, 0.03):
        q, _ = ler_quadros(ferr, fonte, t, 1, vf=cadeia(escala=escala, flags="area"), tamanho=escala or (w, h),
                           cancelar=cancelar, tempos=False)
        if q is not None and len(q):
            lista.append(q[0])
    if not lista:
        return (0, 0, w, h)
    # (a saida "gray" do FFmpeg ja vem em faixa cheia: o preto 16 da faixa limitada vira 0)
    x0, y0, x1, y1 = area_ativa_de_quadros(np.stack(lista), limitada=False)
    if escala:
        x0, y0, x1, y1 = x0 * 2, y0 * 2, min(w, x1 * 2), min(h, y1 * 2)
    return (x0, y0, x1, y1)


# ----------------------------------------------------------------- cache
def chave_cache(*partes):
    return hashlib.sha1("|".join(str(p) for p in partes).encode("utf-8")).hexdigest()[:24]


def cache_ler(nome):
    p = CACHE_DIR / (nome + ".npz")
    if not p.is_file():
        return None
    try:
        with np.load(p, allow_pickle=False) as z:
            return {k: z[k] for k in z.files}
    except Exception:
        return None


def cache_gravar(nome, **arrays):
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        tmp = CACHE_DIR / (nome + ".tmp.npz")
        np.savez_compressed(tmp, **arrays)
        os.replace(tmp, CACHE_DIR / (nome + ".npz"))
    except OSError:
        pass


def limpar_cache():
    n = 0
    if CACHE_DIR.is_dir():
        for p in CACHE_DIR.glob("*.npz"):
            try:
                p.unlink()
                n += 1
            except OSError:
                pass
    return n


# ----------------------------------------------------------------- configuracao
class Config:
    """~/.eternalquality/config.json (pesos, pastas, opcoes)."""
    PADRAO = {"ffmpeg": "", "ffprobe": "", "pastas_busca": [], "pasta_saida": "", "pesos": {},
              "momentos": 16, "altura_max": 1080, "ultima_pasta": "", "eternaldub": ""}

    def __init__(self, arquivo=None):
        self.arquivo = Path(arquivo) if arquivo else PASTA_DADOS / "config.json"
        self.dados = dict(self.PADRAO)
        try:
            with open(self.arquivo, "r", encoding="utf-8") as f:
                self.dados.update(json.load(f) or {})
        except (OSError, ValueError):
            pass

    def get(self, k, padrao=None):
        v = self.dados.get(k)
        return padrao if v is None else v

    def set(self, k, v):
        self.dados[k] = v
        self.salvar()

    def salvar(self):
        try:
            self.arquivo.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.arquivo.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.dados, f, ensure_ascii=False, indent=1)
            os.replace(tmp, self.arquivo)
        except OSError:
            pass

    def ferramentas(self):
        return achar_ferramentas({"ffmpeg": self.get("ffmpeg", ""), "ffprobe": self.get("ffprobe", "")})


# ----------------------------------------------------------------- achar fontes pelo nome
def procurar_fontes(pastas, termo, cancelar=None, ao_achar=None, limite=400):
    """
    Procura arquivos de video (e DVDs) cujo NOME (ou o nome da pasta) tenha todas as palavras do termo, sem ligar
    para acentos, pontuacao e maiusculas ('sun always shines tv' acha 'The Sun Always Shines On T.V..VOB' e
    '03 The sun always shines on TV 1985.avi'). DVDs (VIDEO_TS) entram sempre que o nome da pasta casar ou se
    pedir (o conteudo de um DVD nao tem nome: use 'Localizar' para achar o clipe dentro dele).
    """
    ps = [p for p in palavras(termo) if p not in ("the", "a", "o", "de", "do", "da", "on", "of", "e", "and")]
    chave_p = [chave_texto(p) for p in ps]
    achados = []
    if not chave_p:
        return achados
    for raiz in pastas:
        for dirpath, dirnames, arquivos in os.walk(raiz):
            if cancelar is not None and cancelar.is_set():
                raise Cancelado()
            dirnames[:] = [d for d in dirnames if not d.startswith(("$", ".")) and
                           d.upper() not in ("SYSTEM VOLUME INFORMATION",)]
            if os.path.basename(dirpath).upper() == "VIDEO_TS":
                ch = chave_texto(os.path.dirname(dirpath))
                if all(c in ch for c in chave_p):
                    item = {"caminho": dirpath, "tipo": "dvd", "nome": os.path.basename(os.path.dirname(dirpath))}
                    achados.append(item)
                    if ao_achar:
                        ao_achar(item)
                continue
            for a in arquivos:
                if not a.lower().endswith(EXT_VIDEO):
                    continue
                ch = chave_texto(os.path.join(os.path.basename(dirpath), a))
                if all(c in ch for c in chave_p):
                    c = os.path.join(dirpath, a)
                    try:
                        tam = os.path.getsize(c)
                    except OSError:
                        tam = 0
                    item = {"caminho": c, "tipo": "arquivo", "nome": a, "tamanho": tam}
                    achados.append(item)
                    if ao_achar:
                        ao_achar(item)
                    if len(achados) >= limite:
                        return achados
    return achados
