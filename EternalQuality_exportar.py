# SPDX-License-Identifier: MIT
# EternalQuality - Copyright (C) 2026 Moguel0818 e colaboradores / and contributors
# -*- coding: utf-8 -*-
"""
EternalQuality_exportar.py - leva a melhor fonte para a frente, SEM PERDA nenhuma.

Como cada caso e tratado (nunca recodifica):

  * O vencedor ja e o clipe sozinho (o trecho cobre o arquivo): NADA a cortar. O proprio arquivo vai para o
    EternalDub (opcionalmente copiado byte a byte para a pasta de saida, com SHA-256 conferido).
  * Capitulo/trecho de DVD (VIDEO_TS): COPIA DOS SETORES das celulas do trecho, byte a byte, dos VOB do disco
    para um .VOB (e assim que os "ripadores" fazem um VOB de capitulo: cada celula comeca num pacote de navegacao
    e num quadro completo). Conferido por SHA-256 (o que foi lido do disco = o que foi gravado).
  * Trecho de MKV/MP4/WEBM/MOV/TS: o MOTOR DO EternalCut (EternalCut_core.py, copia identica da 1.6.1): copia de
    pacotes, quadro-chave anterior, conferencia pacote a pacote (MD5) e quadros das pontas decodificados.
  * Trecho de VOB/MPG sem IFO (MPEG-PS): o EternalCut nao corta (pacotes sem horario). O EternalQuality copia os
    BYTES de um inicio de pacote antes do GOP que contem o comeco ate o inicio do GOP depois do fim (os pacotes
    de video e de audio saem identicos, com os horarios originais) e confere decodificando: cada quadro do
    trecho tem de sair IGUAL (MD5 da imagem) ao do arquivo original.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import EternalQuality_core as core
import EternalQuality_dvd as dvd
from EternalQuality_idioma import _t

TAM_BLOCO = 8 << 20


class ErroExportar(core.ErroQualidade):
    pass


def versao_motor():
    ec = motor_eternalcut()
    return getattr(ec, "VERSAO_NUCLEO", "?") if ec is not None else ""


def motor_eternalcut():
    """O motor de corte (EternalCut_core.py ao lado do programa). None se faltar."""
    try:
        import EternalCut_core as ec        # noqa: F401
        return ec
    except Exception:
        return None


# ----------------------------------------------------------------- qual caminho
def como_exportar(p):
    """
    Decide como levar a fonte p (Participante) para a frente. Devolve dict com "metodo" (inteiro | dvd |
    eternalcut | mpegps | nao) e um texto explicando.
    """
    f = p.fonte
    t0, t1 = p.trecho
    dur = t1 - t0
    if f.tipo == "dvd":
        return {"metodo": "dvd", "texto": TEXTO_RECORTE}
    if t0 <= 1.5 and t1 >= f.duracao - 1.5:
        return {"metodo": "inteiro", "texto": _t("O arquivo já é só o clipe: nada a cortar (vai inteiro, como está)")}
    fmt = f.formato or ""
    if fmt in ("mpeg", "vob", "mpegvideo") or os.path.splitext(f.caminho)[1].lower() in (".vob", ".mpg", ".mpeg"):
        return {"metodo": "mpegps", "texto": TEXTO_RECORTE}
    if motor_eternalcut() is None:
        return {"metodo": "nao", "texto": _t("Falta o EternalCut_core.py ao lado do programa (motor de corte)")}
    return {"metodo": "eternalcut", "texto": TEXTO_RECORTE}


def recorte_possivel(p):
    """
    1.3: True se o clipe sai pelo recorte no quadro exato (EternalQuality_bordas + exportar_recorte): DVD, VOB/MPG e
    arquivos maiores que o clipe. O arquivo que ja e so o clipe continua indo inteiro.
    """
    return como_exportar(p)["metodo"] in ("dvd", "mpegps", "eternalcut")


TEXTO_RECORTE = (_t("Clipe no quadro exato: acha o começo e o fim (tela preta, silêncio, corte de cena, capítulo; "
                 "pergunta quando não tem certeza) e grava só o clipe num MKV, copiado byte a byte menos os quadros "
                 "das pontas até o quadro-chave mais perto"))


def _sha256_arquivo(caminho, cancelar=None, prog=None):
    h = hashlib.sha256()
    tam = max(1, os.path.getsize(caminho))
    lido = 0
    with open(caminho, "rb") as fh:
        while True:
            if cancelar is not None and cancelar.is_set():
                raise core.Cancelado()
            b = fh.read(TAM_BLOCO)
            if not b:
                break
            h.update(b)
            lido += len(b)
            if prog:
                prog(lido / tam)
    return h.hexdigest()


def _destino_livre(caminho):
    """Nunca grava por cima: 'nome (2).ext', 'nome (3).ext'..."""
    if not os.path.exists(caminho):
        return caminho
    base, ext = os.path.splitext(caminho)
    k = 2
    while os.path.exists("%s (%d)%s" % (base, k, ext)):
        k += 1
    return "%s (%d)%s" % (base, k, ext)


def _espaco(pasta, precisa):
    try:
        livre = shutil.disk_usage(pasta).free
        if livre < precisa * 1.03 + 20_000_000:
            raise ErroExportar(_t("Falta espaço em %s: precisa de %s e há %s livres.")
                               % (pasta, core.tamanho_legivel(precisa), core.tamanho_legivel(livre)))
    except OSError:
        pass


def _copiar_faixas(faixas, saida, cancelar=None, prog=None):
    """Copia [(arquivo, ini, fim)] para saida (em .parcial) calculando o SHA-256 do que foi LIDO."""
    total = sum(b - a for _, a, b in faixas)
    _espaco(os.path.dirname(os.path.abspath(saida)) or ".", total)
    parcial = saida + ".parcial"
    h = hashlib.sha256()
    feito = 0
    try:
        with open(parcial, "wb") as fo:
            for arq, a, b in faixas:
                with open(arq, "rb") as fi:
                    fi.seek(a)
                    resta = b - a
                    while resta > 0:
                        if cancelar is not None and cancelar.is_set():
                            raise core.Cancelado()
                        bloco = fi.read(min(TAM_BLOCO, resta))
                        if not bloco:
                            raise ErroExportar(_t("O arquivo %s acabou antes do esperado (disco com erro?).") % arq)
                        fo.write(bloco)
                        h.update(bloco)
                        resta -= len(bloco)
                        feito += len(bloco)
                        if prog:
                            prog(0.8 * feito / max(1, total))
            fo.flush()
            os.fsync(fo.fileno())
    except BaseException:
        try:
            os.remove(parcial)
        except OSError:
            pass
        raise
    lido = h.hexdigest()
    gravado = _sha256_arquivo(parcial, cancelar, (lambda x: prog(0.8 + 0.2 * x)) if prog else None)
    if lido != gravado:
        os.replace(parcial, saida + "_NAO_CONFERIDO")
        raise ErroExportar(_t("A cópia gravada não é igual ao que foi lido (SHA-256 diferente). O disco de destino "
                           "pode estar com problema. O arquivo ficou como _NAO_CONFERIDO."))
    os.replace(parcial, saida)
    return gravado, total


# ----------------------------------------------------------------- DVD
def exportar_dvd(p, saida, cancelar=None, msg=None, prog=None):
    t = p.fonte.dvd_titulo
    t0, t1 = p.trecho
    cap = p.mapa.capitulo if p.mapa is not None else None
    if cap:
        c = t.capitulos[cap - 1]
        celulas = [x for x in t.celulas if c.inicio - 1e-3 <= x.inicio < c.fim - 1e-3]
    else:
        celulas = dvd.celulas_do_trecho(t, t0, t1)
    if not celulas:
        raise ErroExportar(_t("Não achei as células do DVD para o trecho %s–%s.") % (core.fmt_tempo(t0), core.fmt_tempo(t1)))
    faixas = []
    for s0, s1 in dvd.setores_do_trecho(t, celulas[0].inicio, celulas[-1].fim):
        faixas += t.faixas_bytes(s0, s1)
    if msg:
        msg(_t("Copiando %s do DVD (%d célula%s, setores %d–%d)...") % (
            core.tamanho_legivel(sum(b - a for _, a, b in faixas)), len(celulas), "" if len(celulas) == 1 else "s",
            celulas[0].setor0, celulas[-1].setor1))
    sha, tam = _copiar_faixas(faixas, saida, cancelar, prog)
    linhas = [_t("Cópia exata de %d setores do DVD (título %d%s): %s.") % (
        tam // dvd.SETOR, t.numero, (_t(", capítulo %d") % cap) if cap else "", core.tamanho_legivel(tam)),
        _t("Trecho do título: %s → %s (%s).") % (core.fmt_tempo(celulas[0].inicio), core.fmt_tempo(celulas[-1].fim),
                                           core.fmt_duracao(celulas[-1].fim - celulas[0].inicio)),
        _t("SHA-256 do que foi lido do disco = SHA-256 do arquivo gravado: %s") % sha]
    return {"saida": saida, "sha256": sha, "linhas": linhas, "metodo": "dvd",
            "trecho": [celulas[0].inicio, celulas[-1].fim], "capitulo": cap}


# ----------------------------------------------------------------- MPEG-PS (VOB/MPG sem IFO)
def _pacotes_ps(ferr, caminho, a, b, cancelar=None):
    """Pacotes de video (pos, pts, dts, chave) entre os tempos ABSOLUTOS a e b."""
    cmd = [ferr.ffprobe, "-v", "error", "-select_streams", "v:0", "-read_intervals", "%.3f%%%.3f" % (a, b),
           "-show_entries", "packet=pos,pts_time,dts_time,flags,size", "-of", "compact=p=0", caminho]
    rc, out, err = core.rodar(cmd, cancelar)
    lista = []
    for l in core._texto(out).splitlines():
        c = dict(kv.split("=", 1) for kv in l.split("|") if "=" in kv)
        pos = c.get("pos")
        if not pos or pos == "N/A":
            continue
        lista.append({"pos": int(pos), "pts": core._flt(c.get("pts_time")), "dts": core._flt(c.get("dts_time")),
                      "chave": "K" in (c.get("flags") or "")})
    return lista


def _inicio_do_pacote(fh, pos, recuo=1 << 16):
    """Byte do cabecalho de pacote do MPEG-PS (00 00 01 BA) que contem `pos` (e o NAV do DVD antes dele, se houver)."""
    ini = max(0, pos - recuo)
    fh.seek(ini)
    bloco = fh.read(pos - ini + 4)
    k = bloco.rfind(b"\x00\x00\x01\xba", 0, pos - ini + 1)
    if k < 0:
        return None
    inicio = ini + k
    # DVD: o VOBU comeca no pacote de navegacao (00 00 01 BB / BF) logo antes do 1º pacote de video
    anterior = bloco.rfind(b"\x00\x00\x01\xba", 0, k)
    if anterior >= 0:
        trecho = bloco[anterior:k]
        if b"\x00\x00\x01\xbf" in trecho[:64] or b"\x00\x00\x01\xbb" in trecho[:32]:
            inicio = ini + anterior
    return inicio


def _md5_quadros(ferr, entrada_args, a, b, cancelar=None):
    """{pts: md5} dos quadros de video decodificados com horario em [a, b) (tempos absolutos do arquivo)."""
    cmd = [ferr.ffmpeg, "-hide_banner", "-nostdin", "-v", "error"] + entrada_args + \
          ["-map", "0:v:0", "-an", "-sn", "-dn", "-copyts"] + core.args_passthrough(ferr) + \
          ["-f", "framemd5", "-"]
    rc, out, err = core.rodar(cmd, cancelar)
    tb = None
    md5 = {}
    for l in core._texto(out).splitlines():
        if l.startswith("#tb"):
            m = re.search(r"(\d+)/(\d+)", l)
            if m:
                tb = int(m.group(1)) / float(m.group(2))
            continue
        if l.startswith("#") or not l.strip():
            continue
        campos = [x.strip() for x in l.split(",")]
        if len(campos) >= 6 and tb:
            pts = int(campos[2]) * tb
            if a - 1e-4 <= pts < b - 1e-4:
                md5[round(pts, 4)] = campos[5]
    return md5, rc, err


def exportar_mpegps(ferr, p, saida, cancelar=None, msg=None, prog=None):
    f = p.fonte
    base = f.inicio_arquivo
    t0, t1 = p.trecho
    A, B = base + t0, base + t1
    pk = _pacotes_ps(ferr, f.caminho, A - 8.0, B + 8.0, cancelar)
    chaves = [x for x in pk if x["chave"] and (x["pts"] is not None or x["dts"] is not None)]
    if len(chaves) < 2:
        raise ErroExportar(_t("Não achei os quadros-chave (GOP) deste arquivo MPEG para cortar sem perda."))

    def tempo(x):
        return x["pts"] if x["pts"] is not None else x["dts"]
    antes = [k for k in chaves if tempo(k) <= A + 1e-3]
    k0 = antes[-1] if antes else chaves[0]
    # o fim e o quadro-chave DEPOIS do 1º quadro-chave >= fim: num GOP aberto, os quadros B que aparecem logo antes
    # de um quadro-chave vem gravados depois dele (pertencem ao GOP seguinte) - assim eles entram inteiros
    depois = [k for k in chaves if tempo(k) >= B - 1e-3 and k["pos"] > k0["pos"]]
    k1 = depois[1] if len(depois) > 1 else None
    with open(f.caminho, "rb") as fh:
        ini = _inicio_do_pacote(fh, k0["pos"])
        fim = _inicio_do_pacote(fh, k1["pos"]) if k1 is not None else os.path.getsize(f.caminho)
    if ini is None or fim is None or fim <= ini:
        raise ErroExportar(_t("Este arquivo MPEG não tem os cabeçalhos de pacote esperados (00 00 01 BA): não dá para "
                           "cortar por bytes sem risco."))
    if msg:
        msg(_t("Copiando os bytes %d–%d (%s): do GOP de %s ao GOP de %s...") % (
            ini, fim, core.tamanho_legivel(fim - ini), core.fmt_tempo(tempo(k0) - base),
            core.fmt_tempo((tempo(k1) - base) if k1 else f.duracao)))
    sha, tam = _copiar_faixas([(f.caminho, ini, fim)], saida, cancelar,
                              (lambda x: prog(0.6 * x)) if prog else None)
    # conferencia: os quadros decodificados do trecho tem de ser iguais aos do original
    if msg:
        msg(_t("Conferindo quadro a quadro (decodificando o original e a cópia)..."))
    a = tempo(k0)
    b = tempo(k1) if k1 is not None else base + f.duracao + 1
    novo, rc1, e1 = _md5_quadros(ferr, ["-i", saida], a, b, cancelar)
    if prog:
        prog(0.8)
    orig, rc2, e2 = _md5_quadros(ferr, ["-ss", "%.3f" % max(0.0, a - base - 3.0), "-i", f.caminho], a, b, cancelar)
    if prog:
        prog(0.95)
    comuns = sorted(set(novo) & set(orig))
    iguais = sum(1 for k in comuns if novo[k] == orig[k])
    # GOP aberto: os quadros B de antes do 1º quadro-chave nao decodificam sem o GOP anterior (e ficam antes do
    # trecho pedido); o resto tem de bater todo
    dentro = [k for k in comuns if k >= A - 1e-3 and k < B - 1e-3]
    ruins = [k for k in dentro if novo[k] != orig[k]]
    if not dentro or ruins or len(dentro) < 0.95 * (B - A) * f.video.fps_f * 0.5:
        destino = saida + "_NAO_CONFERIDO"
        os.replace(saida, destino)
        raise ErroExportar(_t("A conferência falhou: %d de %d quadros do trecho saíram diferentes do original.\n"
                           "O arquivo ficou como _NAO_CONFERIDO.") % (len(ruins), len(dentro)))
    linhas = [_t("Cópia de bytes do MPEG-PS: %s, do início do pacote antes do quadro-chave de %s até o quadro-chave "
              "de %s (os horários originais ficam no arquivo).") % (
                  core.tamanho_legivel(tam), core.fmt_tempo(tempo(k0) - base),
                  core.fmt_tempo((tempo(k1) - base) if k1 else f.duracao)),
              _t("Conferido: %d quadros do trecho idênticos ao original (MD5 da imagem decodificada).") % len(dentro),
              "SHA-256: %s" % sha]
    return {"saida": saida, "sha256": sha, "linhas": linhas, "metodo": "mpegps",
            "trecho": [tempo(k0) - base, ((tempo(k1) - base) if k1 else f.duracao)]}


# ----------------------------------------------------------------- EternalCut
def exportar_eternalcut(ferr, p, saida, cancelar=None, msg=None, prog=None):
    ec = motor_eternalcut()
    if ec is None:
        raise ErroExportar(_t("Falta o EternalCut_core.py (motor de corte) na pasta do EternalQuality."))
    fe = ec.Ferramentas(ffmpeg=ferr.ffmpeg, ffprobe=ferr.ffprobe)
    probs = ec.checar_recursos(fe)
    if probs:
        raise ErroExportar("\n".join(probs))
    filme = ec.sondar(p.fonte.caminho, fe)
    base = p.fonte.inicio_arquivo
    t0, t1 = p.trecho
    try:
        r = ec.cortar(fe, filme, base + t0, base + t1, saida, modo="anterior", msg=msg,
                      prog=(lambda x: prog(x / 100.0)) if prog else None, cancelar=cancelar)
    except ec.Cancelado:
        raise core.Cancelado()
    except (ec.ErroCorte, ec.ErroConferencia) as e:
        raise ErroExportar(_t("O motor do EternalCut recusou ou não conferiu o corte:\n\n%s") % e)
    sha = _sha256_arquivo(r.saida, cancelar)
    v0, v1 = r.inicio_fim()
    return {"saida": r.saida, "sha256": sha, "linhas": list(r.linhas) + ["SHA-256: %s" % sha],
            "metodo": "eternalcut", "trecho": [float(v0) - base if v0 is not None else t0,
                                              float(v1) - base if v1 is not None else t1]}


# ----------------------------------------------------------------- clipe no quadro exato (1.3)
MODOS_RECORTE = {
    "exato": _t("Quadro exato: tudo copiado byte a byte, menos os quadros das pontas até o quadro-chave mais perto "
             "(recodificados na qualidade máxima)"),
    "copia": _t("Sem recodificar nada: o clipe sai do quadro-chave de antes até o de depois (pode sobrar até ~½ s "
             "do vizinho em cada ponta)"),
}


def exportar_recorte(ferr, rec, saida, modo="exato", cancelar=None, msg=None, prog=None):
    """
    Grava o clipe achado (EternalQuality_bordas.Recorte) em `saida` (.mkv), do 1o ao ultimo quadro dele, com a emenda
    do EternalCut: os pacotes entre os quadros-chave vao byte a byte; so os quadros das pontas ate o quadro-chave mais
    perto sao recodificados (MPEG-2 q 1 / H.264 qp 1). Tudo conferido (pacotes, quadros copiados identicos,
    recodificados acima de 40 dB, som no horario). Devolve o dict do exportar.
    """
    import EternalCut_core as ec
    import EternalCut_anuncios as eca
    import EternalQuality_bordas as bd
    fe = bd.ferr_ec(ferr)
    peca = rec.peca
    filme, an = peca.filme, peca.an
    S, E = rec.S(), rec.E()
    ok, motivo = eca.pode_juntar(filme, an)
    try:
        if ok:
            plano = eca.planejar_juncao(an, filme, [(S, E, False, False)], modo)
            if not plano.trechos:
                raise ErroExportar(_t("O trecho do clipe ficou vazio (começo depois do fim?)."))
            linhas_ec = eca.gravar(fe, filme, an, plano, saida, msg, prog, cancelar)
            tj = plano.trechos[0]
            n = len(tj.quadros)
            n_rec = len(tj.cab) + len(tj.cauda)
            ini_real, fim_real = tj.ini, tj.fim
            if modo == "exato":
                como = (_t("%d quadros copiados byte a byte do original; %d recodificados nas pontas (%d no começo, %d "
                        "no fim) até o quadro-chave mais perto, na qualidade máxima do %s.") % (
                            n - n_rec, n_rec, len(tj.cab), len(tj.cauda),
                            "H.264" if filme.video.codec == "h264" else "MPEG-2"))
            else:
                como = (_t("Nada recodificado: do quadro-chave de antes até o de depois (%s a mais no começo, %s no fim).")
                        % (core.fmt_duracao(max(0.0, S - ini_real)), core.fmt_duracao(max(0.0, fim_real - E))))
        else:
            r = ec.cortar(fe, filme, S, E, saida, modo="anterior", msg=msg,
                          prog=(lambda x: prog(x / 100.0)) if prog else None, cancelar=cancelar)
            linhas_ec = list(r.linhas)
            v0, v1 = r.inicio_fim()
            ini_real = float(v0) if v0 is not None else S
            fim_real = float(v1) if v1 is not None else E
            n = int(round((fim_real - ini_real) * rec.fps))
            n_rec = 0
            como = (_t("%s Saiu do quadro-chave de antes (sem recodificar): %s a mais no começo.") % (
                motivo, core.fmt_duracao(max(0.0, S - ini_real))))
    except ec.Cancelado:
        raise core.Cancelado()
    except (ec.ErroCorte, ec.ErroConferencia) as e:
        raise ErroExportar(_t("O corte do clipe não passou:\n\n%s") % e)
    sha = _sha256_arquivo(saida, cancelar)
    f = rec.fonte
    a, b = peca.na_fonte(S), peca.na_fonte(E)
    onde = (_t("do título %d do DVD") % f.dvd_titulo.numero) if f.tipo == "dvd" else _t("do arquivo")
    linhas = [_t("Clipe %s: de %s a %s (%s, %d quadros).") % (onde, core.fmt_quadro(a), core.fmt_quadro(b),
                                                          core.fmt_duracao(b - a), rec.n_quadros()),
              _t("Começo: %s.") % rec.inicio.motivo, _t("Fim: %s.") % rec.fim.motivo, como] + \
        [l for l in linhas_ec if l] + ["SHA-256: %s" % sha]
    return {"saida": saida, "sha256": sha, "linhas": linhas, "metodo": "recorte", "modo": modo,
            "trecho": [a, b], "quadros": n, "recodificados": n_rec,
            "bordas": {"inicio": {"t": a, "confianca": rec.inicio.confianca, "motivo": rec.inicio.motivo,
                                  "manual": rec.inicio.manual},
                       "fim": {"t": peca.na_fonte(rec.fim.t), "confianca": rec.fim.confianca,
                               "motivo": rec.fim.motivo, "manual": rec.fim.manual}}}


# ----------------------------------------------------------------- tudo
def exportar(ferr, p, pasta, nome_base, copiar_inteiro=False, cancelar=None, msg=None, prog=None):
    """
    Exporta a fonte p para a pasta. Devolve dict: saida (arquivo para o EternalDub), metodo, linhas, sha256.
    Se o arquivo ja e o clipe inteiro e copiar_inteiro=False, saida = o proprio original (nada e gravado).
    """
    os.makedirs(pasta, exist_ok=True)
    plano = como_exportar(p)
    m = plano["metodo"]
    nome_base = core.nome_de_arquivo_seguro(nome_base)
    if m == "inteiro":
        if not copiar_inteiro:
            sha = _sha256_arquivo(p.fonte.caminho, cancelar, prog)
            return {"saida": p.fonte.caminho, "sha256": sha, "metodo": "inteiro", "trecho": list(p.trecho),
                    "linhas": [_t("O arquivo vencedor já é só o clipe: vai para o EternalDub como está."),
                               "SHA-256: %s" % sha]}
        ext = os.path.splitext(p.fonte.caminho)[1] or ".mkv"
        saida = _destino_livre(os.path.join(pasta, nome_base + ext))
        sha, tam = _copiar_faixas([(p.fonte.caminho, 0, os.path.getsize(p.fonte.caminho))], saida, cancelar, prog)
        return {"saida": saida, "sha256": sha, "metodo": "inteiro", "trecho": list(p.trecho),
                "linhas": [_t("Cópia byte a byte do arquivo vencedor (%s).") % core.tamanho_legivel(tam),
                           _t("SHA-256 conferido: %s") % sha]}
    if m == "dvd":
        saida = _destino_livre(os.path.join(pasta, nome_base + ".VOB"))
        return exportar_dvd(p, saida, cancelar, msg, prog)
    if m == "mpegps":
        ext = os.path.splitext(p.fonte.caminho)[1] or ".mpg"
        saida = _destino_livre(os.path.join(pasta, nome_base + ext))
        return exportar_mpegps(ferr, p, saida, cancelar, msg, prog)
    if m == "eternalcut":
        saida = _destino_livre(os.path.join(pasta, nome_base + ".mkv"))
        return exportar_eternalcut(ferr, p, saida, cancelar, msg, prog)
    raise ErroExportar(plano["texto"])


# ----------------------------------------------------------------- EternalDub
def _versao_pasta(nome):
    m = re.match(r"^EternalDub-(\d+(?:\.\d+)*)$", nome)
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def achar_eternaldub(salvo=""):
    """
    Como abrir o EternalDub: caminho salvo nas Opcoes, ou a pasta EternalDub-<versao> mais nova ao lado do
    EternalQuality (na pasta EternalTools). Devolve (programa, argumentos_antes_do_arquivo, descricao) ou None.
    """
    if salvo and os.path.exists(salvo):
        if salvo.lower().endswith(".py"):
            return (_python_janela(), [salvo], salvo)
        return (salvo, [], salvo)
    aqui = core.pasta_do_programa()
    for raiz in [aqui.parent, aqui.parent.parent, aqui.parent.parent.parent]:
        try:
            pastas = [(v, raiz / n) for n in os.listdir(raiz) if (v := _versao_pasta(n)) and (raiz / n).is_dir()]
        except OSError:
            continue
        for _, pasta in sorted(pastas, reverse=True):
            for sub in (pasta, pasta / "EternalDub"):
                exe = sub / "dist" / "EternalDub" / "EternalDub.exe"
                gui = sub / "EternalDub_gui.py"
                if gui.is_file():
                    # o .exe so se estiver em dia com o codigo (mesma regra do EternalTools)
                    if exe.is_file() and exe.stat().st_mtime + 120 >= max(
                            x.stat().st_mtime for x in sub.glob("*.py")):
                        return (str(exe), [], str(exe))
                    return (_python_janela(), [str(gui)], str(gui))
                if exe.is_file():
                    return (str(exe), [], str(exe))
    return None


def _python_janela():
    if getattr(sys, "frozen", False):
        return shutil.which("pythonw") or shutil.which("python") or "python"
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return str(w) if w.is_file() else str(exe)


def abrir_no_eternaldub(arquivo, salvo=""):
    a = achar_eternaldub(salvo)
    if a is None:
        raise ErroExportar(_t("Não achei o EternalDub (uma pasta EternalDub-<versão> ao lado do EternalQuality).\n"
                           "Indique o EternalDub.exe ou o EternalDub_gui.py em Opções."))
    prog, args, desc = a
    cwd = os.path.dirname(args[0]) if args else os.path.dirname(prog)
    subprocess.Popen([prog] + args + [arquivo], cwd=cwd or None, close_fds=True,
                     creationflags=(0x00000008 | 0x00000200) if core.WINDOWS else 0)
    return desc


# ----------------------------------------------------------------- proveniencia
def proveniencia(res, export=None):
    """JSON com tudo que foi medido e decidido (para guardar ao lado do arquivo / no relatorio)."""
    parts = res.participantes
    fontes = []
    for i, p in enumerate(parts):
        d = p.fonte.para_dict()
        d.update({"letra": p.letra, "trecho": list(p.trecho), "area_util": list(p.area),
                  "mapa": p.mapa.para_dict() if p.mapa is not None else None,
                  "nota": round(res.notas[i]["total"], 2) if res.notas else None,
                  "criterios": {k: round(v, 2) for k, v in res.notas[i]["criterios"].items()} if res.notas else {},
                  "tecnico": _limpo(p.tec), "movimento": _limpo(p.mov), "medidas": _limpo(p.nat),
                  "tela": _limpo({k: v for k, v in p.tela.items() if k != "detalhe"}),
                  "observacoes": p.nat.get("observacoes", [])})
        fontes.append(d)
    out = {"programa": "EternalQuality %s" % core.VERSAO, "quando": res.quando, "clipe": res.clipe,
           "ffmpeg": res.ffmpeg, "pesos": res.pesos, "referencia": parts[res.referencia].letra,
           "ranking": [parts[i].letra for i in res.ordem], "por_que_venceu": res.porque, "onde_perde": res.contra,
           "avisos": res.avisos, "tela_comum": _limpo({k: v for k, v in res.tela.items()}), "fontes": fontes}
    if export:
        out["exportado"] = _limpo(export)
    return out


def _limpo(x):
    """Tira numpy/fracoes/bytes para virar JSON."""
    import numpy as np
    from fractions import Fraction
    if isinstance(x, dict):
        return {str(k): _limpo(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_limpo(v) for v in x]
    if isinstance(x, (np.floating, float)):
        v = float(x)
        return None if v != v else round(v, 6)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, np.ndarray):
        return _limpo(x.tolist())
    if isinstance(x, Fraction):
        return str(x)
    if isinstance(x, bytes):
        return None
    return x


def gravar_proveniencia(res, caminho, export=None):
    dados = proveniencia(res, export)
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=1)
    os.replace(tmp, caminho)
    return caminho
