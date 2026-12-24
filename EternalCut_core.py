# SPDX-License-Identifier: MIT
# EternalCut - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalCut_core.py - nucleo do EternalCut (tudo que NAO e interface grafica).

O EternalCut salva um TRECHO de um filme (MKV) sem perder nada: os pacotes de video, audio e legenda saem do arquivo
original byte a byte, so com o horario deslocado (o mesmo deslocamento em todas as faixas). Nada e recodificado.

Como o corte funciona (e por que ele e exato)
---------------------------------------------
Sem recodificar, o video so pode comecar num QUADRO-CHAVE (um quadro completo; os outros so guardam diferencas).
Por isso o EternalCut nao "chuta": ele le a lista de pacotes em volta do trecho (ffprobe) e calcula, pacote por
pacote, o que precisa entrar:

  * VIDEO: comeca no quadro-chave anterior ao inicio marcado (padrao: nada do trecho se perde) ou no seguinte (se
    a pessoa preferir cortar ali). Num "GOP aberto" os quadros B que vem logo depois do quadro-chave dependem de
    um quadro que ficou de fora e sairiam estragados: eles sao tirados (sao de antes do quadro-chave, nao fazem
    falta). No fim, os ultimos quadros B dependem de um quadro P que vem DEPOIS deles: entram todos os pacotes
    necessarios, ate a imagem ficar continua (sem pular nenhum quadro). O resultado sempre decodifica inteiro.
  * AUDIO: entram todos os pacotes que tocam durante a imagem do trecho, mais UM pacote antes (o decodificador
    precisa do pacote anterior para o primeiro som sair igual ao do filme). Se a faixa marcar dependencias entre
    pacotes (TrueHD), o comeco recua ate um pacote independente.
  * LEGENDAS: as falas que aparecem durante o trecho; uma fala de texto que ja estava na tela no comeco entra
    a partir do primeiro quadro (o texto e o mesmo, so o horario de entrada muda).
  * O horario zero do arquivo novo e o primeiro pacote que entrou; todos os pacotes de todas as faixas sao
    deslocados pelo MESMO valor (milissegundos inteiros: nada e arredondado). A sincronia fica identica a do filme.

O FFmpeg faz a copia (-c copy); quem escolhe os pacotes e o EternalCut, com filtros de pacote (bitstream filters)
que descartam o que esta fora das faixas de horario calculadas. Isso nao depende de como cada versao do FFmpeg
interpreta -ss/-to (o -ss so serve para pular direto perto do trecho).

Conferencia (depois de gravar)
------------------------------
  1. Cada pacote do arquivo novo e comparado com o do filme (MD5 do conteudo, tamanho e horario): tem de ser o
     mesmo pacote, com o mesmo deslocamento em todas as faixas. Se algo nao bater, o arquivo NAO e entregue.
  2. Os quadros do comeco e do fim sao decodificados nos dois arquivos e comparados (MD5 da imagem pronta): a
     imagem do trecho tem de ser identica a do filme naqueles pontos.

Formatos (1.1)
--------------
  * MKV ............ o corte sem perda acima (para guardar e para o EternalDub).
  * MP4 sem perda .. o mesmo corte por pacotes, gravado em MP4: o video e copiado byte a byte (H.264, HEVC ou AV1).
                     O audio AAC/MP3 tambem; outro audio (AC3, DTS, TrueHD, PCM...) vira AAC, cortado na amostra
                     exata do primeiro quadro (celular nenhum garante AC3/DTS). Conferido como o MKV (o video pacote
                     por pacote; o audio novo pela onda, contra o do filme).
  * MP4 celular .... para editar no celular: RECODIFICADO em H.264 + AAC, corte no QUADRO EXATO (nao precisa de
                     quadro-chave), HDR convertido para SDR, entrelacado desentrelacado, pixel quadrado, barras pretas
                     tiradas (opcional), faststart. Conferido: decodifica inteiro, conta os quadros, compara a imagem
                     do comeco e do fim com a do filme (nenhum quadro a mais ou a menos) e mede a sincronia do som.

Leitura rapida (1.1)
--------------------
  * O indice (Cues) do MKV e lido direto do arquivo (alguns KB): os quadros-chave do filme inteiro aparecem na hora,
    e a lista de pacotes do corte comeca no quadro-chave certo em vez de 30 s antes.
  * A onda e lida aos pedacos, primeiro onde a pessoa esta olhando, todas as faixas de audio numa passada so, e fica
    guardada aos pedacos (fechar e abrir de novo continua de onde parou).
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path

import numpy as np
from EternalQuality_idioma import VIRGULA, _t

VERSAO_NUCLEO = "1.6.1"

CRIAR_SEM_JANELA = 0x08000000 if sys.platform == "win32" else 0
PASTA_DADOS = Path.home() / ".eternalcut"
CACHE_DIR = PASTA_DADOS / "cache"

MARGEM_ANTES = (30.0, 120.0, 600.0, None)      # s lidos antes do inicio (None = desde o comeco do arquivo)
MARGEM_DEPOIS = (6.0, 30.0, 120.0, None)       # s lidos depois do fim (None = ate o fim do arquivo)

SR_ONDA = 8000           # a onda e lida em mono 8 kHz, so para desenhar
PASSO_ONDA = 80          # amostras por ponto da onda (10 ms)
PONTOS_POR_S = SR_ONDA / PASSO_ONDA
MAX_FAIXAS_ONDA = 8      # faixas de audio lidas juntas (numa passada so pelo arquivo)

# Leitura de audio pelos horarios do arquivo (do EternalFanEdit): o primeiro horario vira a amostra 0 e um buraco nos
# horarios vira silencio do mesmo tamanho, como no player. Ate 1,2 ms nao mexe (o Matroska arredonda os horarios ao
# milissegundo, e isso nao e buraco).
AF_HORARIOS = "aresample=async=1:min_hard_comp=0.0012:first_pts=0"

# Formatos de saida
FORMATOS = {"mkv": _t("MKV sem perda"), "mp4": _t("MP4 sem perda"), "celular": _t("MP4 para editar no celular")}
EXTENSAO = {"mkv": ".mkv", "mp4": ".mp4", "celular": ".mp4"}
MP4_VIDEO_COPIA = {"h264", "hevc", "av1"}          # video que o MP4 (e o celular) aceita copiado
MP4_AUDIO_COPIA = {"aac", "mp3"}                   # audio que qualquer celular toca: copiado; o resto vira AAC
AAC_KBPS = 256
CELULAR_CAIXAS = {"1080": (1920, 1080), "720": (1280, 720), "480": (854, 480), "original": None}

# Legendas de TEXTO: uma fala que ja estava na tela no comeco do trecho entra a partir do primeiro quadro.
LEGENDAS_TEXTO = {"subrip", "srt", "ass", "ssa", "webvtt", "mov_text", "text", "microdvd", "subviewer",
                  "subviewer1", "realtext", "sami", "stl", "pjs", "mpl2", "jacosub", "vplayer", "eia_608"}
# Audio sem dependencia entre pacotes (sem sobreposicao entre quadros): nao precisa do pacote anterior.
# PCM que o Matroska nao guarda como esta (o LPCM do DVD e do Blu-ray: big-endian, com cabecalho proprio). Vai como
# PCM comum little-endian: as mesmas amostras, bit a bit (ver pcm_para_mkv).
PCM_SEM_MKV = {"pcm_dvd", "pcm_bluray"}


def pcm_para_mkv(fluxo):
    """
    None se a faixa entra no MKV copiada como esta. Para o LPCM de DVD/Blu-ray: o PCM comum que guarda as MESMAS
    amostras sem perder nada (16 bits -> pcm_s16le; 20 ou 24 bits -> pcm_s24le). So muda a embalagem; cada pacote
    do disco vira um pacote no mesmo horario.
    """
    if fluxo is None or fluxo.tipo != "audio" or fluxo.codec not in PCM_SEM_MKV:
        return None
    if fluxo.amostra.startswith("s16") or 0 < fluxo.bits <= 16:
        return "pcm_s16le"
    return "pcm_s24le"


def md5_pacotes_pcm(ferr, caminho, idx, pcm, t0=None, dur=None, copyts=True, cancelar=None):
    """
    [(horario em s, MD5)] de cada pacote da faixa `idx` ja como `pcm` (pcm_s16le/pcm_s24le). Para o LPCM do disco
    ele e desembalado; para a faixa ja convertida (codec == pcm) os pacotes sao lidos como estao. Serve para conferir,
    pacote a pacote, que as amostras sao as mesmas.
    """
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error"] + (["-copyts"] if copyts else [])
    if t0 is not None and t0 > 0:
        cmd += ["-seek_timestamp", "1", "-noaccurate_seek", "-ss", _dec(t0)]
    if dur is not None:
        cmd += ["-t", _dec(dur)]
    cmd += ["-i", caminho, "-map", "0:%d" % idx, "-c:a", pcm, "-f", "framemd5", "pipe:1"]
    rc, saida, err = _rodar_texto(cmd, cancelar)
    if rc != 0:
        raise ErroConferencia(_t("Não consegui ler as amostras do áudio para conferir:\n%s") % err.strip()[-1500:])
    tb, out = Fraction(1, 1000), []
    for l in saida.splitlines():
        if l.startswith("#tb"):
            tb = Fraction(l.split(":", 1)[1].strip())
            continue
        if l.startswith("#") or not l.strip():
            continue
        c = [x.strip() for x in l.split(",")]
        try:
            out.append((int(c[2]) * tb, c[5]))
        except (ValueError, IndexError):
            continue
    return out


AUDIO_SEM_PREROLL = {"flac", "alac", "wavpack", "tta", "ape", "truehd", "mlp", "s302m"}
# Video em que todo quadro e completo (o corte e exato em qualquer quadro).
VIDEO_INTRA = {"ffv1", "huffyuv", "ffvhuff", "mjpeg", "prores", "dnxhd", "utvideo", "magicyuv", "rawvideo",
               "dvvideo", "v210", "v410", "r210", "jpeg2000", "cfhd", "png", "qtrle", "cllc", "lagarith",
               "mszh", "zlib", "yuv4", "ayuv", "y41p", "fraps", "hqx", "hap"}
# Marcas de faixa que passam do filme para o trecho, sem mudar nada (padrao, forcada, comentario...).
DISPOSICOES = ("default", "dub", "original", "comment", "lyrics", "karaoke", "forced", "hearing_impaired",
               "visual_impaired", "captions", "descriptions", "metadata", "dependent")
# Etiquetas de estatistica que outros programas gravam em cada faixa (bitrate, numero de quadros...):
# copiadas para um trecho elas mentiriam, entao sao apagadas (o FFmpeg grava a duracao certa sozinho).
_TAGS_ESTATISTICA = re.compile(r"^(BPS|NUMBER_OF_FRAMES|NUMBER_OF_BYTES|DURATION|_STATISTICS_[A-Z_]*)(-[a-z]{2,3})?$",
                               re.I)


class Cancelado(Exception):
    pass


class ErroCorte(RuntimeError):
    pass


class ErroConferencia(RuntimeError):
    def __init__(self, texto, arquivo=None):
        super().__init__(texto)
        self.arquivo = arquivo


class JanelaCurta(Exception):
    """A lista de pacotes lida nao alcancou o que o plano precisa (o quadro-chave esta mais longe)."""

    def __init__(self, antes=False, depois=False):
        super().__init__(_t("janela curta (%s)") % (_t("antes") if antes else _t("depois")))
        self.antes = antes
        self.depois = depois


# ----------------------------------------------------------------- FFmpeg
def pasta_do_programa():
    """Pasta onde o EternalCut esta: a do .exe (programa empacotado) ou a dos arquivos .py."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _candidatos_ffmpeg(nome):
    """
    Onde procurar o FFmpeg alem do PATH (a mesma ordem do EternalDub). Devolve (proprios, comuns):
      proprios: a pasta do proprio programa (ffmpeg.exe e ffprobe.exe ao lado do EternalCut.exe);
      comuns:   pastas onde o winget e outras instalacoes costumam deixa-lo no Windows.
    """
    exe = nome + (".exe" if sys.platform == "win32" else "")
    base = pasta_do_programa()
    proprios = [base / exe, base / "ffmpeg" / exe, base / "ffmpeg" / "bin" / exe, base / "bin" / exe]
    comuns = []
    if sys.platform == "win32":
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
    return [str(x) for x in proprios], [str(x) for x in comuns]


@dataclass
class Ferramentas:
    ffmpeg: str = "ffmpeg"
    ffprobe: str = "ffprobe"


def achar_ferramentas(salvas=None):
    """Caminho salvo nas opcoes > pasta do programa > PATH > pastas comuns do Windows."""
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


def versao_ffmpeg(f):
    """Texto curto com a versao do FFmpeg (ajuda a diagnosticar problemas)."""
    try:
        p = subprocess.run([f.ffmpeg, "-hide_banner", "-version"], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           stdin=subprocess.DEVNULL, creationflags=CRIAR_SEM_JANELA, timeout=20)
        linha = _texto(p.stdout).strip().splitlines()[0]
        return " ".join(linha.split()[:3])
    except Exception:
        return "ffmpeg (?)"


_RECURSOS = {}


def checar_recursos(f):
    """
    Confere se este FFmpeg tem o que o corte usa: o filtro de pacotes 'noise' com a opcao drop (FFmpeg 5.0 ou
    mais novo) e o 'setts'. Devolve uma lista de problemas (vazia = tudo certo).
    """
    chave = (f.ffmpeg, f.ffprobe)
    if chave in _RECURSOS:
        return list(_RECURSOS[chave])
    problemas = []
    if not ffmpeg_ok(f):
        problemas.append(_t("O FFmpeg não foi encontrado (ffmpeg e ffprobe)."))
    else:
        for bsf, opcao in (("noise", "drop"), ("setts", "pts")):
            try:
                p = subprocess.run([f.ffmpeg, "-hide_banner", "-h", "bsf=" + bsf], stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, creationflags=CRIAR_SEM_JANELA,
                                   timeout=20)
                saida = _texto(p.stdout) + _texto(p.stderr)
            except Exception as e:
                saida = str(e)
            if not re.search(r"^\s*-%s\b" % opcao, saida, re.M):
                problemas.append(_t("Este FFmpeg é antigo demais (falta o filtro '%s' com a opção '%s'). "
                                 "Instale o FFmpeg 6 ou mais novo.") % (bsf, opcao))
    _RECURSOS[chave] = problemas
    return list(problemas)


def _ajuda(f, tipo):
    try:
        p = subprocess.run([f.ffmpeg, "-hide_banner", "-h", tipo], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           stdin=subprocess.DEVNULL, creationflags=CRIAR_SEM_JANELA, timeout=20)
        return _texto(p.stdout) + _texto(p.stderr)
    except Exception as e:
        return str(e)


def tem_filtro(f, nome):
    """Este FFmpeg tem o filtro `nome`? (pergunta uma vez so)"""
    chave = (f.ffmpeg, _t("filtro"), nome)
    if chave not in _RECURSOS:
        _RECURSOS[chave] = bool(ffmpeg_ok(f)) and "unknown filter" not in _ajuda(f, "filter=" + nome).lower()
    return _RECURSOS[chave]


def tem_encoder(f, nome):
    chave = (f.ffmpeg, "encoder", nome)
    if chave not in _RECURSOS:
        aj = _ajuda(f, "encoder=" + nome).lower()
        _RECURSOS[chave] = bool(ffmpeg_ok(f)) and "unknown encoder" not in aj and nome in aj
    return _RECURSOS[chave]


def identidade_ffmpeg(f):
    """
    Qual FFmpeg e este (versao + arquivo). Entra na chave do cache da onda: versoes diferentes podem decodificar o
    comeco de uma faixa de um jeito diferente (atraso do codec), e uma onda guardada por outra versao nao serviria.
    """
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


# Aceleracao por placa de video (so para DECODIFICAR: as previas e o MP4 para celular). Os decodificadores H.264 e
# HEVC sao exatos (a imagem sai identica com ou sem a placa); se a placa falhar, o EternalCut tenta de novo sem ela.
_HW_RUIM = set()


def args_hwaccel(f, usar=True):
    if not usar or f.ffmpeg in _HW_RUIM:
        return []
    return ["-hwaccel", "auto"]


def hwaccel_falhou(f):
    _HW_RUIM.add(f.ffmpeg)


# ----------------------------------------------------------------- rodar programas
def matar(p):
    """
    Encerra o programa. No Windows encerra tambem os processos filhos: o ffmpeg.exe do Chocolatey (e de outras
    instalacoes) e um "atalho" que abre o FFmpeg de verdade como filho, e matar so o atalho deixaria o FFmpeg
    rodando (e segurando o arquivo).
    """
    if p.poll() is not None:
        return
    if sys.platform == "win32":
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


def executar(cmd, ao_ler=None, cancelar=None, bloco=1 << 16):
    """
    Roda um programa lendo a saida padrao em pedacos (ao_ler(bytes)). `cancelar` (Event) encerra o programa em
    ~0,2 s. Devolve (codigo_de_saida, texto_de_erro). Levanta Cancelado se foi cancelado.
    """
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL,
                             creationflags=CRIAR_SEM_JANELA)
    except FileNotFoundError:
        raise ErroCorte(_t("FFmpeg não encontrado (%s). Instale o FFmpeg ou indique o caminho em Opções.") % cmd[0])
    erros = []
    t_err = threading.Thread(target=lambda: erros.append(p.stderr.read()), daemon=True)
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
        t_err.join(5)
        t_vig.join(1)
        for f in (p.stdout, p.stderr):
            try:
                f.close()
            except Exception:
                pass
    if motivo["v"] == "cancelado":
        raise Cancelado()
    return rc, _texto(erros[0] if erros else b"")


def _rodar_texto(cmd, cancelar=None):
    partes = []
    rc, err = executar(cmd, partes.append, cancelar)
    return rc, _texto(b"".join(partes)), err


# ----------------------------------------------------------------- tempo
def frac(x):
    """Numero -> Fraction exata em segundos (floats sao arredondados ao microssegundo)."""
    if isinstance(x, Fraction):
        return x
    if isinstance(x, int):
        return Fraction(x)
    return Fraction(int(round(float(x) * 1_000_000)), 1_000_000)


def fmt_tempo(t, casas=3):
    """Segundos -> 'h:mm:ss.mmm' (sempre com a hora, para nao confundir minutos com horas)."""
    if t is None:
        return "-"
    sinal = "-" if t < 0 else ""
    q = 10 ** casas
    n = int(round(abs(float(t)) * q))
    seg, resto = divmod(n, q)
    h, seg = divmod(seg, 3600)
    m, s = divmod(seg, 60)
    return ("%s%d:%02d:%02d.%0*d" % (sinal, h, m, s, casas, resto)) if casas else "%s%d:%02d:%02d" % (sinal, h, m, s)


def fmt_duracao(t):
    """Duracao curta e legivel: '2 min 56,544 s', '850 ms'."""
    t = float(t)
    if abs(t) < 1:
        return "%d ms" % int(round(t * 1000))
    m, s = divmod(abs(t), 60)
    texto = ("%.3f s" % s).replace(".", VIRGULA)
    if m >= 1:
        h, m = divmod(int(m), 60)
        texto = ("%d h %d min " % (h, m) if h else "%d min " % m) + texto
    return ("-" if t < 0 else "") + texto


def ler_tempo(texto, fps=None):
    """
    Texto digitado -> Fraction (s). Aceita '1:02:03.456', '1:02:03,456', '62:03.5', '3723.456', '1h2m3.456s',
    '1h02', '45s', '850ms' e, se o fps for conhecido, codigo de tempo com quadros: '01:02:03:12' ou '01:02:03;12'.
    """
    t = (texto or "").strip().lower().replace(",", ".").replace(" ", "")
    if not t:
        raise ValueError(_t("Digite um tempo (por exemplo 1:02:03.456)."))
    m = re.fullmatch(r"(\d+):(\d{1,2}):(\d{1,2})[:;](\d{1,3})", t)
    if m:
        if not fps:
            raise ValueError(_t("Para usar quadros (hh:mm:ss:qq) o filme precisa estar aberto."))
        h, mi, s, q = (int(x) for x in m.groups())
        return Fraction(h * 3600 + mi * 60 + s) + Fraction(q) / Fraction(fps)
    m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)h)?(?:(\d+(?:\.\d+)?)m(?!s))?(?:(\d+(?:\.\d+)?)s)?(?:(\d+(?:\.\d+)?)ms)?", t)
    if m and any(m.groups()) and not re.fullmatch(r"[\d.]+", t):
        h, mi, s, ms = (frac(Fraction(x)) if x else Fraction(0) for x in m.groups())
        return h * 3600 + mi * 60 + s + ms / 1000
    m = re.fullmatch(r"(\d+)h(\d{1,2})", t)
    if m:
        return Fraction(int(m.group(1)) * 3600 + int(m.group(2)) * 60)
    partes = t.split(":")
    if 1 <= len(partes) <= 3 and all(re.fullmatch(r"\d+(\.\d+)?", p) for p in partes):
        total = Fraction(0)
        for p in partes:
            total = total * 60 + Fraction(p)
        return total
    raise ValueError(_t("Não entendi o tempo \"%s\". Use por exemplo 1:02:03.456") % texto)


def _dec(x, casas=6):
    """Fraction/float -> texto decimal para o FFmpeg."""
    v = "%.*f" % (casas, float(x))
    if "." in v:
        v = v.rstrip("0").rstrip(".")
    return v if v not in ("-0", "") else "0"


# ----------------------------------------------------------------- arquivos e faixas
def _flt(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _razao(texto):
    """'24000/1001' ou '4:3' -> Fraction (None se vazio, zero ou invalido)."""
    try:
        if not texto or texto in ("0/0", "0:1", "N/A"):
            return None
        r = Fraction(str(texto).replace(":", "/"))
        return r if r > 0 else None
    except (ValueError, ZeroDivisionError):
        return None


def _segundos_tag(texto):
    """'01:02:03.456000000' -> 3723.456"""
    m = re.match(r"^\s*(\d+):(\d+):(\d+(?:\.\d+)?)\s*$", texto or "")
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


@dataclass
class Fluxo:
    idx: int                    # indice do fluxo no arquivo
    tipo: str                   # video / audio / subtitle / attachment / data
    codec: str = ""
    tb: Fraction = Fraction(1, 1000)
    inicio: float = None
    duracao: float = None
    idioma: str = ""
    titulo: str = ""
    disposicao: dict = field(default_factory=dict)
    tags: dict = field(default_factory=dict)
    largura: int = 0
    altura: int = 0
    fps: Fraction = None
    dar: float = 0.0            # proporcao da tela (largura/altura ja com o pixel nao quadrado)
    entrelacado: bool = False
    canais: int = 0
    taxa: int = 0
    perfil: str = ""
    nome_anexo: str = ""
    pos: int = 0                # posicao dentro do proprio tipo (0 = primeira faixa de audio...)
    id_trilha: int = None       # numero da trilha no MKV (liga a faixa ao indice Cues)
    cues: object = None         # legendas: horarios (s) das falas pelo indice do MKV (None = sem indice)
    cues_dur: object = None     # e quanto tempo cada uma fica na tela (NaN = nao informado)
    sar: Fraction = None        # proporcao do pixel (None = quadrado)
    ordem_campos: str = ""
    pix_fmt: str = ""
    cor_matriz: str = ""
    cor_primarias: str = ""
    cor_transferencia: str = ""
    cor_faixa: str = ""
    fps_real: Fraction = None   # r_frame_rate (o avg_frame_rate pode sair torto num trecho com buraco)
    amostra: str = ""           # audio: formato das amostras decodificadas (s16, s32, fltp...)
    bits: int = 0               # audio: bits de verdade por amostra (bits_per_raw_sample; 0 = nao informado)

    def hdr(self):
        """PQ (HDR10, Dolby Vision com base HDR10) ou HLG."""
        return self.cor_transferencia in ("smpte2084", "arib-std-b67")

    def capa(self):
        """Imagem fixa embutida (capa): nao faz parte do filme."""
        return self.tipo == "video" and bool(self.disposicao.get("attached_pic"))

    def intra(self):
        return self.codec in VIDEO_INTRA

    def legenda_texto(self):
        return self.codec in LEGENDAS_TEXTO

    def rotulo(self):
        nomes = {"video": _t("Vídeo"), "audio": _t("Áudio"), "subtitle": _t("Legenda"), "attachment": _t("Anexo"), "data": _t("Dados")}
        partes = ["%s %d" % (nomes.get(self.tipo, self.tipo), self.pos + 1), self.codec]
        if self.tipo == "video" and self.largura:
            partes.append("%dx%d" % (self.largura, self.altura))
            if self.fps:
                partes.append(("%.3f fps" % float(self.fps)).replace(".", VIRGULA))
            if self.entrelacado:
                partes.append(_t("entrelaçado"))
        if self.canais:
            partes.append(_t("%d canais") % self.canais)
        if self.idioma and self.idioma != "und":
            partes.append(self.idioma)
        if self.titulo:
            partes.append(self.titulo)
        if self.nome_anexo:
            partes.append(self.nome_anexo)
        for k, nome in (("default", _t("padrão")), ("forced", _t("forçada")), ("comment", _t("comentário"))):
            if self.disposicao.get(k):
                partes.append(nome)
        return " · ".join(p for p in partes if p)


@dataclass
class Filme:
    caminho: str
    formato: str = ""
    duracao: float = 0.0
    inicio: float = 0.0
    tamanho: int = 0
    fluxos: list = field(default_factory=list)
    capitulos: list = field(default_factory=list)   # [(inicio_s, fim_s, titulo)]
    tags: dict = field(default_factory=dict)
    chaves: object = None       # horarios (s) dos quadros-chave do video pelo indice do MKV (Cues); None = sem indice
    # LPCM de DVD: de onde desembalar o som com o passo certo ((opcoes de entrada, url)); None = o proprio
    # arquivo. A peca de trabalho (bytes do meio do disco) usa o arquivo/celula original.
    origem_audio: tuple = None

    def bytes_por_s(self):
        return (self.tamanho / self.duracao) if self.duracao and self.tamanho else 1e6

    def do_tipo(self, tipo):
        return [f for f in self.fluxos if f.tipo == tipo]

    @property
    def video(self):
        """A faixa de video de verdade (a primeira que nao e capa)."""
        return next((f for f in self.fluxos if f.tipo == "video" and not f.capa()), None)

    @property
    def audios(self):
        return self.do_tipo("audio")

    @property
    def legendas(self):
        return self.do_tipo("subtitle")

    @property
    def anexos(self):
        return self.do_tipo("attachment")

    def fluxo(self, idx):
        return next((f for f in self.fluxos if f.idx == idx), None)

    def fim(self):
        return (self.inicio or 0.0) + (self.duracao or 0.0)


def sondar(caminho, ferr):
    """Le as faixas, os capitulos e as informacoes do arquivo (ffprobe)."""
    cmd = [ferr.ffprobe, "-v", "error", "-show_format", "-show_streams", "-show_chapters", "-of", "json", caminho]
    rc, saida, err = _rodar_texto(cmd)
    if rc != 0:
        raise ErroCorte(_t("Não consegui abrir o arquivo:\n%s\n%s") % (caminho, err.strip()))
    j = json.loads(saida or "{}")
    fmt = j.get("format", {}) or {}
    filme = Filme(caminho=caminho, formato=fmt.get("format_name", ""), duracao=_flt(fmt.get("duration")) or 0.0,
                  inicio=_flt(fmt.get("start_time")) or 0.0, tamanho=int(_flt(fmt.get("size")) or 0),
                  tags={str(k): str(v) for k, v in (fmt.get("tags") or {}).items()})
    contagem = {}
    for s in j.get("streams", []) or []:
        tipo = s.get("codec_type", "") or "data"
        tags = {str(k): str(v) for k, v in (s.get("tags") or {}).items()}
        tl = {k.lower(): v for k, v in tags.items()}
        pos = contagem.get(tipo, 0)
        contagem[tipo] = pos + 1
        disp = {k: int(v) for k, v in (s.get("disposition") or {}).items() if str(v).isdigit()}
        f = Fluxo(idx=int(s.get("index", 0)), tipo=tipo, codec=s.get("codec_name", "") or "",
                  tb=_razao(s.get("time_base")) or Fraction(1, 1000), inicio=_flt(s.get("start_time")),
                  duracao=_flt(s.get("duration")) or _segundos_tag(tl.get("duration")),
                  idioma=(tl.get("language") or "").lower(), titulo=tl.get("title", ""), disposicao=disp, tags=tags,
                  largura=int(s.get("width") or 0), altura=int(s.get("height") or 0),
                  canais=int(s.get("channels") or 0), taxa=int(_flt(s.get("sample_rate")) or 0),
                  perfil=s.get("profile", "") or "", nome_anexo=tl.get("filename", ""), pos=pos,
                  id_trilha=_id_trilha(s.get("id")))
        if tipo == "video":
            f.fps = _razao(s.get("avg_frame_rate")) or _razao(s.get("r_frame_rate"))
            if f.fps and f.fps > 1000:
                f.fps = _razao(s.get("r_frame_rate"))
            f.fps_real = _razao(s.get("r_frame_rate"))
            dar = _razao(s.get("display_aspect_ratio"))
            sar = _razao(s.get("sample_aspect_ratio"))
            f.sar = sar
            if dar:
                f.dar = float(dar)
            elif f.altura:
                f.dar = f.largura * float(sar or 1) / f.altura
            f.ordem_campos = s.get("field_order") or ""
            f.entrelacado = (s.get("field_order") or "progressive") not in ("progressive", "unknown", "")
            f.pix_fmt = s.get("pix_fmt", "") or ""
            f.cor_matriz = s.get("color_space", "") or ""
            f.cor_primarias = s.get("color_primaries", "") or ""
            f.cor_transferencia = s.get("color_transfer", "") or ""
            f.cor_faixa = s.get("color_range", "") or ""
        if tipo == "audio":
            f.amostra = s.get("sample_fmt", "") or ""
            try:
                f.bits = int(s.get("bits_per_raw_sample") or 0)
            except (TypeError, ValueError):
                f.bits = 0
        filme.fluxos.append(f)
    for c in j.get("chapters", []) or []:
        ini, fim = _flt(c.get("start_time")), _flt(c.get("end_time"))
        if ini is not None and fim is not None:
            filme.capitulos.append((ini, fim, ((c.get("tags") or {}).get("title") or "")))
    if not filme.duracao:
        filme.duracao = max([(f.inicio or 0) + (f.duracao or 0) for f in filme.fluxos] or [0.0])
    v = filme.video
    if v is not None and ("matroska" in filme.formato or "webm" in filme.formato):
        try:
            trilhas, duracoes = [], {}
            cues = ler_cues(caminho, trilhas=trilhas, duracoes=duracoes) or {}
            # o FFmpeg cria as faixas na ordem das trilhas: a n-esima faixa de video e a n-esima trilha de video
            # (capas embutidas sao anexos no MKV e vem depois de todas)
            for tipo_mkv, tipo in ((1, "video"), (0x11, "subtitle")):
                nums = [num for num, t in trilhas if t == tipo_mkv]
                faixas = [f for f in filme.fluxos if f.tipo == tipo and not f.capa()]
                if len(nums) == len(faixas):
                    for num, f in zip(nums, faixas):
                        if f.id_trilha is None:
                            f.id_trilha = num
            k = cues.get(v.id_trilha)
            if k is not None and len(k) >= 2 and k[0] <= (v.inicio or 0) + 1.0:
                filme.chaves = k
            for f in filme.legendas:
                if f.id_trilha in cues:
                    f.cues, f.cues_dur = cues[f.id_trilha], duracoes.get(f.id_trilha)
        except Exception:
            filme.chaves = None          # indice estranho: o EternalCut le os pacotes como na 1.0
    return filme


def _id_trilha(texto):
    try:
        return int(str(texto), 0) if texto not in (None, "", "N/A") else None
    except ValueError:
        return None


# ----------------------------------------------------------------- indice do MKV (Cues)
_ID_SEGMENTO, _ID_SEEKHEAD, _ID_SEEK, _ID_SEEKID, _ID_SEEKPOS = 0x18538067, 0x114D9B74, 0x4DBB, 0x53AB, 0x53AC
_ID_INFO, _ID_ESCALA, _ID_CLUSTER, _ID_CUES = 0x1549A966, 0x2AD7B1, 0x1F43B675, 0x1C53BB6B
_ID_CUEPOINT, _ID_CUETIME, _ID_CUEPOS, _ID_CUETRACK, _ID_CUEDURATION = 0xBB, 0xB3, 0xB7, 0xF7, 0xB2
_ID_TRACKS, _ID_TRACKENTRY, _ID_TRACKNUMBER, _ID_TRACKTYPE = 0x1654AE6B, 0xAE, 0xD7, 0x83


def _ler_vint(f, mascara=True):
    """Numero de tamanho variavel do EBML (Matroska). Devolve (valor, desconhecido)."""
    b = f.read(1)
    if not b:
        raise EOFError
    b0, n, m = b[0], 1, 0x80
    while n <= 8 and not (b0 & m):
        n += 1
        m >>= 1
    if n > 8:
        raise ValueError(_t("EBML: número inválido"))
    resto = f.read(n - 1)
    if len(resto) != n - 1:
        raise EOFError
    v = (b0 & (m - 1)) if mascara else b0
    for x in resto:
        v = (v << 8) | x
    return v, (mascara and v == (1 << (7 * n)) - 1)


def _uint(b):
    v = 0
    for x in b:
        v = (v << 8) | x
    return v


def _elementos(dados):
    """(id, conteudo) de cada elemento EBML dentro de `dados`."""
    import io
    f = io.BytesIO(dados)
    while f.tell() < len(dados):
        try:
            i, _ = _ler_vint(f, False)
            t, desc = _ler_vint(f)
        except (EOFError, ValueError):
            return
        if desc:
            return
        yield i, f.read(t)


def _trilhas(dados):
    """[(numero, tipo)] das trilhas, na ordem do arquivo (tipo 1 = video, 2 = audio, 0x11 = legenda)."""
    out = []
    for i, te in _elementos(dados):
        if i != _ID_TRACKENTRY:
            continue
        num = tipo = None
        for j, c in _elementos(te):
            if j == _ID_TRACKNUMBER:
                num = _uint(c)
            elif j == _ID_TRACKTYPE:
                tipo = _uint(c)
        out.append((num, tipo))
    return out


def ler_cues(caminho, limite=64 << 20, trilhas=None, duracoes=None):
    """
    Le o indice (Cues) de um MKV direto do arquivo: {numero_da_trilha: horarios (s) em ordem}. O indice diz onde
    estao os quadros-chave do video (o muxer grava um ponto por quadro-chave) e ocupa poucos KB, no comeco ou no fim
    do arquivo: le-lo e instantaneo, mesmo num remux de 60 GB. None se o arquivo nao tem indice.
    Os horarios sao os mesmos que o ffprobe mostra (os do bloco, em milissegundos).
    trilhas: lista que recebe [(numero, tipo)] das trilhas (para ligar o numero da trilha a faixa do ffprobe).
    duracoes: dicionario que recebe {numero_da_trilha: duracoes (s, NaN = nao informada)} (legendas: quanto tempo
    cada fala fica na tela).
    """
    with open(caminho, "rb") as f:
        if _ler_vint(f, False)[0] != 0x1A45DFA3:
            return None
        t, _ = _ler_vint(f)
        f.seek(t, 1)
        if _ler_vint(f, False)[0] != _ID_SEGMENTO:
            return None
        _ler_vint(f)
        seg = f.tell()
        pos_cues, escala, cabecas = None, 1000000, []
        while True:                                  # elementos do comeco, ate o primeiro Cluster
            try:
                ini = f.tell()
                i, _ = _ler_vint(f, False)
                t, desc = _ler_vint(f)
            except (EOFError, ValueError):
                break
            if i == _ID_CLUSTER or desc:
                break
            if i == _ID_SEEKHEAD:
                cabecas.append(f.read(min(t, 1 << 20)))
                continue
            if i == _ID_INFO:
                for j, c in _elementos(f.read(min(t, 1 << 20))):
                    if j == _ID_ESCALA:
                        escala = _uint(c) or 1000000
                continue
            if i == _ID_TRACKS and trilhas is not None and not trilhas:
                trilhas.extend(_trilhas(f.read(min(t, 4 << 20))))
                continue
            if i == _ID_CUES:
                pos_cues = ini - seg
            f.seek(t, 1)
        for cab in cabecas:                          # o SeekHead diz onde fica o indice (em geral no fim)
            for j, c in _elementos(cab):
                if j != _ID_SEEK:
                    continue
                sid = spos = None
                for k, v in _elementos(c):
                    if k == _ID_SEEKID:
                        sid = _uint(v)
                    elif k == _ID_SEEKPOS:
                        spos = _uint(v)
                if sid == _ID_CUES and spos is not None and pos_cues is None:
                    pos_cues = spos
        if pos_cues is None:
            return None
        f.seek(seg + pos_cues)
        if _ler_vint(f, False)[0] != _ID_CUES:
            return None
        t, _ = _ler_vint(f)
        dados = f.read(min(t, limite))
    por_trilha = {}
    for i, cp in _elementos(dados):
        if i != _ID_CUEPOINT:
            continue
        tempo, pontos = None, []
        for j, c in _elementos(cp):
            if j == _ID_CUETIME:
                tempo = _uint(c)
            elif j == _ID_CUEPOS:
                tr, dur = None, None
                for k, v in _elementos(c):
                    if k == _ID_CUETRACK:
                        tr = _uint(v)
                    elif k == _ID_CUEDURATION:
                        dur = _uint(v)
                if tr is not None:
                    pontos.append((tr, dur))
        if tempo is not None:
            for tr, dur in pontos:
                d = por_trilha.setdefault(tr, {})
                if tempo in d and (d[tempo] is None or dur is None):
                    d[tempo] = None                  # duas falas juntas, uma sem duracao: nao da para saber
                else:
                    d[tempo] = max(d.get(tempo) or 0, dur) if tempo in d else dur
    # escala: nanossegundos por unidade (1 ms no MKV comum); arredonda ao microssegundo, como o ffprobe
    out = {}
    for tr, d in por_trilha.items():
        ts = sorted(d)
        out[tr] = np.round(np.array(ts, np.float64) * escala / 1e9, 6)
        if duracoes is not None:
            duracoes[tr] = np.array([np.nan if d[t] is None else d[t] * escala / 1e9 for t in ts], np.float64)
    return out


def chave_antes(filme, t):
    """Quadro-chave (pelo indice) em t ou antes; None se nao ha indice."""
    k = filme.chaves
    if k is None or not len(k):
        return None
    i = int(np.searchsorted(k, float(t) + 1e-6, side="right")) - 1
    return float(k[i]) if i >= 0 else None


def chave_depois(filme, t):
    k = filme.chaves
    if k is None or not len(k):
        return None
    i = int(np.searchsorted(k, float(t) + 1e-6, side="right"))
    return float(k[i]) if i < len(k) else None


def bloco_indice(filme):
    """Tamanho (s) dos blocos da lista de quadros: ~120 MB de arquivo por bloco (10 s num UHD, 2 min num DVD)."""
    s = 120e6 / max(1.0, filme.bytes_por_s())
    return float(min(120, max(10, int(s // 5) * 5)))


def fluxos_padrao(filme):
    """Faixas que entram no trecho se a pessoa nao mexer: tudo, menos capas embutidas e faixas de dados."""
    return [f.idx for f in filme.fluxos if f.tipo in ("video", "audio", "subtitle", "attachment") and not f.capa()]


# ----------------------------------------------------------------- pacotes
@dataclass(slots=True)
class Pacote:
    fluxo: int
    pts: int            # em unidades do time_base do fluxo (None = sem horario)
    dts: int
    dur: int
    chave: bool
    tamanho: int
    pos: int
    hash: object = b""  # MD5 do conteudo (16 bytes; vazio se nao foi pedido)


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _hash(texto):
    h = (texto or "").split(":")[-1]
    try:
        return bytes.fromhex(h) if h else b""
    except ValueError:
        return h.encode("ascii", "replace")


def ler_pacotes(ferr, caminho, t0=None, t1=None, fluxo=None, com_hash=False, cancelar=None, ao_pacote=None,
                ao_progresso=None):
    """
    Lista de pacotes (na ordem do arquivo, que e a ordem de decodificacao) de [t0, t1] s, por fluxo:
    {indice_do_fluxo: [Pacote, ...]}. O ffprobe pula direto para o quadro-chave antes de t0 (indice do MKV).
    com_hash: MD5 do conteudo de cada pacote (para provar que a copia e identica).
    ao_pacote(p): em vez de guardar, entrega cada pacote assim que e lido (para arquivos enormes).
    ao_progresso(t): de vez em quando, o horario (s) do ultimo pacote lido.
    """
    campos = "stream_index,pts,dts,duration,size,pos,flags" + (",data_hash" if com_hash else "")
    cmd = [ferr.ffprobe, "-v", "error"]
    if t0 is not None or t1 is not None:
        ini = _dec(t0) if t0 is not None and t0 > 0 else ""
        fim = ("%" + _dec(t1)) if t1 is not None else ""
        if ini or fim:
            cmd += ["-read_intervals", ini + fim]
    if fluxo is not None:
        cmd += ["-select_streams", str(int(fluxo))]
    cmd += ["-show_entries", "packet=" + campos]
    if com_hash:
        cmd += ["-show_data_hash", "MD5"]
    cmd += ["-of", "compact=p=0:nk=0", caminho]
    pacotes = {}
    sobra = [b""]
    estado = {"ult": time.monotonic()}

    def linha(texto):
        d = dict(parte.split("=", 1) for parte in texto.split("|") if "=" in parte)
        idx = _int(d.get("stream_index"))
        if idx is None:
            return
        p = Pacote(fluxo=idx, pts=_int(d.get("pts")), dts=_int(d.get("dts")), dur=_int(d.get("duration")) or 0,
                   chave="K" in d.get("flags", ""), tamanho=_int(d.get("size")) or 0, pos=_int(d.get("pos")) or -1,
                   hash=_hash(d.get("data_hash")) if com_hash else b"")
        if ao_pacote is not None:
            ao_pacote(p)
        else:
            pacotes.setdefault(idx, []).append(p)
        if ao_progresso is not None and p.pts is not None:
            agora = time.monotonic()
            if agora - estado["ult"] > 0.3:
                estado["ult"] = agora
                ao_progresso(p.pts, idx)

    def bloco(dados):
        partes = (sobra[0] + dados).split(b"\n")
        sobra[0] = partes.pop()
        for l in partes:
            l = l.strip()
            if l:
                linha(l.decode("utf-8", "replace"))
    rc, err = executar(cmd, bloco, cancelar)
    if sobra[0].strip():
        linha(sobra[0].strip().decode("utf-8", "replace"))
    if rc != 0:
        raise ErroCorte(_t("O ffprobe não conseguiu ler os pacotes:\n%s") % err.strip())
    return pacotes


# ----------------------------------------------------------------- plano do corte
@dataclass
class PlanoFluxo:
    fluxo: Fluxo
    manter: list = field(default_factory=list)       # pacotes que entram (ordem do arquivo)
    faixas: list = field(default_factory=list)       # [(ini_s, fim_s)] horarios (pts) que entram
    retimar: Fraction = None                          # legendas: horario de entrada das falas em andamento
    andamento: Fraction = None                        # legendas de texto: entra tambem quem esta na tela neste tempo
    ini: Fraction = None                              # onde a faixa comeca (s, tempo do filme)
    fim: Fraction = None                              # onde termina
    obs: list = field(default_factory=list)
    gop_descartados: int = 0                          # video: quadros de GOP aberto tirados no comeco
    quadros_antes: int = 0                            # video: quadros antes do inicio pedido
    quadros_depois: int = 0                           # video: quadros depois do fim pedido
    quadros_cortados: int = 0                         # video (modo "seguinte"): quadros do trecho que ficaram fora
    erro_horario: Fraction = None                     # audio: arredondamento do horario do 1o pacote (s)

    def novo_pts(self, p):
        """Horario (s, tempo do filme) que o pacote vai ter, antes do deslocamento comum."""
        t = Fraction(p.pts) * self.fluxo.tb
        if self.retimar is not None and t < self.retimar:
            return self.retimar
        return t


@dataclass
class Plano:
    S: Fraction                 # inicio pedido (s)
    E: Fraction                 # fim pedido (s)
    modo: str                   # "anterior" | "seguinte"
    v0: Fraction                # primeiro quadro que entra (s)
    vfim: Fraction              # fim do ultimo quadro que entra (s)
    origem: Fraction            # tempo do filme que vira o zero do arquivo novo
    fluxos: list                # [PlanoFluxo] na ordem do arquivo novo
    ref: PlanoFluxo = None      # o video de referencia
    janela: tuple = (None, None)
    quadros: int = 0
    quadros_antes: int = 0      # quadros antes do inicio pedido
    quadros_depois: int = 0     # quadros depois do fim pedido
    avisos: list = field(default_factory=list)
    completo: bool = True       # False = previa (pacotes do meio nao foram lidos)

    def tamanho(self):
        return sum(p.tamanho for pf in self.fluxos for p in pf.manter)

    def linhas(self):
        """Explicacao do corte, para o registro."""
        L = []
        L.append(_t("Pedido: %s → %s (%s)") % (fmt_tempo(self.S), fmt_tempo(self.E), fmt_duracao(self.E - self.S)))
        if self.ref is not None:
            fps = self.ref.fluxo.fps
            L.append(_t("Vídeo: %s → %s (%s%s)") % (
                fmt_tempo(self.v0), fmt_tempo(self.vfim), fmt_duracao(self.vfim - self.v0),
                (_t(", %d quadros") % self.quadros) if self.completo else ""))
            if self.v0 < self.S:
                L.append(_t("  começa no quadro-chave %s antes do início marcado (%d quadro(s))%s") % (
                    fmt_duracao(self.S - self.v0), self.quadros_antes,
                    _t(": sem recodificar, o vídeo só pode começar num quadro-chave") if self.quadros_antes else ""))
            elif self.v0 > self.S:
                L.append(_t("  ATENÇÃO: começa %s DEPOIS do início marcado (no quadro-chave seguinte; %d quadro(s) "
                         "do começo ficam de fora)") % (fmt_duracao(self.v0 - self.S), self.ref.quadros_cortados))
            else:
                L.append(_t("  começa exatamente no início marcado"))
            if self.quadros_depois:
                L.append(_t("  termina %d quadro(s) depois do fim marcado (necessários para decodificar os últimos)")
                         % self.quadros_depois)
            elif self.vfim < self.E and fps:
                L.append(_t("  termina no fim do vídeo do filme"))
            if self.ref.gop_descartados:
                L.append(_t("  %d quadro(s) B do GOP aberto ficaram de fora (são de antes do quadro-chave e "
                         "dependiam de um quadro anterior)") % self.ref.gop_descartados)
        for pf in self.fluxos:
            if pf is self.ref or pf.fluxo.tipo == "attachment":
                continue
            if not pf.manter:
                L.append(_t("%s: nada dentro do trecho") % pf.fluxo.rotulo())
                continue
            if pf.fluxo.tipo == "audio":
                ref = _t("vídeo") if self.ref is not None else _t("início marcado")
                L.append(_t("%s: %s → %s (%d pacotes; %s)") % (
                    pf.fluxo.rotulo(), fmt_tempo(pf.ini), fmt_tempo(pf.fim), len(pf.manter),
                    (_t("começa junto com o %s") % ref) if pf.ini == self.v0 else
                    (_t("começa %s antes do %s") % (fmt_duracao(self.v0 - pf.ini), ref)) if pf.ini < self.v0 else
                    (_t("começa %s depois do %s") % (fmt_duracao(pf.ini - self.v0), ref))))
            elif pf.fluxo.tipo == "subtitle":
                L.append(_t("%s: %d fala(s)") % (pf.fluxo.rotulo(), len(pf.manter)))
            else:
                L.append(_t("%s: %s → %s (%d pacotes)") % (pf.fluxo.rotulo(), fmt_tempo(pf.ini), fmt_tempo(pf.fim),
                                                       len(pf.manter)))
            for o in pf.obs:
                L.append("  " + o)
        L.append(_t("O zero do arquivo novo é o tempo %s do filme (todas as faixas deslocadas igualmente).")
                 % fmt_tempo(self.origem))
        L.extend(self.avisos)
        return L


def _duracao_tipica(pk):
    """Duracao (em unidades do time_base) mais comum entre os pacotes (para quem nao a informa)."""
    durs = [p.dur for p in pk if p.dur and p.dur > 0]
    if durs:
        return int(np.median(durs))
    ts = sorted(p.pts for p in pk if p.pts is not None)
    dif = [b - a for a, b in zip(ts, ts[1:]) if b > a]
    return int(np.median(dif)) if dif else 0


def _plano_video(f, pk, S, E, modo, desde_o_comeco, ate_o_fim):
    """
    Pacotes de video a manter para mostrar os quadros de [S, E).
      * comeca num quadro-chave K (o anterior ao quadro que aparece em S, ou o seguinte);
      * fica com o trecho CONTINUO na ordem de decodificacao a partir de K, tirando os quadros de GOP aberto
        (os que vem depois de K mas aparecem antes dele: dependem de um quadro que ficou de fora);
      * vai ate o ultimo pacote necessario para os quadros antes de E e fecha a sequencia (nenhum quadro
        pulado na imagem: se um quadro P depois de E entrou porque um quadro B precisa dele, os quadros B entre
        eles entram tambem).
    """
    tb = f.tb
    seq = [p for p in pk if p.pts is not None]
    if not seq:
        raise JanelaCurta(antes=not desde_o_comeco, depois=not ate_o_fim)
    S_t, E_t = S / tb, E / tb
    chaves = [(i, p.pts) for i, p in enumerate(seq) if p.chave]
    if not chaves:
        if not desde_o_comeco:
            raise JanelaCurta(antes=True)
        raise ErroCorte(_t("A faixa de vídeo não tem nenhum quadro-chave marcado perto do trecho; não dá para "
                        "cortar sem recodificar."))
    # o quadro que esta na tela no inicio marcado
    na_tela = [p.pts for p in seq if p.pts <= S_t]
    q0 = max(na_tela) if na_tela else min(p.pts for p in seq)
    if modo == "seguinte":
        cands = [c for c in chaves if c[1] >= q0]
        if not cands:
            if not ate_o_fim:
                raise JanelaCurta(depois=True)
            raise ErroCorte(_t("Não há quadro-chave depois do início marcado."))
        k_i, k_pts = min(cands, key=lambda c: (c[1], c[0]))
    else:
        cands = [c for c in chaves if c[1] <= q0]
        if not cands:
            if not desde_o_comeco:
                raise JanelaCurta(antes=True)
            cands = [min(chaves, key=lambda c: (c[1], c[0]))]
        k_i, k_pts = max(cands, key=lambda c: (c[1], c[0]))
    L = None
    for i in range(k_i, len(seq)):
        if k_pts <= seq[i].pts < E_t:
            L = i
    if L is None:
        raise ErroCorte(_t("O trecho é curto demais: não há nenhum quadro entre o quadro-chave (%s) e o fim marcado.")
                        % fmt_tempo(k_pts * tb))
    while True:                                      # fecha a sequencia de imagens
        M = max(seq[i].pts for i in range(k_i, L + 1) if seq[i].pts >= k_pts)
        L2 = max(i for i in range(k_i, len(seq)) if k_pts <= seq[i].pts <= M)
        if L2 <= L:
            break
        L = L2
    if not ate_o_fim and L >= len(seq) - 4:
        raise JanelaCurta(depois=True)
    estranhos = [p for p in seq[:k_i] if k_pts <= p.pts <= M]
    if estranhos:
        raise ErroCorte(_t("O quadro-chave em %s não é um ponto de corte limpo (há quadros decodificados antes dele "
                        "que aparecem depois). Tente o modo 'quadro-chave seguinte' ou outro ponto.")
                        % fmt_tempo(k_pts * tb))
    manter = [seq[i] for i in range(k_i, L + 1) if seq[i].pts >= k_pts]
    gop = sum(1 for i in range(k_i, L + 1) if seq[i].pts < k_pts)
    dur_t = _duracao_tipica(manter) or 1
    ultimo = next(p for p in manter if p.pts == M)
    pf = PlanoFluxo(fluxo=f, manter=manter, ini=Fraction(k_pts) * tb,
                    fim=Fraction(M + (ultimo.dur if ultimo.dur > 0 else dur_t)) * tb,
                    faixas=[((Fraction(k_pts) - Fraction(1, 2)) * tb, (Fraction(M) + Fraction(1, 2)) * tb)],
                    gop_descartados=gop)
    pts = sorted(p.pts for p in manter)
    if modo == "seguinte":
        pf.quadros_cortados = sum(1 for p in seq if q0 <= p.pts < k_pts)
    else:
        pf.quadros_antes = sum(1 for t in pts if t < q0)
    pf.quadros_depois = sum(1 for t in pts if t >= E_t)
    if f.intra() and pf.quadros_antes:
        pf.obs.append(_t("vídeo só de quadros completos: o corte poderia começar em qualquer quadro"))
    return pf


def erros_de_arredondamento(seq, taxa, tb):
    """
    Quanto o horario GRAVADO de cada pacote de audio difere do horario verdadeiro (s).

    O MKV guarda horarios em milissegundos inteiros, mas um pacote de AAC tem 1024 amostras (21,333 ms a 48 kHz):
    cada horario e arredondado. Se todos os pacotes tem o mesmo numero de amostras, o horario verdadeiro do pacote k
    e T0 + k*N/taxa, e cada horario gravado diz em que faixa de meio milissegundo T0 esta: a intersecao das faixas
    acha T0. Devolve (erros, incerteza, duracao_do_pacote) ou None se os horarios nao seguem esse padrao (pacotes de
    tamanhos diferentes, buracos...).
    """
    if not taxa or len(seq) < 12:
        return None
    S = [Fraction(p.pts) * tb for p in seq]
    dif = [b - a for a, b in zip(S, S[1:])]
    med = sorted(dif)[len(dif) // 2]
    if med <= 0 or any(x <= 0 or x > med * 2 for x in dif):      # buraco ou pacotes fora de ordem
        return None
    n = len(S) - 1
    N = int(round((S[-1] - S[0]) * taxa / n))
    if N <= 0:
        return None
    d = Fraction(N, int(taxa))
    meio = tb / 2
    lo = hi = None
    for k, s in enumerate(S):
        a, b = s - k * d - meio, s - k * d + meio
        lo = a if lo is None else max(lo, a)
        hi = b if hi is None else min(hi, b)
        if lo > hi:
            return None
    T0 = (lo + hi) / 2
    # o MKV novo guarda milissegundos: o horario que vai valer e o gravado, arredondado ao milissegundo (num MKV
    # ele ja esta em ms; num MP4 ou TS e aqui que o arredondamento aparece)
    return [_arred_ms(s) - (T0 + k * d) for k, s in enumerate(S)], hi - lo, d


def _arred_ms(x):
    """Arredonda ao milissegundo como o FFmpeg (metade para longe do zero)."""
    v = abs(x) * 1000 + Fraction(1, 2)
    n = v.numerator // v.denominator
    return Fraction(n if x >= 0 else -n, 1000)


def _plano_audio(f, pk, v0, vfim, t0, t1):
    """
    Pacotes de audio que tocam durante [v0, vfim), mais um antes (o decodificador precisa dele).
    t0/t1: onde a leitura dos pacotes comecou/terminou (s; None = comeco/fim do arquivo).
    """
    tb = f.tb
    seq = [p for p in pk if p.pts is not None]
    pf = PlanoFluxo(fluxo=f)
    v0_t, vf_t = v0 / tb, vfim / tb
    # a faixa pode continuar fora da leitura? (os pacotes vao ate perto das bordas da janela)
    talvez_antes = t0 is not None and (not seq or Fraction(seq[0].pts) * tb <= frac(t0) + 2)
    talvez_depois = t1 is not None and (not seq or Fraction(seq[-1].pts) * tb >= frac(t1) - 2)
    if not seq:
        if talvez_antes or talvez_depois:
            pf.obs.append(_t("nenhum pacote perto do trecho"))
        return pf
    d_tip = _duracao_tipica(seq)

    def dur(i):
        p = seq[i]
        if p.dur and p.dur > 0:
            return p.dur
        if i + 1 < len(seq) and seq[i + 1].pts > p.pts:
            return seq[i + 1].pts - p.pts
        return d_tip
    dentro = [i for i, p in enumerate(seq) if p.pts < vf_t and p.pts + dur(i) > v0_t]
    if not dentro:
        if seq[0].pts > v0_t and talvez_antes:
            raise JanelaCurta(antes=True)
        if seq[-1].pts < vf_t and talvez_depois:
            raise JanelaCurta(depois=True)
        pf.obs.append(_t("a faixa não tem som dentro do trecho"))
        return pf
    i0, i1 = dentro[0], dentro[-1]
    if i0 == 0 and talvez_antes:
        raise JanelaCurta(antes=True)
    if i1 == len(seq) - 1 and talvez_depois:
        raise JanelaCurta(depois=True)
    if any(not p.chave for p in seq):                # a faixa marca dependencias (TrueHD): recua ate um pacote livre
        while i0 > 0 and not seq[i0].chave:
            i0 -= 1
    if f.codec not in AUDIO_SEM_PREROLL and not f.codec.startswith("pcm_") and i0 > 0:
        i0 -= 1                                      # um pacote antes, para o primeiro som sair igual ao do filme
    # O player (e o EternalDub) ancora o som no horario do PRIMEIRO pacote. Se esse horario foi arredondado, o som
    # do trecho fica ate 0,5 ms fora do lugar. Entre o primeiro pacote e ate 3 antes dele, comeca no que tem o
    # horario gravado mais perto do verdadeiro (custa no maximo uns 60 ms de som a mais antes da imagem).
    a0 = max(0, i0 - 200)
    fase = erros_de_arredondamento(seq[a0:i0 + 200], f.taxa, tb)           # pacotes seguidos em volta do comeco
    if fase is not None and fase[1] <= tb / 2:
        erros = {a0 + k: e for k, e in enumerate(fase[0])}
        cands = [i for i in range(i0, max(a0 - 1, i0 - 4), -1)
                 if (seq[i].chave or i == i0) and (seq[i0].pts - seq[i].pts) * tb <= Fraction(1, 10)]
        melhor = min(cands, key=lambda i: (abs(erros[i]), -i))
        if abs(erros[melhor]) + Fraction(1, 20000) < abs(erros[i0]):
            ms = lambda x: ("%.3f" % float(x * 1000)).replace(".", VIRGULA)
            pf.obs.append(_t("começa %d pacote(s) antes, num horário exato (o MKV guarda milissegundos e estes pacotes "
                          "duram %s ms: o horário do primeiro erra %s ms em vez de %s ms)")
                          % (i0 - melhor, ms(fase[2]), ms(erros[melhor]), ms(erros[i0])))
            i0 = melhor
        pf.erro_horario = erros[i0]
    manter = seq[i0:i1 + 1]
    a, b = min(p.pts for p in manter), max(p.pts for p in manter)
    if any(a <= p.pts <= b for p in seq[:i0] + seq[i1 + 1:]):
        raise ErroCorte(_t("%s: os horários dos pacotes não estão em ordem perto do trecho; não dá para cortar "
                        "com segurança.") % f.rotulo())
    pf.manter = manter
    pf.faixas = [((Fraction(a) - Fraction(1, 2)) * tb, (Fraction(b) + Fraction(1, 2)) * tb)]
    pf.ini = Fraction(a) * tb
    pf.fim = Fraction(b + dur(i1)) * tb
    return pf


def _plano_legenda(f, pk, v0, vfim):
    """Falas que aparecem durante [v0, vfim). As de texto que ja estavam na tela entram a partir de v0."""
    tb = f.tb
    seq = [p for p in pk if p.pts is not None]
    pf = PlanoFluxo(fluxo=f)
    v0_t, vf_t = v0 / tb, vfim / tb
    dentro = [p for p in seq if v0_t <= p.pts < vf_t]
    faixas = []
    if dentro:
        a, b = min(p.pts for p in dentro), max(p.pts for p in dentro)
        faixas.append(((Fraction(a) - Fraction(1, 2)) * tb, (Fraction(b) + Fraction(1, 2)) * tb))
    andamento = []
    if f.legenda_texto():
        # cada fala tem a sua duracao: entra quem ainda esta na tela em v0 (mesmo que outra comece junto e ja
        # tenha saido); o filtro decide pacote por pacote com o horario E a duracao
        andamento = [p for p in seq if p.pts < v0_t and p.dur > 0 and p.pts + p.dur > v0_t]
        if andamento:
            pf.andamento = v0
    elif f.codec == "hdmv_pgs_subtitle":
        antes = [p for p in seq if p.pts < v0_t]
        if antes:                                    # PGS: a ultima imagem antes do comeco continua na tela
            t = max(p.pts for p in antes)
            andamento = [p for p in antes if p.pts == t]
            faixas.append(((Fraction(t) - Fraction(1, 2)) * tb, (Fraction(t) + Fraction(1, 2)) * tb))
    else:
        antes = [p for p in seq if p.pts < v0_t and (p.dur <= 0 or p.pts + p.dur > v0_t)]
        if antes:
            pf.obs.append(_t("uma legenda em imagem que já estava na tela no começo não entra (só as que começam "
                          "dentro do trecho)"))
    ids = {id(p) for p in andamento}
    pf.manter = [p for p in seq if id(p) in ids or v0_t <= p.pts < vf_t]
    pf.faixas = faixas
    if andamento:
        pf.retimar = v0
        pf.obs.append(_t("%d fala(s) que já estava(m) na tela no começo entra(m) a partir do primeiro quadro")
                      % len(andamento))
    manter = pf.manter
    if manter:
        pf.ini = min(pf.novo_pts(p) for p in manter)
        pf.fim = max(Fraction(p.pts + max(p.dur, 0)) * tb for p in manter)
    return pf


def planejar(filme, pacotes, S, E, modo="anterior", incluir=None, janela=(None, None), completo=True):
    """
    Calcula exatamente quais pacotes de cada faixa entram no trecho [S, E) (s, tempo do filme).
    pacotes: {fluxo: [Pacote...]} lidos de `janela` = (t0, t1); t0 None = desde o comeco, t1 None = ate o fim.
    Levanta JanelaCurta se a lista nao alcancou o necessario (quem chama le mais e tenta de novo).
    """
    S, E = frac(S), frac(E)
    if E <= S:
        raise ErroCorte(_t("O fim do trecho precisa vir depois do início."))
    incluir = set(fluxos_padrao(filme) if incluir is None else incluir)
    escolhidos = [f for f in filme.fluxos if f.idx in incluir]
    if not escolhidos:
        raise ErroCorte(_t("Nenhuma faixa escolhida."))
    t0, t1 = janela
    desde, ate = t0 is None or t0 <= (filme.inicio or 0), t1 is None or t1 >= filme.fim() + 1
    ref_f = filme.video if filme.video is not None and filme.video.idx in incluir else None
    planos = {}
    if ref_f is not None:
        ref = _plano_video(ref_f, pacotes.get(ref_f.idx, []), S, E, modo, desde, ate)
        planos[ref_f.idx] = ref
        v0, vfim = ref.ini, ref.fim
    else:
        ref, v0, vfim = None, S, E
    for f in escolhidos:
        if f.idx in planos:
            continue
        if f.tipo == "video":
            if f.capa():
                planos[f.idx] = PlanoFluxo(fluxo=f, obs=[_t("capa embutida (não entra)")])
                continue
            planos[f.idx] = _plano_video(f, pacotes.get(f.idx, []), S, E, modo, desde, ate)
        elif f.tipo == "audio":
            planos[f.idx] = _plano_audio(f, pacotes.get(f.idx, []), v0, vfim, None if desde else t0,
                                         None if ate else t1)
        elif f.tipo == "subtitle":
            planos[f.idx] = _plano_legenda(f, pacotes.get(f.idx, []), v0, vfim)
        else:
            planos[f.idx] = PlanoFluxo(fluxo=f)
    fluxos = [planos[f.idx] for f in escolhidos if not (f.tipo == "video" and f.capa())]
    for pf in fluxos:
        # um pacote SEM horario no meio do que entra seria descartado pelo filtro (e o plano nao o veria):
        # melhor nao cortar do que deixar um buraco no som ou na imagem
        if pf.manter:
            todos = pacotes.get(pf.fluxo.idx, [])
            pos = {id(p): i for i, p in enumerate(todos)}
            i0 = min(pos[id(p)] for p in pf.manter)
            i1 = max(pos[id(p)] for p in pf.manter)
            if any(p.pts is None for p in todos[i0:i1 + 1]):
                raise ErroCorte(_t("%s: há pacotes sem horário dentro do trecho; o EternalCut não corta este arquivo "
                                "para não arriscar um buraco. Relate o problema na página do projeto.") %
                                pf.fluxo.rotulo())
    inicios = [pf.novo_pts(p) for pf in fluxos for p in pf.manter]
    if not inicios:
        raise ErroCorte(_t("Não há nada do filme dentro do trecho escolhido."))
    origem = min(inicios)
    plano = Plano(S=S, E=E, modo=modo, v0=v0, vfim=vfim, origem=origem, fluxos=fluxos, ref=ref, janela=janela,
                  completo=completo)
    if ref is not None:
        plano.quadros = len(ref.manter)
        plano.quadros_antes = ref.quadros_antes
        plano.quadros_depois = ref.quadros_depois
    tbs = {pf.fluxo.tb for pf in fluxos if pf.manter}
    if any((tb * 1000).denominator != 1 for tb in tbs):     # horarios mais finos que 1 ms (MP4, TS...)
        plano.avisos.append(_t("Aviso: os horários deste arquivo têm precisão diferente de 1 ms; o MKV gravado pelo "
                            "FFmpeg guarda 1 ms, então cada pacote pode variar até 0,5 ms."))
    return plano


# ----------------------------------------------------------------- comando do FFmpeg
def _expr_drop(faixas, andamento=None, tb=Fraction(1, 1000)):
    """
    Expressao do filtro 'noise': > 0 = descarta o pacote. Mantem so os horarios dentro das faixas e, se
    `andamento` for dado, tambem os pacotes que comecam antes dele e continuam depois (falas na tela).
    """
    termos = ["between(pts*tb\\,%s\\,%s)" % (_dec(a, 9), _dec(b, 9)) for a, b in faixas]
    if andamento is not None:
        meio = tb / 2
        termos.append("lt(pts*tb\\,%s)*gt((pts+duration)*tb\\,%s)" % (_dec(andamento - meio, 9),
                                                                     _dec(andamento + meio, 9)))
    if not termos:
        return "1"
    return "not(%s)" % "+".join(termos)


def _expr_setts(v0, tb):
    """
    Legendas em andamento: o horario de entrada vira v0 e a duracao encolhe o mesmo tanto (texto intacto).
    Legenda sem duracao (PGS: some quando chega o pacote de "limpar") continua sem duracao.
    """
    lim = _dec(v0 - tb / 2, 9)
    v = _dec(v0, 9)
    se = "lt(PTS*TB\\,%s)" % lim
    return ("pts=if(%s\\,%s/TB\\,PTS):dts=if(%s\\,%s/TB\\,DTS)"
            ":duration=if(%s*gt(DURATION\\,0)\\,max(DURATION-(%s/TB-PTS)\\,1)\\,DURATION)" % (se, v, se, v, se, v))


def _escapar_meta(texto):
    return re.sub(r"([=;#\\\n])", r"\\\1", texto or "")


def arquivo_capitulos(filme, plano, pasta):
    """Capitulos do filme que caem dentro do trecho, ja no horario do arquivo novo (arquivo ffmetadata)."""
    fim_trecho = max([pf.fim for pf in plano.fluxos if pf.fim is not None] or [plano.vfim])
    linhas = [";FFMETADATA1"]
    n = 0
    for ini, fim, titulo in filme.capitulos:
        a, b = max(frac(ini), plano.origem), min(frac(fim), fim_trecho)
        if b - a < Fraction(1, 10):
            continue
        n += 1
        linhas += ["[CHAPTER]", "TIMEBASE=1/1000", "START=%d" % int((a - plano.origem) * 1000),
                   "END=%d" % int((b - plano.origem) * 1000), "title=" + _escapar_meta(titulo or _t("Capítulo %d") % n)]
    if not n:
        return None
    caminho = os.path.join(pasta, "capitulos.txt")
    with open(caminho, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(linhas) + "\n")
    return caminho


def _af_aac(fluxo, a, b, sr=48000):
    """
    Audio que vira AAC: de exatamente `a` a `b` s do filme (amostra exata, com -copyts), estereo, `sr` Hz. Se o som do
    filme comecar depois de `a` (ou tiver buraco), entra silencio do mesmo tamanho: o som fica no lugar certo.
    """
    n = int(round((frac(b) - frac(a)) * sr))
    return ("[0:%d]atrim=start=%s:end=%s,asetpts=PTS-%s/TB,aresample=%d:%s,aformat=sample_fmts=fltp:"
            "channel_layouts=stereo,apad=whole_len=%d,atrim=end_sample=%d" % (
                fluxo.idx, _dec(a, 6), _dec(b, 6), _dec(a, 6), sr, AF_HORARIOS.split("=", 1)[1], n, n))


def comando_corte(ferr, filme, plano, saida, capitulos=None, formato="mkv", audio_novo=None):
    """
    Comando do FFmpeg que grava o trecho (copia dos pacotes escolhidos, sem recodificar nada).
    formato "mp4": o mesmo corte, em MP4. audio_novo = (fluxo, a, b): uma faixa de audio que vira AAC, de a a b s
    do filme (entra depois das faixas copiadas).
    """
    mp4 = formato == "mp4"
    t0, t1 = plano.janela
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-nostats", "-progress", "pipe:1",
           "-copyts", "-seek_timestamp", "1"]
    pcm = {i: pcm_para_mkv(pf.fluxo) for i, pf in enumerate(plano.fluxos)} if not mp4 else {}
    pcm = {i: c for i, c in pcm.items() if c}
    if t0 is not None and t0 > 0:
        if pcm:
            # o LPCM e desembalado (passa pelo decodificador): sem isto o FFmpeg cortaria as amostras antes de t0
            # e o 1o pacote mudaria. A copia dos outros pacotes nao muda.
            cmd += ["-noaccurate_seek"]
        cmd += ["-ss", _dec(t0)]                     # so para pular direto perto do trecho
    cmd += ["-i", filme.caminho]
    if capitulos and not mp4:
        cmd += ["-f", "ffmetadata", "-i", capitulos]
    for pf in plano.fluxos:
        cmd += ["-map", "0:%d" % pf.fluxo.idx]
    if audio_novo is not None:
        fa, a, b = audio_novo
        # o audio novo comeca no tempo `a` do filme: com -copyts ele sai com esse horario, e o -output_ts_offset
        # o desloca junto com o video (mesmo zero para tudo)
        cmd += ["-filter_complex", _af_aac(fa, a, b) + ",asetpts=PTS+%s/TB[aac]" % _dec(a, 6), "-map", "[aac]"]
    cmd += ["-c", "copy", "-copyinkf"]
    for i, c in pcm.items():
        cmd += ["-c:%d" % i, c]                      # LPCM de DVD/Blu-ray: as mesmas amostras, em PCM que o MKV guarda
    n = 0
    for i, pf in enumerate(plano.fluxos):
        if pf.fluxo.tipo == "attachment":
            continue
        faixas = pf.faixas
        if i in pcm:
            # LPCM desembalado: o horario de cada pacote passa para a escala das amostras (1/48000 s) e pode andar ate
            # meia amostra; a faixa ganha 0,5 ms de folga (os pacotes ficam a 5 ms ou mais um do outro)
            faixas = [(a - Fraction(1, 2000), b + Fraction(1, 2000)) for a, b in faixas]
        bsf = "noise=drop=" + _expr_drop(faixas, pf.andamento, pf.fluxo.tb)
        if pf.retimar is not None:
            bsf += ",setts=" + _expr_setts(pf.retimar, pf.fluxo.tb)
        cmd += ["-bsf:%d" % i, bsf]
        if not mp4:
            for k in pf.fluxo.tags:
                if _TAGS_ESTATISTICA.match(k):
                    cmd += ["-metadata:s:%d" % i, "%s=" % k]
            marcas = [k for k in DISPOSICOES if pf.fluxo.disposicao.get(k)]
            cmd += ["-disposition:%d" % i, "+".join(marcas) if marcas else "0"]    # as marcas do filme, iguais
        else:
            cmd += ["-disposition:%d" % i, "default"]
            if pf.fluxo.idioma:
                cmd += ["-metadata:s:%d" % i, "language=" + pf.fluxo.idioma]
            if pf.fluxo.tipo == "video" and pf.fluxo.codec == "hevc":
                cmd += ["-tag:%d" % i, "hvc1"]        # o iPhone (e o QuickTime) so tocam HEVC marcado assim
        n = i + 1
    if audio_novo is not None:
        fa = audio_novo[0]
        cmd += ["-c:%d" % n, "aac", "-b:%d" % n, "%dk" % AAC_KBPS, "-disposition:%d" % n, "default"]
        if fa.idioma:
            cmd += ["-metadata:s:%d" % n, "language=" + fa.idioma]
    if t1 is not None:
        cmd += ["-to", _dec(t1 + 2)]                 # para de ler logo depois (com -copyts, tempo do filme)
    cmd += ["-output_ts_offset", _dec(-plano.origem, 9), "-avoid_negative_ts", "disabled"]
    if mp4:
        cmd += ["-map_metadata", "-1", "-map_chapters", "-1",
                "-metadata", _t("comment=EternalCut %s · %s · início %s") % (VERSAO_NUCLEO, os.path.basename(filme.caminho),
                                                                      fmt_tempo(plano.origem)),
                "-movflags", "+faststart", "-f", "mp4", saida]
        return cmd
    cmd += ["-default_mode", "passthrough", "-map_metadata", "0", "-map_chapters", "1" if capitulos else "-1",
            "-metadata", "ETERNALCUT_FONTE=" + os.path.basename(filme.caminho),
            "-metadata", "ETERNALCUT_INICIO=" + fmt_tempo(plano.origem),
            "-metadata", "ETERNALCUT_VERSAO=" + VERSAO_NUCLEO,
            "-f", "matroska", saida]
    return cmd


# ----------------------------------------------------------------- corte completo
def _janela_do_indice(filme, S, E, ma, md):
    t0 = None if ma is None else max(0.0, float(S) - ma)
    if t0 is not None and t0 <= (filme.inicio or 0) + 0.001:
        t0 = None
    t1 = None if md is None else float(E) + md
    if t1 is not None and t1 >= filme.fim() + 1:
        t1 = None
    return t0, t1


def _margens(filme, S, E, incluir=None):
    """
    Quanto ler antes do inicio e depois do fim. Com o indice do MKV, a 1a tentativa comeca 7 s antes do quadro-chave
    que vale para o inicio (em vez de 30 s antes): num UHD sao uns 250 MB a menos para ler. Os 7 s cobrem os 200
    pacotes de audio que o calculo do horario exato usa (AC3: 6,4 s), entao o plano sai igual ao da 1.0.
    Uma legenda que ja estava na tela no comeco tambem precisa entrar: o indice diz quando cada fala comecou (e
    quanto dura); sem essa informacao, 30 s como na 1.0. Se nao bastar, as tentativas seguintes sao as da 1.0.
    """
    antes = list(MARGEM_ANTES)
    k = chave_antes(filme, S)
    if k is not None:
        m = float(S) - k + 7.0
        incl = set(fluxos_padrao(filme) if incluir is None else incluir)
        for f in filme.legendas:
            if f.idx not in incl:
                continue
            if f.cues is None:
                m = max(m, 30.0)
                continue
            i = int(np.searchsorted(f.cues, float(S), side="left"))
            for j in range(max(0, i - 8), i):        # as ultimas falas antes do inicio
                t = float(f.cues[j])
                d = float(f.cues_dur[j]) if f.cues_dur is not None and j < len(f.cues_dur) else float("nan")
                if float(S) - t > 30.0:
                    continue
                if np.isnan(d) or t + d > float(S) - 0.5:
                    m = max(m, float(S) - t + 2.0)
        m = round(m, 3)
        antes = [m] + [x for x in MARGEM_ANTES if x is None or x > m]
    return antes, list(MARGEM_DEPOIS)


def montar_plano(ferr, filme, S, E, modo="anterior", incluir=None, com_hash=True, cancelar=None, msg=None,
                 previa=False, prog=None):
    """
    Le os pacotes em volta do trecho (aumentando a leitura se precisar) e calcula o plano.
    previa=True: le so as pontas (comeco e fim), para mostrar na tela onde o corte vai cair.
    """
    S, E = frac(S), frac(E)
    ia = idd = 0
    incl = list(fluxos_padrao(filme) if incluir is None else incluir)
    MA, MD = _margens(filme, S, E, incl)
    while True:
        ma, md = MA[ia], MD[idd]
        t0, t1 = _janela_do_indice(filme, S, E, ma, md)
        # previa de um trecho comprido: so as pontas (o meio nao muda onde o corte cai)
        k_fim = chave_antes(filme, E)
        ini_fim = (k_fim - 1.5) if k_fim is not None else float(E) - 8.0
        fim_ini = float(S) + 8.0
        if modo == "seguinte" and filme.chaves is not None:
            kd = chave_depois(filme, S)
            fim_ini = max(fim_ini, kd + 1.0) if kd is not None else float(S) + 8.0
        if previa and t1 is not None and t0 is not None and ini_fim > fim_ini + 1.0:
            pk = ler_pacotes(ferr, filme.caminho, t0, fim_ini, cancelar=cancelar)
            fim = ler_pacotes(ferr, filme.caminho, ini_fim, t1, cancelar=cancelar)
            for k, lista in fim.items():
                vistos = {p.pos for p in pk.get(k, [])}
                pk.setdefault(k, []).extend(p for p in lista if p.pos not in vistos or p.pos < 0)
            completo = False
        else:
            if msg:
                msg(_t("Lendo a lista de pacotes de %s a %s...") % (fmt_tempo(t0 or 0), fmt_tempo(t1 or filme.fim())))
            a, b = (t0 or 0.0), (t1 if t1 is not None else filme.fim())

            def avancou(pts, idx, a=a, b=b):
                f = filme.fluxo(idx)
                if prog and f is not None and b > a:
                    prog((float(Fraction(pts) * f.tb) - a) / (b - a))
            pk = ler_pacotes(ferr, filme.caminho, t0, t1, com_hash=com_hash and not previa, cancelar=cancelar,
                             ao_progresso=avancou)
            completo = not previa
        try:
            return planejar(filme, pk, S, E, modo, incl, (t0, t1), completo=completo)
        except JanelaCurta as j:
            mudou = False
            if j.antes and ia < len(MA) - 1:
                ia += 1
                mudou = True
            if j.depois and idd < len(MD) - 1:
                idd += 1
                mudou = True
            if not mudou:
                raise ErroCorte(_t("Não consegui achar os quadros-chave em volta do trecho."))


def _progresso_ffmpeg(prog, total):
    """Le o -progress do FFmpeg e chama prog(fracao 0..1) pelo tamanho ja gravado."""
    sobra = [b""]

    def ler(dados):
        partes = (sobra[0] + dados).split(b"\n")
        sobra[0] = partes.pop()
        for l in partes:
            if l.startswith(b"total_size=") and prog and total:
                try:
                    prog(min(1.0, int(l.split(b"=")[1]) / total))
                except ValueError:
                    pass
    return ler


def nome_parcial(saida):
    base, ext = os.path.splitext(saida)
    return base + ".parcial" + (ext or ".mkv")


def nome_falhou(saida):
    base, ext = os.path.splitext(saida)
    return base + "_NAO_CONFERIDO" + (ext or ".mkv")


@dataclass
class Resultado:
    saida: str
    plano: Plano
    linhas: list
    segundos: float
    formato: str = "mkv"
    v0: Fraction = None          # MP4 para celular: o primeiro quadro (tempo do filme) e o fim
    vfim: Fraction = None
    quadros: int = 0

    def inicio_fim(self):
        if self.plano is not None:
            return self.plano.v0, self.plano.vfim
        return self.v0, self.vfim


def audio_escolhido(filme, pos=None, incluir=None):
    """
    A faixa de audio que vai para o MP4 (o MP4 leva uma so, a que o celular vai usar): a `pos` pedida (a que a
    pessoa esta ouvindo), senao a primeira marcada nas faixas, senao a padrao do filme. pos = -1: sem audio.
    """
    if pos == -1 or not filme.audios:
        return None
    if pos is not None and 0 <= int(pos) < len(filme.audios):
        return filme.audios[int(pos)]
    if incluir is not None:
        marcadas = [a for a in filme.audios if a.idx in set(incluir)]
        if marcadas:
            return marcadas[0]
    return next((a for a in filme.audios if a.disposicao.get("default")), filme.audios[0])


def _etapas(prog):
    def etapa(a, b):
        return (lambda x: prog(int(a + (b - a) * max(0.0, min(1.0, x))))) if prog else None
    return etapa


def _entregar(parcial, saida, conferir):
    """Roda a conferencia; so se passar o arquivo ganha o nome final (senao fica _NAO_CONFERIDO)."""
    try:
        linhas = conferir()
    except Cancelado:
        try:
            os.remove(parcial)
        except OSError:
            pass
        raise
    except Exception as e:
        destino = nome_falhou(saida)
        try:
            os.replace(parcial, destino)
        except OSError:
            destino = parcial
        motivo = str(e) if isinstance(e, ErroConferencia) else _t("Não consegui conferir o arquivo: %s") % e
        raise ErroConferencia(_t("%s\n\nO arquivo NÃO passou na conferência e ficou com o nome:\n%s")
                              % (motivo, destino), destino)
    os.replace(parcial, saida)
    return linhas


def _gravar(ferr, cmd, parcial, ao_ler, cancelar, explicacao):
    try:
        rc, err = executar(cmd, ao_ler, cancelar)
        if rc != 0:
            raise ErroCorte("%s:\n%s" % (explicacao, err.strip()[-3000:]))
    except BaseException:
        try:
            os.remove(parcial)
        except OSError:
            pass
        raise


def _espaco(pasta, precisa):
    try:
        livre = shutil.disk_usage(pasta).free
        if livre < precisa * 1.05 + 20_000_000:
            raise ErroCorte(_t("Falta espaço em %s: o trecho precisa de uns %d MB e há %d MB livres.")
                            % (pasta, precisa // 1_000_000 + 20, livre // 1_000_000))
    except OSError:
        pass


def cortar(ferr, filme, S, E, saida, modo="anterior", incluir=None, msg=None, prog=None, cancelar=None,
           conferir_imagem=True, formato="mkv", opcoes=None):
    """
    Grava o trecho [S, E) do filme em `saida` e confere o resultado. O arquivo so ganha o nome final depois de
    passar na conferencia.
      formato "mkv": sem recodificar nada (todas as faixas marcadas).
      formato "mp4": o video sem recodificar; o audio (um so: opcoes["audio"]) copiado se for AAC/MP3, senao AAC.
      formato "celular": MP4 recodificado para editar no celular (ver cortar_celular).
    """
    opcoes = dict(opcoes or {})
    if formato == "celular":
        return cortar_celular(ferr, filme, S, E, saida, opcoes, msg, prog, cancelar)
    if formato not in ("mkv", "mp4"):
        raise ErroCorte(_t("Formato desconhecido: %s") % formato)
    msg = msg or (lambda *_: None)
    t_ini = time.monotonic()
    if os.path.abspath(saida) == os.path.abspath(filme.caminho):
        raise ErroCorte(_t("O trecho não pode ser gravado por cima do próprio filme."))
    problemas = checar_recursos(ferr)
    if problemas:
        raise ErroCorte("\n".join(problemas))
    etapa = _etapas(prog)
    converter = None
    if formato == "mp4":
        v = filme.video
        if v is None:
            raise ErroCorte(_t("O MP4 sem perda precisa de um vídeo (este arquivo só tem som)."))
        if v.codec not in MP4_VIDEO_COPIA:
            raise ErroCorte(_t("O vídeo deste arquivo é %s: o MP4 sem perda só leva H.264, HEVC ou AV1 copiados.\n\n"
                            "Use \"MP4 para editar no celular\" (recodifica em H.264) ou salve em MKV.") % v.codec)
        fa = audio_escolhido(filme, opcoes.get("audio"), incluir)
        incluir = [v.idx] + ([fa.idx] if fa is not None and fa.codec in MP4_AUDIO_COPIA else [])
        converter = fa if fa is not None and fa.codec not in MP4_AUDIO_COPIA else None
    plano = montar_plano(ferr, filme, S, E, modo, incluir, True, cancelar, msg, prog=etapa(0, 25))
    audio_novo = (converter, plano.v0, plano.vfim) if converter is not None else None
    for l in plano.linhas():
        msg(l)
    if formato == "mp4":
        if converter is not None:
            msg(_t("%s: o MP4 vai com este áudio convertido para AAC %d kb/s estéreo (o celular não garante %s), de %s "
                "a %s do filme — o mesmo tempo do vídeo.") % (converter.rotulo(), AAC_KBPS, converter.codec.upper(),
                                                            fmt_tempo(plano.v0), fmt_tempo(plano.vfim)))
        elif len(plano.fluxos) == 1:
            msg(_t("O MP4 vai sem áudio."))
    pasta = os.path.dirname(os.path.abspath(saida)) or "."
    os.makedirs(pasta, exist_ok=True)
    _espaco(pasta, plano.tamanho())
    parcial = nome_parcial(saida)
    tmp = tempfile.mkdtemp(prefix="eternalcut-")
    try:
        capitulos = arquivo_capitulos(filme, plano, tmp) if formato == "mkv" else None
        cmd = comando_corte(ferr, filme, plano, parcial, capitulos, formato, audio_novo)
        msg(_t("Gravando (cópia dos pacotes, sem recodificar%s)...") % (_t(" o vídeo") if audio_novo else ""))
        _gravar(ferr, cmd, parcial, _progresso_ffmpeg(etapa(25, 75), plano.tamanho()), cancelar,
                _t("O FFmpeg não conseguiu gravar o trecho"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    extras = 1 if audio_novo else 0

    def conferir():
        msg(_t("Conferindo pacote por pacote..."))
        linhas = conferir_pacotes(ferr, plano, parcial, cancelar, etapa(75, 92), extras, filme.caminho)
        if conferir_imagem:
            msg(_t("Conferindo as imagens do começo e do fim..."))
            linhas += conferir_quadros(ferr, filme, plano, parcial, cancelar, extras=extras)
        if audio_novo is not None:
            msg(_t("Conferindo o áudio AAC contra o do filme..."))
            linhas += conferir_audio(ferr, filme, converter, plano.v0, plano.vfim, parcial, 0,
                                     plano.v0 - plano.origem, cancelar)
        return linhas
    linhas = _entregar(parcial, saida, conferir)
    if prog:
        prog(100)
    return Resultado(saida=saida, plano=plano, linhas=linhas, segundos=time.monotonic() - t_ini, formato=formato)


# ----------------------------------------------------------------- conferencia
def mapear_saida(plano, novo, extras=0):
    """
    {id(PlanoFluxo): Fluxo do arquivo novo}. O MKV guarda os anexos depois das faixas, entao casa por tipo.
    extras: faixas do arquivo novo que nao sao copia (o audio que virou AAC no MP4), depois das copiadas.
    """
    faixas_n = [f for f in novo.fluxos if f.tipo != "attachment" and f.tipo != "data"]
    faixas_n = faixas_n[:len(faixas_n) - extras] if extras else faixas_n
    faixas_p = [pf for pf in plano.fluxos if pf.fluxo.tipo != "attachment"]
    anexos_n = [f for f in novo.fluxos if f.tipo == "attachment"]
    anexos_p = [pf for pf in plano.fluxos if pf.fluxo.tipo == "attachment"]
    if len(faixas_n) != len(faixas_p) or len(anexos_n) != len(anexos_p):
        raise ErroConferencia(_t("O arquivo novo tem %d faixas e %d anexos; eram esperados %d e %d.")
                              % (len(faixas_n), len(anexos_n), len(faixas_p), len(anexos_p)))
    m = {id(pf): f for pf, f in zip(faixas_p, faixas_n)}
    m.update({id(pf): f for pf, f in zip(anexos_p, anexos_n)})
    return m


def conferir_pacotes(ferr, plano, arquivo, cancelar=None, prog=None, extras=0, fonte=None):
    """
    Compara cada pacote do arquivo novo com o do filme: o mesmo conteudo (MD5), o mesmo tamanho e o horario do
    filme menos o MESMO deslocamento em todas as faixas. Le o arquivo novo em fluxo (nao guarda os pacotes dele).
    Levanta ErroConferencia no primeiro pacote que nao bater.
    No MP4 o audio copiado ganha horarios exatos de amostra (o FFmpeg tira o arredondamento ao milissegundo do
    MKV): ali a tolerancia e esse arredondamento (meio milissegundo).
    """
    novo = sondar(arquivo, ferr)
    mapa = mapear_saida(plano, novo, extras)
    sobra = {f.idx for f in novo.fluxos} - {f.idx for f in mapa.values()}
    vistos = {}                                     # indice no arquivo novo -> [PlanoFluxo, Fluxo novo, quantos]
    convertidos = {}                                # LPCM do disco que foi como PCM comum: indice -> codec novo
    for i, pf in enumerate(plano.fluxos):
        fn = mapa[id(pf)]
        if pf.fluxo.tipo == "attachment":
            if fn.nome_anexo != pf.fluxo.nome_anexo:
                raise ErroConferencia(_t("O anexo %s não veio igual.") % pf.fluxo.rotulo())
            continue
        pcm = pcm_para_mkv(pf.fluxo)
        if fn.tipo != pf.fluxo.tipo or (fn.codec != pf.fluxo.codec and fn.codec != pcm):
            raise ErroConferencia(_t("A faixa %d mudou (%s %s -> %s %s).") % (i + 1, pf.fluxo.tipo, pf.fluxo.codec,
                                                                         fn.tipo, fn.codec))
        vistos[fn.idx] = [pf, fn, 0]
        if pcm and fn.codec == pcm:
            convertidos[fn.idx] = pcm
    total_esperado = max(1, sum(len(v[0].manter) for v in vistos.values()))
    contagem = [0]
    maior = [None, 0.0]          # maior horario ja visto no arquivo e o maior "atraso" de um pacote em relacao a ele

    def ver(b):
        v = vistos.get(b.fluxo)
        if v is None:
            if b.fluxo in sobra:                    # o audio que virou AAC: conferido a parte, pelo som
                return
            raise ErroConferencia(_t("O arquivo novo tem pacotes numa faixa que não devia ter (%d).") % b.fluxo)
        pf, fn, n = v
        if n >= len(pf.manter):
            raise ErroConferencia(_t("%s: o arquivo novo tem pacotes a mais (o plano tinha %d).")
                                  % (pf.fluxo.rotulo(), len(pf.manter)))
        a = pf.manter[n]
        if b.fluxo not in convertidos and (a.hash != b.hash or a.tamanho != b.tamanho):
            raise ErroConferencia(_t("%s: o pacote %d não é igual ao do filme (conteúdo diferente).")
                                  % (pf.fluxo.rotulo(), n + 1))
        esperado = (pf.novo_pts(a) - plano.origem) / fn.tb
        if fn.tb == pf.fluxo.tb:
            tol = Fraction(1, 2)
        elif pf.fluxo.tipo == "audio":
            tol = (pf.fluxo.tb / 2) / fn.tb + Fraction(3, 2)
        else:
            tol = Fraction(3, 2)
        if b.pts is None or abs(b.pts - esperado) > tol:
            raise ErroConferencia(_t("%s: o pacote %d está em %s; devia estar em %s (a sincronia mudaria).")
                                  % (pf.fluxo.rotulo(), n + 1, fmt_tempo(Fraction(b.pts or 0) * fn.tb),
                                     fmt_tempo(esperado * fn.tb)))
        v[2] = n + 1
        contagem[0] += 1
        # intercalacao: o muxer grava as faixas misturadas pelo horario. Um pacote muito "atrasado" em relacao ao que
        # ja passou e sinal da armadilha dos anexos no FFmpeg 7+ (uma faixa inteira gravada no fim do arquivo)
        t = float(Fraction(b.pts) * fn.tb)
        if maior[0] is None or t > maior[0]:
            maior[0] = t
        elif pf.fluxo.tipo in ("video", "audio"):
            maior[1] = max(maior[1], maior[0] - t)
        if prog and contagem[0] % 2000 == 0:
            prog(contagem[0] / total_esperado)
    ler_pacotes(ferr, arquivo, com_hash=True, cancelar=cancelar, ao_pacote=ver)
    if maior[1] > 5.0:
        raise ErroConferencia(_t("As faixas do arquivo novo ficaram mal intercaladas (um pedaço de uma faixa foi gravado "
                              "%.1f s depois do lugar). Os players podem pular ou perder a faixa.") % maior[1])
    linhas, total = [], 0
    for pf, fn, n in vistos.values():
        if n != len(pf.manter):
            raise ErroConferencia(_t("%s: o arquivo novo tem %d pacotes; o plano tinha %d.")
                                  % (pf.fluxo.rotulo(), n, len(pf.manter)))
        total += n
        if fn.idx in convertidos:
            if not fonte:
                raise ErroConferencia(_t("%s: falta o arquivo do filme para conferir as amostras.")
                                      % pf.fluxo.rotulo())
            _conferir_pcm(ferr, plano, pf, fn, convertidos[fn.idx], arquivo, fonte, cancelar)
            linhas.append(_t("  %s: %d pacotes com as mesmas amostras do original (LPCM do disco gravado como PCM "
                             "comum, sem perda)") % (pf.fluxo.rotulo(), n))
            continue
        linhas.append(_t("  %s: %d pacotes idênticos ao original") % (pf.fluxo.rotulo(), n))
    linhas.insert(0, _t("Conferido: %d pacotes, todos idênticos aos do filme e com o mesmo deslocamento de horário "
                     "(%s) em todas as faixas.") % (total, fmt_tempo(plano.origem)))
    return linhas


def _conferir_pcm(ferr, plano, pf, fn, pcm, arquivo, fonte_caminho, cancelar=None):
    """
    O LPCM do disco gravado como PCM comum: cada pacote do arquivo novo tem de ter as MESMAS amostras do pacote do
    filme (o do filme e desembalado do mesmo jeito, e os MD5 comparados um a um, na ordem).
    """
    tb = pf.fluxo.tb
    alvo = [Fraction(a.pts) * tb for a in pf.manter]
    t0 = alvo[0] - 2
    fonte = md5_pacotes_pcm(ferr, fonte_caminho, pf.fluxo.idx, pcm, t0 if t0 > 0 else None,
                            alvo[-1] - (t0 if t0 > 0 else 0) + 3, True, cancelar)
    k = next((j for j, (t, _) in enumerate(fonte) if abs(t - alvo[0]) <= Fraction(1, 1000)), None)
    if k is None or len(fonte) - k < len(alvo):
        raise ErroConferencia(_t("%s: não consegui ler as amostras do filme para conferir.") % pf.fluxo.rotulo())
    novo = md5_pacotes_pcm(ferr, arquivo, fn.idx, pcm, copyts=False, cancelar=cancelar)
    if len(novo) != len(alvo):
        raise ErroConferencia(_t("%s: o arquivo novo tem %d pacotes; o plano tinha %d.")
                              % (pf.fluxo.rotulo(), len(novo), len(alvo)))
    for n, ((_, m_f), (_, m_n)) in enumerate(zip(fonte[k:k + len(alvo)], novo)):
        if m_f != m_n:
            raise ErroConferencia(_t("%s: o pacote %d não tem as mesmas amostras do filme.") % (pf.fluxo.rotulo(), n + 1))


def _hashes_quadros(ferr, caminho, idx, a, b, cancelar=None):
    """MD5 de cada quadro decodificado com horario em [a, b) s (na ordem em que aparecem)."""
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-copyts", "-seek_timestamp", "1"]
    inicio = a - 3 if a - 3 > 0 else None
    if inicio is not None:
        cmd += ["-ss", _dec(inicio)]
    cmd += ["-t", _dec(b - (inicio or 0) + 2)]          # para de decodificar logo depois (nao ate o fim do filme)
    cmd += ["-i", caminho, "-map", "0:%d" % idx, "-an", "-sn", "-dn",
            "-vf", "select='between(t\\,%s\\,%s)'" % (_dec(a - Fraction(1, 2000), 6), _dec(b - Fraction(1, 2000), 6)),
            "-fps_mode", "passthrough", "-f", "framemd5", "pipe:1"]
    rc, saida, err = _rodar_texto(cmd, cancelar)
    if rc != 0:
        raise ErroConferencia(_t("Não consegui decodificar as imagens para conferir:\n%s") % err.strip()[-1500:])
    return [l.split(",")[-1].strip() for l in saida.splitlines() if l.strip() and not l.startswith("#")]


def conferir_quadros(ferr, filme, plano, arquivo, cancelar=None, segundos=2.0, extras=0):
    """Decodifica os quadros do comeco e do fim nos dois arquivos: as imagens tem de ser identicas."""
    ref = plano.ref
    if ref is None or not ref.manter:
        return []
    i_novo = mapear_saida(plano, sondar(arquivo, ferr), extras)[id(ref)].idx
    O = plano.origem
    seg = frac(segundos)
    trechos = [(plano.v0, min(plano.v0 + seg, plano.vfim))]
    if plano.vfim - seg > trechos[0][1]:
        trechos.append((plano.vfim - seg, plano.vfim))
    else:
        trechos = [(plano.v0, plano.vfim)]
    n = 0
    for a, b in trechos:
        orig = _hashes_quadros(ferr, filme.caminho, ref.fluxo.idx, a, b, cancelar)
        novo = _hashes_quadros(ferr, arquivo, i_novo, a - O, b - O, cancelar)
        if not orig or orig != novo:
            onde = _t("começo") if a == plano.v0 else _t("fim")
            primeira = next((k for k, (x, y) in enumerate(zip(orig, novo)) if x != y), min(len(orig), len(novo)))
            raise ErroConferencia(_t("As imagens do %s do trecho não ficaram iguais às do filme (%d quadros no filme, "
                                  "%d no trecho; diferem a partir do quadro %d).") % (onde, len(orig), len(novo),
                                                                                    primeira + 1))
        n += len(orig)
    return [_t("Conferido: %d quadros do começo e do fim decodificados nos dois arquivos, imagens idênticas.") % n]


# ----------------------------------------------------------------- conferencia pelo som e pela imagem (recodificados)
def _pcm_trecho(ferr, caminho, idx, t, dur, sr=16000, cancelar=None, extra_in=None):
    """
    Som da faixa `idx` de [t, t+dur) s (horarios do proprio arquivo, -copyts), mono, `sr` Hz, float32: a amostra 0
    e o tempo t. O que faltar vira silencio. Le 2 s antes (o decodificador "aquece"; o quadro de audio que cruza t
    nao se perde).
    """
    n = int(round(float(dur) * sr))
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-copyts", "-seek_timestamp", "1"]
    if t - 2 > 0:
        cmd += ["-ss", _dec(t - 2, 6)]
    cmd += (extra_in or []) + ["-t", _dec(dur + 4, 6), "-i", caminho, "-map", "0:%d" % idx, "-vn", "-sn", "-dn",
                               "-af", "atrim=start=%s:end=%s,asetpts=PTS-%s/TB,aresample=%d:%s,aformat=sample_fmts=s16:"
                               "channel_layouts=mono,apad=whole_len=%d,atrim=end_sample=%d"
                               % (_dec(t, 6), _dec(t + dur, 6), _dec(t, 6), sr, AF_HORARIOS.split("=", 1)[1], n, n),
                               "-f", "s16le", "pipe:1"]
    partes = []
    rc, err = executar(cmd, partes.append, cancelar)
    if rc != 0:
        raise ErroConferencia(_t("Não consegui ler o som para conferir:\n%s") % err.strip()[-1500:])
    x = np.frombuffer(b"".join(partes), "<i2").astype(np.float32) / 32768.0
    return np.pad(x, (0, max(0, n - len(x))))[:n]


def atraso(a, b, sr, max_s=0.08):
    """
    Quanto `a` esta atrasado em relacao a `b` (s), pela correlacao com fase (GCC-PHAT, a mesma do EternalDub), com
    precisao de fracao de amostra. Devolve (atraso, confianca); confianca baixa = som parado ou sem nada parecido.
    """
    n = len(a) + len(b)
    N = 1 << int(np.ceil(np.log2(max(2, n))))
    A, B = np.fft.rfft(a, N), np.fft.rfft(b, N)
    R = A * np.conj(B)
    R /= np.abs(R) + 1e-12
    cc = np.fft.irfft(R, N)
    m = int(sr * max_s)
    cc = np.concatenate([cc[-m:], cc[:m + 1]])
    k = int(np.argmax(cc))
    d = 0.0
    if 0 < k < len(cc) - 1:                          # pico entre duas amostras (parabola)
        y0, y1, y2 = cc[k - 1], cc[k], cc[k + 1]
        den = y0 - 2 * y1 + y2
        d = 0.5 * (y0 - y2) / den if den else 0.0
    fundo = np.median(np.abs(cc)) + 1e-12
    return (k - m + d) / sr, float(cc[k] / fundo)


def conferir_audio(ferr, filme, fluxo, a, b, arquivo, pos_saida, t_saida, cancelar=None, janela=8.0, sr=16000):
    """
    O som do arquivo novo (faixa de audio `pos_saida`, que comeca em `t_saida` s) e o som do filme de `a` a `b` s
    tem de coincidir, no comeco e no fim do trecho: atraso de no maximo 1 ms (o som recodificado nao e igual byte a
    byte, entao a prova e pela forma da onda). Confere tambem a duracao.
    """
    novo = sondar(arquivo, ferr)
    if pos_saida >= len(novo.audios):
        raise ErroConferencia(_t("O arquivo novo ficou sem a faixa de áudio."))
    fn = novo.audios[pos_saida]
    dur = float(frac(b) - frac(a))
    dur_n = fn.duracao or 0.0
    if abs(dur_n - dur) > 0.03:
        raise ErroConferencia(_t("O áudio do arquivo novo dura %s; devia durar %s.") % (fmt_duracao(dur_n),
                                                                                    fmt_duracao(dur)))
    w = min(janela, dur)
    pontos = [0.0] if dur <= w * 1.5 else [0.0, dur - w]
    linhas, medidos = [], []
    for p in pontos:
        x = _pcm_trecho(ferr, arquivo, fn.idx, float(t_saida) + p, w, sr, cancelar)
        y = _pcm_trecho(ferr, filme.caminho, fluxo.idx, float(a) + p, w, sr, cancelar,
                        ["-core_only", "1"] if fluxo.codec == "dts" else None)
        if np.sqrt(np.mean(y * y)) < 1e-4 or np.sqrt(np.mean(x * x)) < 1e-4:
            continue                                 # silencio: nao da para medir aqui
        d, conf = atraso(x, y, sr)
        if conf < 8:
            continue
        if abs(d) > 0.001:
            onde = _t("começo") if p == 0 else _t("fim")
            raise ErroConferencia(_t("O som do %s do trecho ficou %+.1f ms fora do lugar em relação ao filme.") %
                                  (onde, d * 1000))
        medidos.append(d)
    if medidos:
        linhas.append(_t("Conferido: o som (%s) está no mesmo lugar que no filme (%s; diferença máxima %.2f ms).")
                      % (fluxo.codec, _t("começo e fim") if len(medidos) > 1 else _t("começo"),
                         max(abs(d) for d in medidos) * 1000))
    else:
        linhas.append(_t("O som do trecho é quase silêncio: a sincronia foi conferida só pelos horários."))
    return linhas


def _quadros_cinza(ferr, cmd_entrada, filtro, cancelar=None, w=64, h=36):
    """Quadros pequenos em cinza (float32) e o horario de cada um, de um comando de entrada + filtro de video."""
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "info"] + cmd_entrada + \
          ["-vf", (filtro + "," if filtro else "") + "scale=%d:%d:flags=area,format=gray,showinfo" % (w, h),
           "-an", "-sn", "-dn", "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "pipe:1"]
    partes = []
    rc, err = executar(cmd, partes.append, cancelar)
    if rc != 0:
        raise ErroConferencia(_t("Não consegui decodificar as imagens para conferir:\n%s") %
                              "\n".join(l for l in err.splitlines() if "showinfo" not in l)[-1500:])
    dados = b"".join(partes)
    n = len(dados) // (w * h)
    qs = np.frombuffer(dados[:n * w * h], np.uint8).reshape(n, h, w).astype(np.float32)
    ts = [float(x) for x in re.findall(r"pts_time:\s*(-?[\d.]+)", err)]
    return qs, (ts + [None] * n)[:n]


def comparar_alinhamento(saida, ref, tempos_saida, tempos_ref, fd):
    """
    Os quadros `saida` (do arquivo novo) devem ser os de `ref` (do filme, pelo mesmo caminho de filtros) no MESMO
    horario. Mede a diferenca media com deslocamentos de -3 a +3 quadros: o certo (0) tem de ser claramente o menor.
    Devolve (deslocamento, conclusivo). deslocamento 0 = alinhado.
    """
    if not len(saida) or not len(ref):
        return None, False
    tr = np.array([t if t is not None else np.nan for t in tempos_ref])
    difs = {}
    for s in range(-3, 4):
        d = []
        for q, t in zip(saida, tempos_saida):
            if t is None:
                continue
            i = int(np.nanargmin(np.abs(tr - (t + s * fd))))
            if abs(tr[i] - (t + s * fd)) > fd * 0.5:
                continue
            d.append(float(np.mean(np.abs(q - ref[i]))))
        if len(d) >= max(2, len(saida) // 2):
            difs[s] = float(np.mean(d))
    if 0 not in difs or len(difs) < 3:
        return None, False
    melhor = min(difs, key=difs.get)
    outros = [v for k, v in difs.items() if k != 0]
    if melhor == 0:
        return 0, min(outros) > 1.4 * difs[0] + 0.4
    if difs[melhor] < 0.7 * difs[0] - 0.4:
        return melhor, True
    return 0, False


# ----------------------------------------------------------------- MP4 para editar no celular (recodificado)
def quadros_exatos(ferr, filme, S, E, cancelar=None):
    """
    Os limites exatos do trecho em quadros de verdade (pela lista de pacotes do video): S' = inicio do quadro que
    esta na tela em S; E' = inicio do primeiro quadro em E ou depois (um fim no meio de um quadro inclui o quadro).
    Devolve (S', E', duracao_do_quadro).
    """
    v = filme.video
    S, E = frac(S), frac(E)
    tb = v.tb

    def pts(a, b):
        pk = ler_pacotes(ferr, filme.caminho, max(0.0, a), b, fluxo=v.idx, cancelar=cancelar).get(v.idx, [])
        return sorted(Fraction(p.pts) * tb for p in pk if p.pts is not None)
    if float(E - S) < 8:
        ts = pts(float(S) - 3, float(E) + 3)
        ts_e = ts
    else:
        ts = pts(float(S) - 3, float(S) + 3)
        ts_e = pts(float(E) - 3, float(E) + 3)
    if not ts or not ts_e:
        raise ErroCorte(_t("Não achei os quadros do vídeo em volta do trecho."))
    meio = tb / 2
    antes = [t for t in ts if t <= S + meio]
    s1 = antes[-1] if antes else ts[0]
    fd = 1 / fps_exato(v, ts_e)
    depois = [t for t in ts_e if t >= E - meio]
    e1 = depois[0] if depois else ts_e[-1] + fd
    if e1 <= s1:
        raise ErroCorte(_t("O trecho é curto demais (nenhum quadro inteiro)."))
    return s1, e1, fd


_FPS_COMUNS = (Fraction(24000, 1001), Fraction(24), Fraction(25), Fraction(30000, 1001), Fraction(30),
               Fraction(48000, 1001), Fraction(48), Fraction(50), Fraction(60000, 1001), Fraction(60),
               Fraction(15000, 1001), Fraction(15), Fraction(12), Fraction(120000, 1001), Fraction(120))


def fps_exato(v, ts=None):
    """
    Quadros por segundo exatos (23,976 = 24000/1001): o do ffprobe, encostado no valor padrao mais perto. Os horarios
    do MKV sao arredondados ao milissegundo, entao a distancia entre quadros (41 ou 42 ms) nao serve para isso.
    ts: horarios de quadros seguidos, para conferir (se nao baterem, vale a mediana deles).
    """
    cand = [x for x in (v.fps_real, v.fps) if x]
    medido = None
    if ts is not None and len(ts) > 4:
        dif = sorted(float(b - a) for a, b in zip(ts, ts[1:]) if b > a)
        if dif:
            medido = (len(ts) - 1) / float(ts[-1] - ts[0]) if ts[-1] > ts[0] else None
    for f in cand + ([Fraction(medido).limit_denominator(1001)] if medido else []):
        for exato in _FPS_COMUNS:
            if abs(float(f) - float(exato)) < 0.005 * float(exato):
                if medido is None or abs(float(exato) - medido) < 0.02 * float(exato):
                    return exato
    if medido:
        return Fraction(medido).limit_denominator(1001)
    return Fraction(cand[0]) if cand else Fraction(25)


def detectar_entrelacamento(ferr, filme, a, b, cancelar=None):
    """
    'progressivo', 'ivtc' (filme com telecine 3:2 em NTSC) ou 'desentrelacar' (video entrelacado de verdade: VHS,
    TV). Usa o filtro idet dentro do trecho (adaptado do EternalFanEdit: aqui o telecine so e assumido se o idet
    vir os campos repetidos do 3:2, porque videoclipe gravado da TV e entrelacado de verdade e nao pode perder
    quadros).
    """
    v = filme.video
    if v is None:
        return "progressivo"
    # so pergunta ao idet quando a faixa diz que e entrelacada, ou quando e SD sem dizer nada (DVD, captura): o
    # idet confunde imagem progressiva com bordas fortes em movimento com entrelacada
    sd = v.altura <= 576
    if not (v.entrelacado or (sd and v.ordem_campos in ("", "unknown")) or
            v.codec in ("mpeg2video", "mpeg1video", "dvvideo")):
        return "progressivo"
    dur = float(b - a)
    pontos = [float(a)] if dur < 30 else [float(a) + dur * f for f in (0.1, 0.45, 0.8)]
    tff = bff = prog = rep = quadros = 0
    for t in pontos:
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "info", "-copyts", "-seek_timestamp", "1",
               "-ss", _dec(max(0.0, t), 3), "-i", filme.caminho, "-map", "0:%d" % v.idx, "-frames:v", "240",
               "-an", "-sn", "-dn", "-vf", "idet", "-f", "null", "-"]
        rc, err = executar(cmd, None, cancelar)
        m = re.findall(r"Multi frame detection:\s*TFF:\s*(\d+)\s*BFF:\s*(\d+)\s*Progressive:\s*(\d+)", err)
        if m:
            x, y, z = (int(k) for k in m[-1])
            tff, bff, prog = tff + x, bff + y, prog + z
            quadros += x + y + z
        r = re.findall(r"Repeated Fields:\s*Neither:\s*(\d+)\s*Top:\s*(\d+)\s*Bottom:\s*(\d+)", err)
        if r:
            rep += int(r[-1][1]) + int(r[-1][2])
    total = tff + bff + prog
    if total == 0:
        return "desentrelacar" if v.entrelacado else "progressivo"
    if (tff + bff) / total < 0.25:
        return "progressivo"
    if abs(float(v.fps or 0) - 29.97) < 0.05 and quadros and rep / quadros > 0.12:
        return "ivtc"
    return "desentrelacar"


def filtro_entrelacamento(modo):
    """ivtc: devolve os 23,976 quadros do filme. desentrelacar: um quadro por campo (29,97i vira 59,94p, nada do
    movimento se perde)."""
    if modo == "ivtc":
        return "fieldmatch=order=auto:combmatch=full,yadif=deint=interlaced,decimate"
    if modo == "desentrelacar":
        return "bwdif=mode=send_field:parity=auto:deint=all"
    return ""


def area_ativa(ferr, filme, a, b, cancelar=None, limite=0.1):
    """
    A imagem sem as barras pretas (x, y, w, h), medida dentro do trecho (cropdetect em ate 6 pontos; fica a uniao,
    para uma cena escura nao "encolher" a imagem). Do EternalFanEdit.
    """
    v = filme.video
    dur = float(b - a)
    n = 1 if dur < 4 else min(6, max(2, int(dur // 5)))
    tempos = [float(a) + dur * (k + 0.5) / n for k in range(n)]
    caixas = []
    for t in tempos:
        cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "info", "-copyts", "-seek_timestamp", "1",
               "-ss", _dec(max(0.0, t), 3), "-i", filme.caminho, "-map", "0:%d" % v.idx, "-frames:v", "12",
               "-an", "-sn", "-dn", "-vf", "cropdetect=limit=%g:round=2:reset=0" % limite, "-f", "null", "-"]
        rc, err = executar(cmd, None, cancelar)
        achados = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", err)
        if achados:
            w, h, x, y = (int(k) for k in achados[-1])
            if w >= 16 and h >= 16:
                caixas.append((x, y, w, h))
    W, H = v.largura, v.altura
    if not caixas:
        return (0, 0, W, H)
    x0, y0 = min(c[0] for c in caixas), min(c[1] for c in caixas)
    x1, y1 = max(c[0] + c[2] for c in caixas), max(c[1] + c[3] for c in caixas)
    if x0 <= max(4, W // 100):
        x0 = 0
    if W - x1 <= max(4, W // 100):
        x1 = W
    if y0 <= max(4, H // 100):
        y0 = 0
    if H - y1 <= max(4, H // 100):
        y1 = H
    x0, y0 = x0 // 2 * 2, y0 // 2 * 2
    return (x0, y0, (x1 - x0) // 2 * 2, (y1 - y0) // 2 * 2)


def tamanho_saida(largura, altura, sar, caixa):
    """
    Tamanho final com pixel quadrado, cabendo na caixa (1920x1080, 1280x720 ou None = sem reduzir), sem nunca
    aumentar. Um DVD 4:3 (720x480) sai 640x480; um UHD 2,39:1 sai 1920x804.
    """
    dw = largura * float(sar or 1)
    dh = float(altura)
    k = 1.0
    if caixa is not None:
        bw, bh = caixa if dw >= dh else (caixa[1], caixa[0])
        k = min(1.0, bw / dw, bh / dh)
    w = max(2, int(round(dw * k / 2)) * 2)
    h = max(2, int(round(dh * k / 2)) * 2)
    return w, h


def filtro_tela(video, w, h, ferr=None, rapido=False):
    """
    Converte a imagem para o tamanho w x h e, se for HDR (PQ ou HLG, como um UHD), para SDR BT.709 (tone mapping,
    do EternalFanEdit): sem isso a imagem fica lavada no celular. O tamanho muda ANTES do tone mapping (no mesmo
    zscale): numa imagem 4K e 4x menos conta. Devolve None se a imagem e HDR e este FFmpeg nao tem o zscale.
    """
    filtro = "spline36" if not rapido else "bilinear"
    if video is not None and video.hdr():
        if ferr is not None and not (tem_filtro(ferr, "zscale") and tem_filtro(ferr, "tonemap")):
            return None
        tin = "arib-std-b67" if video.cor_transferencia == "arib-std-b67" else "smpte2084"
        matriz = video.cor_matriz if video.cor_matriz in ("bt2020nc", "bt2020c") else "bt2020nc"
        return ("zscale=w=%d:h=%d:f=%s:tin=%s:pin=bt2020:min=%s:rin=tv:t=linear:npl=100,format=gbrpf32le,"
                "zscale=p=bt709,tonemap=tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
                % (w, h, filtro, tin, matriz))
    return "scale=%d:%d:flags=%s,format=yuv420p" % (w, h, "lanczos" if not rapido else "fast_bilinear")


def _cores_saida(v):
    """Etiquetas de cor do MP4: BT.709 (HD e o HDR convertido); num SD sem etiqueta, BT.601 (como o DVD)."""
    if v.hdr() or v.altura > 576:
        return ["-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
    m = v.cor_matriz if v.cor_matriz in ("smpte170m", "bt470bg", "bt709") else "smpte170m"
    p = v.cor_primarias if v.cor_primarias in ("smpte170m", "bt470bg", "bt709") else \
        ("bt470bg" if v.altura == 576 else "smpte170m")
    return ["-colorspace", m, "-color_primaries", p, "-color_trc", "bt709", "-color_range", "tv"]


@dataclass
class PlanoCelular:
    s1: Fraction                 # primeiro quadro (tempo do filme)
    e1: Fraction                 # fim do ultimo quadro (exclusivo)
    fd: Fraction                 # duracao de um quadro do filme
    quadros: int                 # quadros do filme no trecho
    quadros_saida: int           # quadros do MP4 (desentrelacado por campo: o dobro; telecine desfeito: 4/5)
    fps_saida: Fraction
    entrelacamento: str
    area: tuple                  # (x, y, w, h) da imagem usada
    tamanho: tuple               # (w, h) do MP4
    audio: Fluxo
    filtro_v: str                # do primeiro quadro em diante (sem o trim)
    hw: bool = True
    f_ent: str = ""              # desentrelacamento (vem antes do trim: ve os quadros de antes)

    def linhas(self):
        L = [_t("Recodificado para o celular (H.264 + AAC): começa EXATAMENTE em %s e termina em %s (%d quadros, %s).")
             % (fmt_tempo(self.s1), fmt_tempo(self.e1), self.quadros, fmt_duracao(self.e1 - self.s1)),
             _t("  imagem %dx%d (pixel quadrado), %s quadros/s%s") % (
                 self.tamanho[0], self.tamanho[1], ("%.3f" % float(self.fps_saida)).replace(".", VIRGULA),
                 {"ivtc": _t("; telecine 3:2 desfeito (os quadros originais do filme)"),
                  "desentrelacar": _t("; desentrelaçado (um quadro por campo: nada do movimento se perde)")}.get(
                     self.entrelacamento, ""))]
        return L


def planejar_celular(ferr, filme, S, E, opcoes, cancelar=None, msg=None):
    msg = msg or (lambda *_: None)
    v = filme.video
    if v is None:
        raise ErroCorte(_t("O MP4 para celular precisa de um vídeo (este arquivo só tem som)."))
    if not tem_encoder(ferr, "libx264"):
        raise ErroCorte(_t("Este FFmpeg não tem o libx264 (o codificador H.264). Instale o FFmpeg do gyan.dev "
                        "(winget install Gyan.FFmpeg)."))
    s1, e1, fd = quadros_exatos(ferr, filme, S, E, cancelar)
    n = int(round((e1 - s1) / fd))
    modo = opcoes.get("entrelacamento") or detectar_entrelacamento(ferr, filme, s1, e1, cancelar)
    fps = Fraction(1) / fd
    if modo == "ivtc":
        fps_s, n_s = fps * Fraction(4, 5), int(round(n * 4 / 5))
    elif modo == "desentrelacar":
        fps_s, n_s = fps * 2, n * 2
    else:
        fps_s, n_s = fps, n
    if opcoes.get("bordas", True):
        msg(_t("Medindo as barras pretas dentro do trecho..."))
        area = area_ativa(ferr, filme, s1, e1, cancelar)
    else:
        area = (0, 0, v.largura, v.altura)
    caixa = CELULAR_CAIXAS.get(str(opcoes.get("altura", "1080")), (1920, 1080))
    w, h = tamanho_saida(area[2], area[3], v.sar, caixa)
    filtros = []
    f_ent = filtro_entrelacamento(modo)
    if area != (0, 0, v.largura, v.altura):
        filtros.append("crop=%d:%d:%d:%d" % (area[2], area[3], area[0], area[1]))
    tela = filtro_tela(v, w, h, ferr)
    if tela is None:
        raise ErroCorte(_t("Este vídeo é HDR e este FFmpeg não tem o filtro zscale para converter para SDR (sem isso a "
                        "imagem fica lavada no celular). Use o FFmpeg do gyan.dev (winget install Gyan.FFmpeg)."))
    filtros += [tela, "setsar=1"]
    fa = audio_escolhido(filme, opcoes.get("audio"), opcoes.get("incluir"))
    pc = PlanoCelular(s1=s1, e1=e1, fd=fd, quadros=n, quadros_saida=n_s, fps_saida=fps_s, entrelacamento=modo,
                      area=area, tamanho=(w, h), audio=fa, filtro_v=",".join(filtros),
                      hw=bool(opcoes.get("hwaccel", True)), f_ent=f_ent)
    return pc


def _vf_celular(pc, a, b, origem):
    """Filtro de video de a a b s do filme (horarios -copyts), com o zero em `origem`."""
    meio = Fraction(1, 2000)
    partes = [pc.f_ent] if pc.f_ent else []          # o desentrelacamento ve os quadros de antes (contexto)
    partes += ["trim=start=%s:end=%s" % (_dec(a - meio, 6), _dec(b - meio, 6)),
               "setpts=PTS-%s/TB" % _dec(origem, 6), pc.filtro_v]
    return ",".join(partes)


def comando_celular(ferr, filme, pc, saida, crf=18, preset="medium"):
    v = filme.video
    g = max(1, int(round(float(pc.fps_saida))))      # um quadro-chave por segundo: editar e voltar fica leve
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-y", "-nostats", "-progress", "pipe:1"]
    cmd += args_hwaccel(ferr, pc.hw)
    cmd += ["-copyts", "-seek_timestamp", "1"]
    if float(pc.s1) - 5 > 0:
        cmd += ["-ss", _dec(float(pc.s1) - 5, 3)]
    cmd += ["-i", filme.caminho]
    fc = "[0:%d]%s[v]" % (v.idx, _vf_celular(pc, pc.s1, pc.e1, pc.s1))
    if pc.audio is not None:
        fc += ";" + _af_aac(pc.audio, pc.s1, pc.e1) + "[a]"
    cmd += ["-filter_complex", fc, "-map", "[v]"]
    if pc.audio is not None:
        cmd += ["-map", "[a]"]
    cmd += ["-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-g", str(g), "-fps_mode", "cfr", "-r", "%d/%d" % (pc.fps_saida.numerator, pc.fps_saida.denominator)]
    cmd += _cores_saida(v)
    if pc.audio is not None:
        cmd += ["-c:a", "aac", "-b:a", "%dk" % AAC_KBPS]
        if pc.audio.idioma:
            cmd += ["-metadata:s:a:0", "language=" + pc.audio.idioma]
    cmd += ["-to", _dec(float(pc.e1 - pc.s1) + 1, 3),
            "-map_metadata", "-1", "-map_chapters", "-1",
            "-metadata", _t("comment=EternalCut %s · %s · %s a %s") % (VERSAO_NUCLEO, os.path.basename(filme.caminho),
                                                                fmt_tempo(pc.s1), fmt_tempo(pc.e1)),
            "-movflags", "+faststart", "-f", "mp4", saida]
    return cmd


def _progresso_tempo(prog, total):
    sobra = [b""]

    def ler(dados):
        partes = (sobra[0] + dados).split(b"\n")
        sobra[0] = partes.pop()
        for l in partes:
            if l.startswith(b"out_time_us=") and prog and total > 0:
                try:
                    prog(min(1.0, max(0.0, int(l.split(b"=")[1]) / 1e6 / total)))
                except ValueError:
                    pass
    return ler


def conferir_celular(ferr, filme, pc, arquivo, cancelar=None, prog=None):
    """
    A conferencia do MP4 recodificado (adaptada do Exportar_para_o_site.bat e do EternalDub):
      1. H.264 + AAC, do tamanho certo; 2. o numero de quadros e a duracao do som; 3. decodifica o arquivo INTEIRO
      sem nenhum erro; 4. a imagem do comeco e do fim e a do filme no mesmo instante (nenhum quadro a mais ou a
      menos); 5. o som esta no mesmo lugar que no filme (no comeco e no fim).
    """
    L = []
    novo = sondar(arquivo, ferr)
    vn = novo.video
    if vn is None or vn.codec != "h264" or vn.pix_fmt != "yuv420p":
        raise ErroConferencia(_t("O vídeo do MP4 não saiu em H.264 4:2:0 (%s %s).") % (vn and vn.codec, vn and vn.pix_fmt))
    if (vn.largura, vn.altura) != tuple(pc.tamanho):
        raise ErroConferencia(_t("O vídeo saiu %dx%d; devia ser %dx%d.") % (vn.largura, vn.altura, *pc.tamanho))
    if pc.audio is not None and (len(novo.audios) != 1 or novo.audios[0].codec != "aac"):
        raise ErroConferencia(_t("O MP4 devia ter uma faixa de áudio AAC."))
    # 2. quadros
    rc, saida, err = _rodar_texto([ferr.ffprobe, "-v", "error", "-select_streams", "v:0", "-count_packets",
                                   "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", arquivo], cancelar)
    try:
        nq = int(saida.strip().split(",")[0])
    except ValueError:
        raise ErroConferencia(_t("Não consegui contar os quadros do MP4: %s") % err.strip())
    tol = 0 if pc.entrelacamento == "progressivo" else 2
    if abs(nq - pc.quadros_saida) > tol:
        raise ErroConferencia(_t("O MP4 tem %d quadros; o trecho tem %d.") % (nq, pc.quadros_saida))
    L.append(_t("Conferido: %d quadros (%s), imagem %dx%d H.264.") % (nq, fmt_duracao(pc.e1 - pc.s1), vn.largura,
                                                                   vn.altura))
    if prog:
        prog(0.1)
    # 3. decodifica tudo
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error", "-i", arquivo, "-map", "0", "-f", "null", "-"]
    rc, err = executar(cmd, None, cancelar)
    erros = [l for l in err.splitlines() if l.strip()]
    if rc != 0 or erros:
        raise ErroConferencia(_t("O MP4 não decodifica sem erros:\n%s") % "\n".join(erros[:8]))
    L.append(_t("Conferido: o MP4 decodifica inteiro sem nenhum erro."))
    if prog:
        prog(0.5)
    # 4. imagem: comeco e fim
    fd_s = float(1 / pc.fps_saida)
    k = 8
    dur = float(pc.e1 - pc.s1)
    pontas = [(_t("começo"), 0.0)]
    if dur > 2 * k * fd_s + 1:
        pontas.append(("fim", dur - k * fd_s))
    conclusivos = 0
    for nome, t in pontas:
        ent_n = ["-copyts", "-seek_timestamp", "1"] + (["-ss", _dec(max(0.0, t - 0.5), 3)] if t > 0.5 else []) + \
                ["-i", arquivo, "-map", "0:v:0"]
        qn, tn = _quadros_cinza(ferr, ent_n, "select='between(t\\,%s\\,%s)'" % (_dec(t - fd_s / 2, 6),
                                                                             _dec(t + (k - 0.5) * fd_s, 6)), cancelar)
        a = pc.s1 + frac(t) - 4 * pc.fd
        b = pc.s1 + frac(t) + (k + 4) * pc.fd
        ini = float(a) - 5
        ent_r = args_hwaccel(ferr, pc.hw) + ["-copyts", "-seek_timestamp", "1"] + \
            (["-ss", _dec(ini, 3)] if ini > 0 else []) + ["-i", filme.caminho, "-map", "0:%d" % filme.video.idx]
        qr, tr = _quadros_cinza(ferr, ent_r, _vf_celular(pc, max(Fraction(0), a), b, pc.s1), cancelar)
        desl, ok = comparar_alinhamento(qn, qr, tn, tr, fd_s)
        if desl is None:
            continue
        if desl != 0 and ok:
            raise ErroConferencia(_t("A imagem do %s do MP4 está %+d quadro(s) fora do lugar em relação ao filme.")
                                  % (nome, desl))
        conclusivos += 1 if ok else 0
    L.append(_t("Conferido: a imagem do começo%s é a do filme no mesmo instante (nenhum quadro a mais ou a menos).")
             % (_t(" e do fim") if len(pontas) > 1 else "") if conclusivos else
             _t("A imagem do começo e do fim é parada demais para medir quadro a quadro: conferida pelos horários."))
    if prog:
        prog(0.75)
    # 5. som
    if pc.audio is not None:
        L += conferir_audio(ferr, filme, pc.audio, pc.s1, pc.e1, arquivo, 0, 0.0, cancelar)
    return L


def cortar_celular(ferr, filme, S, E, saida, opcoes=None, msg=None, prog=None, cancelar=None):
    """
    Grava o trecho [S, E) num MP4 para editar no celular: H.264 (CRF 18), AAC estereo, corte no quadro exato, HDR
    convertido para SDR, entrelacado desentrelacado, pixel quadrado, barras pretas tiradas (opcoes["bordas"]),
    faststart. opcoes: audio (pos), altura ("1080", "720", "original"), bordas, crf, preset, hwaccel.
    Confere o resultado (conferir_celular) antes de dar o nome final.
    """
    opcoes = dict(opcoes or {})
    msg = msg or (lambda *_: None)
    t_ini = time.monotonic()
    if os.path.abspath(saida) == os.path.abspath(filme.caminho):
        raise ErroCorte(_t("O trecho não pode ser gravado por cima do próprio filme."))
    etapa = _etapas(prog)
    msg(_t("Achando os quadros exatos do começo e do fim..."))
    pc = planejar_celular(ferr, filme, S, E, opcoes, cancelar, msg)
    for l in pc.linhas():
        msg(l)
    if pc.area != (0, 0, filme.video.largura, filme.video.altura):
        msg(_t("  barras pretas tiradas: fica a imagem de %dx%d (de %dx%d)") % (pc.area[2], pc.area[3],
                                                                        filme.video.largura, filme.video.altura))
    if filme.video.hdr():
        msg(_t("  HDR convertido para SDR (BT.709), para as cores ficarem certas no celular"))
    if pc.audio is not None:
        msg(_t("  áudio: %s → AAC %d kb/s estéreo, cortado na mesma amostra do primeiro quadro") % (pc.audio.rotulo(),
                                                                                             AAC_KBPS))
    else:
        msg(_t("  sem áudio"))
    pasta = os.path.dirname(os.path.abspath(saida)) or "."
    os.makedirs(pasta, exist_ok=True)
    dur = float(pc.e1 - pc.s1)
    _espaco(pasta, int(dur * (pc.tamanho[0] * pc.tamanho[1] * float(pc.fps_saida) * 0.25 / 8 + 40000)))
    parcial = nome_parcial(saida)
    crf, preset = int(opcoes.get("crf", 18)), str(opcoes.get("preset", "medium"))
    msg(_t("Gravando (recodificando em H.264, CRF %d)...") % crf)
    cmd = comando_celular(ferr, filme, pc, parcial, crf, preset)
    try:
        _gravar(ferr, cmd, parcial, _progresso_tempo(etapa(2, 80), dur), cancelar,
                _t("O FFmpeg não conseguiu gravar o MP4"))
    except ErroCorte:
        if not pc.hw or not args_hwaccel(ferr, True):
            raise
        msg(_t("A placa de vídeo falhou; gravando de novo sem ela..."))
        hwaccel_falhou(ferr)
        pc.hw = False
        cmd = comando_celular(ferr, filme, pc, parcial, crf, preset)
        _gravar(ferr, cmd, parcial, _progresso_tempo(etapa(2, 80), dur), cancelar,
                _t("O FFmpeg não conseguiu gravar o MP4"))

    def conferir():
        msg(_t("Conferindo o MP4 (quadros, decodificação inteira, imagem e som do começo e do fim)..."))
        return conferir_celular(ferr, filme, pc, parcial, cancelar, etapa(80, 99))
    linhas = _entregar(parcial, saida, conferir)
    if prog:
        prog(100)
    return Resultado(saida=saida, plano=None, linhas=pc.linhas() + linhas, segundos=time.monotonic() - t_ini,
                     formato="celular", v0=pc.s1, vfim=pc.e1, quadros=pc.quadros)


# ----------------------------------------------------------------- previas para a interface
def indice_video(ferr, caminho, idx, t0, t1, cancelar=None):
    """Quadros de video de [t0, t1]: lista de (inicio_s, duracao_s, chave) em ordem de exibicao."""
    pk = ler_pacotes(ferr, caminho, max(0.0, t0), t1, fluxo=idx, cancelar=cancelar).get(idx, [])
    return pk


PREVIA_HW = True          # usar a placa de video nas previas (Opcoes)


def _filtros_previa(ferr, filme, w, h, rapido, campo=None):
    """
    Filtros da imagem de previa: desentrelacar, tamanho certo, pixel quadrado e, se for HDR, convertido para SDR.
    campo (0 = o primeiro no tempo, 1 = o segundo): num video entrelacado, mostra SO esse campo do quadro (esticado).
    O desentrelacador (yadif) mistura os quadros vizinhos: no ultimo quadro antes de um corte aparecia um pouco do
    quadro seguinte. Para conferir um quadro exato (a previa parada), o campo sozinho e o retrato fiel.
    """
    v = filme.video
    filtros = []
    if v.entrelacado:
        if campo is None:
            filtros.append("yadif=mode=0:parity=-1:deint=1")
        else:
            filtros += ["separatefields", "select='eq(n,%d)'" % (1 if campo else 0)]
    tela = filtro_tela(v, w, h, ferr, rapido=True) if v.hdr() else None
    filtros.append(tela if tela else "scale=%d:%d:flags=%s" % (w, h, "fast_bilinear" if rapido else "bicubic"))
    filtros.append("setsar=1")
    return filtros


# Formatos sem indice em que a busca exata do FFmpeg (-ss com -seek_timestamp) nao e confiavel: num MPEG-PS ela
# devolveu o quadro 7 a 15 quadros DEPOIS do pedido (EternalCut 1.2). Nesses, pula com folga e escolhe o quadro pelo
# horario dele (-copyts: o horario do proprio arquivo).
FORMATOS_BUSCA_INEXATA = ("mpeg", "mpegts", "mpegvideo", "vob", "mpegps", "avi", "h264", "hevc", "m4v")


def busca_inexata(filme):
    return any(f in FORMATOS_BUSCA_INEXATA for f in (filme.formato or "").split(","))


def _args_busca(filme, t, fd, margem):
    """Entrada (-ss e afins) e filtro de selecao para comecar EXATAMENTE no quadro que comeca em t."""
    t = max(0.0, float(t))
    if not busca_inexata(filme):
        return ["-copyts", "-seek_timestamp", "1", "-ss", _dec(t, 6)], []
    ini = (filme.inicio or 0.0)
    pre = ["-copyts", "-seek_timestamp", "1"]
    if t - margem > ini + 1.0:
        pre += ["-noaccurate_seek", "-ss", _dec(t - margem, 3)]
    return pre, ["select='gte(t,%s)'" % _dec(t - fd / 3, 6)]


def quadro_png(ferr, filme, t, largura=640, cancelar=None, campo=0):
    """
    PNG do quadro que comeca em t (ou o primeiro depois de t), ja na proporcao certa da tela. Num video entrelacado,
    so o campo `campo` (0 = o primeiro no tempo) do quadro, sem misturar com os quadros vizinhos.
    """
    v = filme.video
    if v is None:
        return b""
    alt = int(round(largura / (v.dar or (v.largura / max(1, v.altura)) or 16 / 9) / 2)) * 2
    fd = 1.0 / float(v.fps or 25)
    for margem in ((4.0, 15.0) if busca_inexata(filme) else (0.0,)):
        entrada, sel = _args_busca(filme, t, fd, margem)
        filtros = sel + _filtros_previa(ferr, filme, largura, max(2, alt), False, campo)
        for hw in ((True, False) if args_hwaccel(ferr, PREVIA_HW) else (False,)):
            cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error"] + args_hwaccel(ferr, hw) + entrada + \
                  ["-i", filme.caminho, "-map", "0:%d" % v.idx, "-an", "-sn", "-dn", "-frames:v", "1",
                   "-vf", ",".join(filtros), "-f", "image2pipe", "-c:v", "png", "pipe:1"]
            partes = []
            executar(cmd, partes.append, cancelar)
            png = b"".join(partes)
            if png:
                return png
            if hw:
                hwaccel_falhou(ferr)                # a placa nao deu conta: as proximas previas vao sem ela
    return b""


def tamanho_previa(filme, largura=480):
    v = filme.video
    if v is None:
        return largura, int(largura * 9 / 16) // 2 * 2
    alt = int(round(largura / (v.dar or (v.largura / max(1, v.altura)) or 16 / 9) / 2)) * 2
    return largura, max(2, alt)


def comando_video_previa(ferr, filme, t, largura=480, fps=12):
    """
    Video para acompanhar o som enquanto toca: quadros RGB pequenos, `fps` por segundo, a partir de t. Num UHD a
    placa de video decodifica (se puder) e o filtro de desbloqueio e pulado: a previa acompanha o som em tempo real.
    """
    v = filme.video
    w, h = tamanho_previa(filme, largura)
    filtros = ["fps=fps=%d:start_time=0" % fps] + _filtros_previa(ferr, filme, w, h, True)   # quadro i = t + i/fps
    if v.entrelacado:                                # desentrelacar antes de jogar quadros fora
        filtros.remove("yadif=mode=0:parity=-1:deint=1")
        filtros.insert(0, "yadif=mode=0:parity=-1:deint=1")
    if busca_inexata(filme):
        # MPEG-PS e afins: pula com folga e corta pelo horario (-copyts); o fps volta a contar a partir de t
        entrada, sel = _args_busca(filme, t, 1.0 / float(v.fps or 25), 4.0)
        filtros = sel + ["setpts=PTS-%s/TB" % _dec(max(0.0, float(t)), 6)] + filtros
        return [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error"] + args_hwaccel(ferr, PREVIA_HW) + \
               ["-skip_loop_filter", "all"] + entrada + ["-i", filme.caminho, "-map", "0:%d" % v.idx, "-an", "-sn",
                                                         "-dn", "-vf", ",".join(filtros), "-f", "rawvideo",
                                                         "-pix_fmt", "rgb24", "pipe:1"], (w, h)
    return [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error"] + args_hwaccel(ferr, PREVIA_HW) + \
           ["-skip_loop_filter", "all", "-seek_timestamp", "1", "-ss", _dec(max(0.0, float(t)), 6), "-i",
            filme.caminho, "-map", "0:%d" % v.idx, "-an", "-sn", "-dn", "-vf", ",".join(filtros), "-f", "rawvideo",
            "-pix_fmt", "rgb24", "pipe:1"], (w, h)


def comando_audio_previa(ferr, filme, pos, t, sr=48000):
    """Som da faixa de audio `pos` a partir de t (s, tempo do filme): estereo, 16 bits, `sr` Hz."""
    a = filme.audios[pos]
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error"]
    if a.codec == "dts":
        cmd += ["-core_only", "1"]
    # -seek_timestamp 1 -ss t: o tempo e o do filme (sem somar o inicio do arquivo) e o FFmpeg corta o som
    # exatamente em t; first_pts=0 completa com silencio se o som comecar depois. Amostra 0 = tempo t.
    return cmd + ["-seek_timestamp", "1", "-ss", _dec(max(0.0, float(t)), 6), "-i", filme.caminho,
                  "-map", "0:%d" % a.idx, "-vn", "-sn", "-dn", "-af", "aresample=async=1:first_pts=0",
                  "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"]


# ----------------------------------------------------------------- onda (para desenhar)
def _chave_onda(caminho, identidade=""):
    st = os.stat(caminho)
    base = "%s|%d|%d|onda-v2|%s" % (os.path.abspath(caminho), st.st_size, int(st.st_mtime), identidade)
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


class OndaFilme:
    """
    A onda de TODAS as faixas de audio de um filme (min/max a cada 10 ms), lida aos pedacos e em qualquer ordem:
    `lido` marca o que ja foi lido. Fica guardada no cache como esta (fechar e abrir de novo continua dali). A chave
    do cache inclui a versao do FFmpeg (outra versao pode decodificar o comeco das faixas de outro jeito).
    """

    def __init__(self, filme, identidade=""):
        self.caminho = filme.caminho
        self.n = int(np.ceil(round(max(0.0, filme.fim()) * PONTOS_POR_S, 6)))
        self.k = len(filme.audios)
        self.env = np.zeros((self.k, self.n, 2), np.float16)
        self.lido = np.zeros((self.k, self.n), bool)
        try:
            self.chave = _chave_onda(filme.caminho, identidade)
        except OSError:
            self.chave = None
        self.mudou = False

    def gravar(self, pos, i0, env):
        i0 = int(i0)
        if i0 >= self.n or not len(env):
            return
        m = min(len(env), self.n - i0)
        self.env[pos, i0:i0 + m] = env[:m]
        self.lido[pos, i0:i0 + m] = True
        self.mudou = True

    def falta(self, pos, i0, i1):
        """Ha algum ponto nao lido em [i0, i1)?"""
        i0, i1 = max(0, int(round(i0))), min(self.n, int(round(i1)))
        return i1 > i0 and not bool(self.lido[pos, i0:i1].all())

    def fracao(self, pos):
        return float(self.lido[pos].mean()) if self.n else 1.0

    def completa(self, pos):
        return bool(self.lido[pos].all())

    def de(self, pos):
        """(env float32 (n, 2), lido (n,)) da faixa."""
        return self.env[pos].astype(np.float32), self.lido[pos].copy()

    def guardar(self):
        if self.chave is None or not self.mudou:
            return
        try:
            CACHE_DIR.mkdir(parents=True, exist_ok=True)
            final = CACHE_DIR / (self.chave + ".npz")
            tmp = CACHE_DIR / (self.chave + ".parcial.npz")
            np.savez(tmp, env=self.env, lido=np.packbits(self.lido, axis=1), n=np.array([self.n, self.k]))
            os.replace(tmp, final)
            self.mudou = False
        except Exception:
            pass

    @classmethod
    def carregar(cls, filme, identidade=""):
        """A onda guardada (inteira ou em parte) ou uma vazia."""
        o = cls(filme, identidade)
        if o.chave is None:
            return o
        arq = CACHE_DIR / (o.chave + ".npz")
        try:
            if arq.is_file():
                with np.load(arq) as z:
                    n, k = (int(x) for x in z["n"])
                    if (n, k) == (o.n, o.k):
                        o.env = z["env"].astype(np.float16)
                        o.lido = np.unpackbits(z["lido"], axis=1, count=n).astype(bool)
        except Exception:
            pass
        return o


def faixas_onda(filme, pos):
    """As faixas lidas juntas (uma passada pelo arquivo): todas, ate 8, sempre com a `pos`."""
    todas = list(range(len(filme.audios)))
    if len(todas) <= MAX_FAIXAS_ONDA:
        return todas
    sel = todas[:MAX_FAIXAS_ONDA]
    if pos not in sel:
        sel[-1] = pos
    return sorted(sel)


def ler_onda_regiao(ferr, filme, posicoes, T, D, cancelar=None):
    """
    A onda das faixas de audio `posicoes` em [T, T+D) s do filme, todas numa leitura so do arquivo: {pos: env}, com
    exatamente round(D*100) pontos (o ponto i cobre T + i*10 ms). Le so esse pedaco do arquivo (o -ss pula direto
    pelo indice), entao a onda de onde a pessoa esta olhando aparece logo, mesmo num remux de 60 GB.
    -copyts + atrim: a amostra 0 e o tempo T, exato, em qualquer versao do FFmpeg (o -ss sozinho perde o quadro
    de audio que cruza o ponto); 1 s lido antes aquece o decodificador. Faixa sem som ali vira silencio.
    """
    npts = int(round(float(D) * PONTOS_POR_S))
    if npts <= 0 or not posicoes:
        return {}
    n = npts * PASSO_ONDA
    T = float(T)
    fim = T + npts / PONTOS_POR_S
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error"]
    if any(filme.audios[p].codec == "dts" for p in posicoes):
        cmd += ["-core_only", "1"]
    cmd += ["-copyts", "-seek_timestamp", "1"]
    if T - 1 > 0:
        cmd += ["-ss", _dec(T - 1, 3)]
    cmd += ["-t", _dec(fim - max(0.0, T - 1) + 1, 3), "-i", filme.caminho]
    ramos = []
    for k, p in enumerate(posicoes):
        a = filme.audios[p]
        ramos.append("[0:%d]atrim=start=%s:end=%s,asetpts=PTS-%s/TB,aresample=%d:%s,aformat=sample_fmts=s16:"
                     "channel_layouts=mono,apad=whole_len=%d,atrim=end_sample=%d[o%d]"
                     % (a.idx, _dec(T, 3), _dec(fim, 3), _dec(T, 3), SR_ONDA, AF_HORARIOS.split("=", 1)[1], n, n, k))
    if len(posicoes) > 1:
        fc = ";".join(ramos) + ";" + "".join("[o%d]" % k for k in range(len(posicoes))) +              "amerge=inputs=%d[m]" % len(posicoes)
        saida = "[m]"
    else:
        fc, saida = ramos[0], "[o0]"
    cmd += ["-filter_complex", fc, "-map", saida, "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"]
    partes = []
    rc, err = executar(cmd, partes.append, cancelar, bloco=1 << 18)
    dados = b"".join(partes)
    k = len(posicoes)
    if rc != 0 or len(dados) < n * k * 2:
        raise ErroCorte(_t("Não consegui ler o áudio para desenhar a onda (%s a %s):\n%s")
                        % (fmt_tempo(T), fmt_tempo(fim), err.strip()[-1500:]))
    x = np.frombuffer(dados[:n * k * 2], "<i2").reshape(n, k)
    return {p: envelope(np.ascontiguousarray(x[:, i])) for i, p in enumerate(posicoes)}


def limpar_cache():
    n = 0
    if CACHE_DIR.exists():
        for f in list(CACHE_DIR.glob("*.npy")) + list(CACHE_DIR.glob("*.npz")):
            try:
                f.unlink()
                n += 1
            except OSError:
                pass
    return n


def envelope(pcm):
    """Minimo e maximo a cada 10 ms. Formato (N, 2) float32 entre -1 e 1."""
    n = len(pcm) // PASSO_ONDA * PASSO_ONDA
    if n == 0:
        return np.zeros((0, 2), np.float32)
    x = pcm[:n].reshape(-1, PASSO_ONDA)
    return np.stack([x.min(axis=1), x.max(axis=1)], axis=1).astype(np.float32) / 32768.0


def ler_onda(ferr, filme, pos, inicio=0.0, cancelar=None, ao_parcial=None, intervalo=0.7):
    """
    Le a faixa de audio `pos` (mono 8 kHz, so para desenhar) a partir de `inicio` s e devolve a onda (min/max a
    cada 10 ms) no tempo do filme: o ponto i cobre [i*10 ms, (i+1)*10 ms). ao_parcial(env_ate_agora, segundos)
    e chamado durante a leitura. Se cancelada, levanta Cancelado (a parte lida fica em ao_parcial).
    """
    a = filme.audios[pos]
    inicio = max(0.0, float(inicio))
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error"]
    if a.codec == "dts":
        cmd += ["-core_only", "1"]
    # -ss sempre (ate 0): com -seek_timestamp 1 o tempo e o do filme, e o que vem antes de `inicio` (inclusive
    # horarios negativos do comeco do arquivo) e cortado. Amostra 0 = tempo `inicio` do filme.
    cmd += ["-seek_timestamp", "1", "-ss", _dec(inicio, 6), "-i", filme.caminho, "-map", "0:%d" % a.idx,
            "-vn", "-sn", "-dn", "-af", "aresample=async=1:first_pts=0",
            "-ac", "1", "-ar", str(SR_ONDA), "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"]
    partes, resto = [], [b""]
    estado = {"ult": time.monotonic(), "n": 0}

    def bloco(dados):
        b = resto[0] + dados
        util = len(b) // (2 * PASSO_ONDA) * (2 * PASSO_ONDA)
        resto[0] = b[util:]
        if util:
            env = envelope(np.frombuffer(b[:util], dtype="<i2"))
            partes.append(env)
            estado["n"] += len(env)
        agora = time.monotonic()
        if ao_parcial and agora - estado["ult"] >= intervalo:
            estado["ult"] = agora
            ao_parcial(np.concatenate(partes) if partes else np.zeros((0, 2), np.float32),
                       inicio + estado["n"] / PONTOS_POR_S)
    rc, err = executar(cmd, bloco, cancelar, bloco=1 << 18)
    if rc != 0 and not partes:
        raise ErroCorte(_t("Não consegui ler o áudio para desenhar a onda:\n") + err.strip()[-1500:])
    return np.concatenate(partes) if partes else np.zeros((0, 2), np.float32)
