# -*- coding: utf-8 -*-
"""
Midia de teste gerada pelo FFmpeg (uma vez por execucao, numa pasta temporaria).

O "clipe" e um zoom no conjunto de Mandelbrot (detalhe fino em toda a imagem, movimento suave) com cortes de cena
(trocas de cor/paleta a cada 3 s) para a impressao digital ter o que achar. Copias:
  boa        H.264 quase sem perda, 640x480
  blocos     MPEG-2 a 400 kb/s (blocos fortes)
  ampliada   reduzida a 1/2 e ampliada de volta (metade da resolucao), H.264 quase sem perda
  logo       a boa com um "logo de TV" fixo no canto superior direito
  esticada   640x480 esticada para 720x480 com pixel quadrado (proporcao errada: 3:2 em vez de 4:3)
  longa      20 s de outra coisa + o clipe (MPEG-2 boa) + 12 s de outra coisa, em MKV com capitulos e em MPEG-PS
  pal        o clipe 4% mais rapido (24 -> 25 qps, como filme passado para PAL)
"""
import os
import shutil
import subprocess
import tempfile

import EternalQuality_core as core

DUR = 12.0
_PASTA = None


def ffmpeg():
    return core.achar_ferramentas()


def _ff(args):
    f = ffmpeg()
    subprocess.run([f.ffmpeg, "-hide_banner", "-v", "fatal", "-y"] + args, check=True)


def pasta():
    global _PASTA
    if _PASTA is None:
        _PASTA = tempfile.mkdtemp(prefix="eq_midia_")
    return _PASTA


def caminho(nome):
    return os.path.join(pasta(), nome)


CLIPE = ("mandelbrot=s=640x480:rate=25:end_scale=0.05:end_pts=400,"
         "hue=h='if(lt(mod(t\\,6)\\,3)\\,0\\,140)':s='if(lt(mod(t\\,6)\\,3)\\,1\\,0.6)',format=yuv420p")


def gerar(nome):
    """Gera (uma vez) e devolve o caminho do arquivo pedido."""
    c = caminho(nome)
    if os.path.exists(c):
        return c
    if nome == "mestre.mkv":
        _ff(["-f", "lavfi", "-i", CLIPE, "-t", str(DUR), "-c:v", "libx264", "-qp", "0", "-g", "25", c])
    elif nome == "boa.mkv":
        _ff(["-i", gerar("mestre.mkv"), "-c:v", "libx264", "-crf", "12", "-g", "25", c])
    elif nome == "blocos.mpg":
        _ff(["-i", gerar("mestre.mkv"), "-c:v", "mpeg2video", "-b:v", "400k", "-g", "12", c])
    elif nome == "ampliada.mp4":
        _ff(["-i", gerar("mestre.mkv"), "-vf", "scale=320:240:flags=lanczos,scale=640:480:flags=lanczos",
             "-c:v", "libx264", "-crf", "12", c])
    elif nome == "logo.mkv":
        _ff(["-i", gerar("mestre.mkv"), "-vf", "drawbox=x=530:y=26:w=84:h=38:color=white@0.85:t=fill,"
             "drawbox=x=541:y=33:w=62:h=24:color=black@0.9:t=5", "-c:v", "libx264", "-crf", "12", c])
    elif nome == "esticada.mkv":
        _ff(["-i", gerar("mestre.mkv"), "-vf", "scale=720:480,setsar=1", "-c:v", "libx264", "-crf", "12", c])
    elif nome == "pal.mkv":
        _ff(["-i", gerar("mestre.mkv"), "-vf", "setpts=PTS*24/25", "-r", "25", "-c:v", "libx264", "-crf", "12", c])
    elif nome == "outra_a.mkv":
        _ff(["-f", "lavfi", "-i", "testsrc2=s=640x480:rate=25", "-t", "20", "-c:v", "libx264", "-crf", "16", c])
    elif nome == "outra_b.mkv":
        _ff(["-f", "lavfi", "-i", "cellauto=s=640x480:rate=25:rule=110", "-t", "12", "-vf", "format=yuv420p",
             "-c:v", "libx264", "-crf", "16", c])
    elif nome == "longa.mkv":
        a, m, b = gerar("outra_a.mkv"), gerar("mestre.mkv"), gerar("outra_b.mkv")
        meta = caminho("capitulos.txt")
        with open(meta, "w", encoding="utf-8") as f:
            f.write(";FFMETADATA1\n")
            for ini, fim, t in ((0, 20000, "Abertura"), (20000, 32000, "Clipe"), (32000, 44000, "Encerramento")):
                f.write("[CHAPTER]\nTIMEBASE=1/1000\nSTART=%d\nEND=%d\ntitle=%s\n" % (ini, fim, t))
        _ff(["-i", a, "-i", m, "-i", b, "-i", meta, "-filter_complex",
             "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]", "-map", "[v]", "-map_metadata", "3", "-map_chapters", "3",
             "-c:v", "libx264", "-crf", "14", "-g", "25", c])
    elif nome == "longa.mpg":
        _ff(["-i", gerar("longa.mkv"), "-f", "lavfi", "-i", "sine=f=440:r=48000", "-t", "44",
             "-map", "0:v", "-map", "1:a", "-c:v", "mpeg2video", "-b:v", "6M", "-g", "12", "-c:a", "mp2",
             "-f", "vob", c])
    else:
        raise ValueError(nome)
    return c


def tem_dvdauthor():
    return shutil.which("dvdauthor") is not None


def gerar_dvd():
    """DVD de verdade (dvdauthor): 3 capitulos - outra coisa, o clipe, outra coisa. Devolve a pasta do disco."""
    d = caminho("DVD")
    if os.path.isdir(os.path.join(d, "VIDEO_TS")):
        return d
    partes = []
    for k, (ent, extra) in enumerate(((gerar("outra_a.mkv"), []), (gerar("mestre.mkv"), []),
                                       (gerar("outra_b.mkv"), []))):
        sai = caminho("dvd_%d.mpg" % k)
        _ff(["-i", ent, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest", "-vf",
             "scale=720:576,setsar=16/15", "-target", "pal-dvd", "-aspect", "4:3", "-b:v", "6000k", sai])
        partes.append(sai)
    xml = caminho("dvd.xml")
    with open(xml, "w", encoding="utf-8") as f:
        f.write('<dvdauthor dest="%s"><vmgm/><titleset><titles><video format="pal" aspect="4:3"/><pgc>%s'
                '</pgc></titles></titleset></dvdauthor>' % (d, "".join('<vob file="%s" chapters="0"/>' % p
                                                                      for p in partes)))
    env = dict(os.environ, VIDEO_FORMAT="PAL")
    subprocess.run(["dvdauthor", "-x", xml], check=True, env=env, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL)
    return d
