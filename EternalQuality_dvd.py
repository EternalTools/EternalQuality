# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_dvd.py - leitura de DVD-Video (pasta VIDEO_TS) sem libdvdnav.

O FFmpeg "essentials" (o do gyan.dev, que vem pelo winget) nao tem o demuxer `dvdvideo`. Por isso o EternalQuality le
o IFO sozinho (o formato e publico e simples) e acha, para cada TITULO do disco:

  * os CAPITULOS (PTT) - num DVD de videoclipes, cada clipe costuma ser um capitulo;
  * as CELULAS de cada capitulo, com o tempo de reproducao (BCD, com a taxa de quadros) e os SETORES (2048 bytes) onde
    o video delas esta dentro dos VTS_xx_1..9.VOB (que sao um arquivo so, cortado em pedacos de 1 GB).

Com os setores, o video de um capitulo e lido pelos BYTES EXATOS (protocolo `subfile` do FFmpeg, juntando os pedacos
de cada VOB com `concat`). Assim nao importa se os horarios do DVD recomecam a cada celula (descontinuidade de STC):
cada trecho continuo de celulas e lido por conta propria. E o mesmo vale para EXPORTAR: um capitulo copiado setor por
setor e uma copia exata do disco (e assim que os "ripadores" fazem os VOB de capitulo).

Estrutura usada (DVD-Video, VTS_xx_0.IFO):
  0x0C  ultimo setor do VTS                      0xC8  setor da tabela de capitulos (VTS_PTT_SRPT)
  0xCC  setor da tabela de PGCs (VTS_PGCI)        0x200 atributos do video (MPEG, PAL/NTSC, 4:3/16:9...)
  PGC:  +2 nº de programas, +3 nº de celulas, +4 duracao (BCD), +0xE6 mapa de programas,
        +0xE8 celulas (24 bytes: categoria, duracao, 1º setor, ..., ultimo setor), +0xEA posicao das celulas
VIDEO_TS.IFO: 0xC4 setor da tabela de titulos (TT_SRPT: 12 bytes por titulo - capitulos, VTS, titulo dentro do VTS).
"""
from __future__ import annotations

import os
import re
import struct
from dataclasses import dataclass, field
from EternalQuality_idioma import _t

SETOR = 2048
TAMANHO_MAX_VOB = 1 << 30            # os VOB de titulo tem no maximo 1 GB cada


class ErroDVD(Exception):
    pass


def _u16(d, o):
    return struct.unpack_from(">H", d, o)[0]


def _u32(d, o):
    return struct.unpack_from(">I", d, o)[0]


def _bcd(b):
    return (b >> 4) * 10 + (b & 15)


def tempo_bcd(b4):
    """4 bytes BCD (hh mm ss ff) -> (segundos, fps). Os 2 bits altos de ff dizem a taxa: 01 = 25, 11 = 29,97."""
    h, m, s, f = b4
    taxa = (f >> 6) & 3
    fps = {1: 25.0, 3: 30000.0 / 1001.0}.get(taxa, 0.0)
    quadros = _bcd(f & 0x3F)
    return _bcd(h) * 3600 + _bcd(m) * 60 + _bcd(s) + (quadros / fps if fps else 0.0), fps


@dataclass
class Celula:
    n: int                 # numero da celula na PGC (1...)
    inicio: float          # tempo no titulo (s)
    duracao: float
    setor0: int            # 1º setor (relativo ao comeco do VTS_xx_1.VOB)
    setor1: int            # ultimo setor (inclusive)
    stc: bool = False      # a celula comeca com descontinuidade de horario
    angulo: bool = False   # celula de bloco de angulos (so o 1º angulo e usado)

    @property
    def fim(self):
        return self.inicio + self.duracao


@dataclass
class Capitulo:
    n: int
    inicio: float
    duracao: float
    celulas: list = field(default_factory=list)

    @property
    def fim(self):
        return self.inicio + self.duracao


@dataclass
class Titulo:
    numero: int                 # numero do titulo no disco (1...)
    vts: int
    ttn: int                    # titulo dentro do VTS
    pasta: str                  # pasta VIDEO_TS
    duracao: float
    fps: float
    capitulos: list
    celulas: list
    vobs: list                  # [(caminho, tamanho)] dos VTS_xx_1..9.VOB
    padrao: str = ""            # PAL / NTSC
    aspecto: str = ""           # 4:3 / 16:9
    angulos: int = 1
    audios: list = field(default_factory=list)      # ["AC3 2.0 it", ...] (atributos do VTS no IFO)
    legendas: list = field(default_factory=list)    # ["fr", ...]

    @property
    def rotulo(self):
        return _t("Título %d · %d capítulo%s · %s") % (self.numero, len(self.capitulos),
                                                   "" if len(self.capitulos) == 1 else "s",
                                                   _fmt(self.duracao))

    def pedacos(self):
        """
        Trechos continuos de celulas (setores seguidos e sem descontinuidade de horario): cada um e lido como um
        arquivo so. Devolve [(t0, t1, [(setor0, setor1), ...])].
        """
        out = []
        for c in self.celulas:
            if out and not c.stc and out[-1][2][-1][1] + 1 == c.setor0 and abs(out[-1][1] - c.inicio) < 0.05:
                t0, _, faixas = out[-1]
                faixas[-1] = (faixas[-1][0], c.setor1)
                out[-1] = (t0, c.fim, faixas)
            else:
                out.append((c.inicio, c.fim, [(c.setor0, c.setor1)]))
        return out

    def faixas_bytes(self, setor0, setor1):
        """Setores [setor0, setor1] -> [(arquivo, byte_ini, byte_fim)] nos VOB fisicos (fim exclusivo)."""
        a, b = setor0 * SETOR, (setor1 + 1) * SETOR
        out, base = [], 0
        for caminho, tam in self.vobs:
            ini, fim = max(a, base), min(b, base + tam)
            if ini < fim:
                out.append((caminho, ini - base, fim - base))
            base += tam
        if not out or sum(f - i for _, i, f in out) != b - a:
            raise ErroDVD(_t("Os setores %d–%d passam do fim dos arquivos VOB deste título (VOB faltando?).")
                          % (setor0, setor1))
        return out

    def tamanho_bytes(self):
        return sum(t for _, t in self.vobs)


def _fmt(t):
    t = int(round(t))
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)


def url_subfile(faixas):
    """[(arquivo, ini, fim)] -> URL do FFmpeg que le exatamente esses bytes, em ordem."""
    partes = ["subfile,,start,%d,end,%d,,:%s" % (i, f, os.path.normpath(c)) for c, i, f in faixas]
    return partes[0] if len(partes) == 1 else "concat:" + "|".join(partes)


PROTOCOLOS = ["-protocol_whitelist", "file,concat,subfile"]


# ----------------------------------------------------------------- achar a pasta
def pasta_video_ts(caminho):
    """
    Aceita a pasta VIDEO_TS, a pasta do disco (com VIDEO_TS dentro), um .IFO/.BUP ou um VTS_xx_y.VOB que esteja
    numa pasta com os IFO. Devolve a pasta VIDEO_TS ou None.
    """
    p = os.path.abspath(caminho)
    if os.path.isfile(p):
        nome = os.path.basename(p).upper()
        if not re.match(r"^(VIDEO_TS|VTS_\d\d_\d)\.(IFO|BUP|VOB)$", nome):
            return None
        p = os.path.dirname(p)
    if not os.path.isdir(p):
        return None
    for cand in (p, os.path.join(p, "VIDEO_TS"), os.path.join(p, "video_ts")):
        if os.path.isdir(cand) and (_achar(cand, "VIDEO_TS.IFO") or _ifos_vts(cand)):
            return cand
    return None


def _achar(pasta, nome):
    """Arquivo pelo nome sem diferenciar maiusculas (o Windows nao diferencia; o Linux sim)."""
    try:
        for n in os.listdir(pasta):
            if n.upper() == nome.upper():
                return os.path.join(pasta, n)
    except OSError:
        pass
    return None


def _ifos_vts(pasta):
    try:
        return sorted(n for n in os.listdir(pasta) if re.match(r"^VTS_\d\d_0\.IFO$", n, re.I))
    except OSError:
        return []


def eh_dvd(caminho):
    return pasta_video_ts(caminho) is not None


def _ler(pasta, nome):
    """Le o IFO; se estiver estragado (ou faltar), tenta o .BUP (copia de seguranca que todo DVD tem)."""
    for ext in (".IFO", ".BUP"):
        c = _achar(pasta, nome + ext)
        if c:
            try:
                with open(c, "rb") as f:
                    d = f.read()
                if d[:12] in (b"DVDVIDEO-VMG", b"DVDVIDEO-VTS"):
                    return d
            except OSError:
                pass
    return None


def _vobs_do_titulo(pasta, vts):
    vobs = []
    for i in range(1, 10):
        c = _achar(pasta, "VTS_%02d_%d.VOB" % (vts, i))
        if not c:
            break
        vobs.append((c, os.path.getsize(c)))
    return vobs


def _ler_vts(d, vts_num):
    """Le um VTS_xx_0.IFO: {pgcn: (duracao, fps, programas, celulas)} e os capitulos por titulo do VTS."""
    va = _u16(d, 0x200)
    padrao = "PAL" if (va >> 12) & 3 == 1 else "NTSC"
    aspecto = "16:9" if (va >> 10) & 3 == 3 else "4:3"
    audios, legendas = [], []
    try:
        for i in range(min(8, _u16(d, 0x202))):
            a = d[0x204 + 8 * i:0x204 + 8 * i + 8]
            cod = {0: "AC3", 2: "MPEG-1", 3: "MPEG-2", 4: "LPCM", 6: "DTS"}.get((a[0] >> 5) & 7, "?")
            lingua = a[2:4].decode("latin-1").strip("\x00 ") if (a[0] >> 2) & 3 == 1 else ""
            audios.append("%s %d.0%s" % (cod, (a[1] & 7) + 1, (" " + lingua) if lingua else ""))
        for i in range(min(32, _u16(d, 0x254))):
            l = d[0x256 + 6 * i + 2:0x256 + 6 * i + 4].decode("latin-1").strip("\x00 ")
            legendas.append(l or "?")
    except (struct.error, IndexError):
        pass
    pgci = _u32(d, 0xCC) * SETOR
    n_pgc = _u16(d, pgci)
    pgcs = {}
    for i in range(n_pgc):
        off = _u32(d, pgci + 8 + i * 8 + 4)
        p = pgci + off
        n_prog, n_cel = d[p + 2], d[p + 3]
        dur, fps = tempo_bcd(d[p + 4:p + 8])
        o_prog, o_cel = _u16(d, p + 0xE6), _u16(d, p + 0xE8)
        programas = list(d[p + o_prog:p + o_prog + n_prog]) if o_prog else []
        celulas, t = [], 0.0
        for c in range(n_cel if o_cel else 0):
            q = p + o_cel + c * 24
            cat = d[q]
            dc, fc = tempo_bcd(d[q + 4:q + 8])
            fps = fps or fc
            modo_bloco = (cat >> 6) & 3          # 01 = 1ª celula de um bloco de angulos, 10 = do meio, 11 = ultima
            tipo_bloco = (cat >> 4) & 3          # 01 = bloco de angulos
            angulo = tipo_bloco == 1 and modo_bloco in (2, 3)   # so o 1º angulo entra
            cel = Celula(n=c + 1, inicio=t, duracao=dc, setor0=_u32(d, q + 8), setor1=_u32(d, q + 20),
                         stc=bool((cat >> 1) & 1), angulo=angulo)
            celulas.append(cel)
            if not angulo:
                t += dc
        pgcs[i + 1] = (dur, fps, programas, celulas)
    # capitulos (PTT): para cada titulo do VTS, a lista (pgcn, pgn)
    ptt = _u32(d, 0xC8) * SETOR
    titulos = {}
    if ptt:
        n_tt = _u16(d, ptt)
        fim_tab = _u32(d, ptt + 4)
        offs = [_u32(d, ptt + 8 + i * 4) for i in range(n_tt)]
        for i, o in enumerate(offs):
            prox = offs[i + 1] if i + 1 < n_tt else fim_tab + 1
            lista = []
            for k in range(o, prox, 4):
                if ptt + k + 4 > len(d):
                    break
                lista.append((_u16(d, ptt + k), _u16(d, ptt + k + 2)))
            titulos[i + 1] = lista
    return padrao, aspecto, pgcs, titulos, audios, legendas


def ler_titulos(caminho):
    """Todos os titulos de um DVD (pasta VIDEO_TS ou pasta do disco). Levanta ErroDVD se nao der para ler."""
    pasta = pasta_video_ts(caminho)
    if not pasta:
        raise ErroDVD(_t("Não achei uma pasta VIDEO_TS com os arquivos IFO em:\n%s") % caminho)
    vmg = _ler(pasta, "VIDEO_TS")
    lista = []          # (numero, vts, ttn, angulos)
    if vmg is not None:
        tt = _u32(vmg, 0xC4) * SETOR
        if tt and tt + 8 <= len(vmg):
            n = _u16(vmg, tt)
            for i in range(n):
                q = tt + 8 + i * 12
                if q + 12 > len(vmg):
                    break
                lista.append((i + 1, vmg[q + 6], vmg[q + 7], max(1, vmg[q + 1])))
    if not lista:          # sem VIDEO_TS.IFO: um titulo por VTS (o 1º de cada)
        for k, nome in enumerate(_ifos_vts(pasta)):
            lista.append((k + 1, int(nome[4:6]), 1, 1))
    cache_vts, titulos = {}, []
    for numero, vts, ttn, angulos in lista:
        if vts not in cache_vts:
            d = _ler(pasta, "VTS_%02d_0" % vts)
            if d is None:
                cache_vts[vts] = None
            else:
                try:
                    cache_vts[vts] = _ler_vts(d, vts)
                except (struct.error, IndexError) as e:
                    raise ErroDVD(_t("O arquivo VTS_%02d_0.IFO está estragado (%s).") % (vts, e))
        info = cache_vts[vts]
        if info is None:
            continue
        padrao, aspecto, pgcs, ptts, audios, legendas = info
        ptt = ptts.get(ttn) or []
        if not ptt:
            continue
        vobs = _vobs_do_titulo(pasta, vts)
        if not vobs:
            continue
        # um titulo pode usar mais de uma PGC (raro em discos de clipes): os capitulos seguem a ordem do PTT
        capitulos, celulas_titulo, t_base, pgc_vista = [], [], 0.0, {}
        for k, (pgcn, pgn) in enumerate(ptt):
            if pgcn not in pgcs:
                continue
            dur, fps, programas, celulas = pgcs[pgcn]
            if pgcn not in pgc_vista:
                pgc_vista[pgcn] = t_base
                for c in celulas:
                    if not c.angulo:
                        celulas_titulo.append(Celula(n=c.n, inicio=t_base + c.inicio, duracao=c.duracao,
                                                     setor0=c.setor0, setor1=c.setor1, stc=c.stc or c is celulas[0]))
                t_base += sum(c.duracao for c in celulas if not c.angulo)
            base = pgc_vista[pgcn]
            if not (1 <= pgn <= len(programas)):
                continue
            c_ini = programas[pgn - 1]
            c_fim = (programas[pgn] - 1) if pgn < len(programas) else len(celulas)
            cs = [c for c in celulas[c_ini - 1:c_fim] if not c.angulo]
            if not cs:
                continue
            ini = base + cs[0].inicio
            capitulos.append(Capitulo(n=len(capitulos) + 1, inicio=ini, duracao=sum(c.duracao for c in cs),
                                      celulas=[c.n for c in cs]))
        if not capitulos:
            continue
        fps = next((pgcs[p][1] for p, _ in ptt if p in pgcs and pgcs[p][1]), 25.0)
        titulos.append(Titulo(numero=numero, vts=vts, ttn=ttn, pasta=pasta, duracao=t_base, fps=fps,
                              capitulos=capitulos, celulas=celulas_titulo, vobs=vobs, padrao=padrao,
                              aspecto=aspecto, angulos=angulos, audios=audios, legendas=legendas))
    if not titulos:
        raise ErroDVD(_t("O DVD em %s não tem nenhum título que eu consiga ler.") % pasta)
    return titulos


def titulo_principal(titulos):
    """O titulo mais longo (num disco de clipes, o que tem todos os clipes)."""
    return max(titulos, key=lambda t: t.duracao)


def setores_do_trecho(titulo, t0, t1):
    """Celulas que cobrem [t0, t1] do titulo -> [(setor0, setor1)] (trechos continuos juntos)."""
    out = []
    for c in titulo.celulas:
        if c.fim <= t0 + 1e-6 or c.inicio >= t1 - 1e-6:
            continue
        if out and out[-1][1] + 1 == c.setor0:
            out[-1] = (out[-1][0], c.setor1)
        else:
            out.append((c.setor0, c.setor1))
    return out


def celulas_do_trecho(titulo, t0, t1):
    return [c for c in titulo.celulas if not (c.fim <= t0 + 1e-6 or c.inicio >= t1 - 1e-6)]
