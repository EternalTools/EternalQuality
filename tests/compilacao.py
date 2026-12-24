# -*- coding: utf-8 -*-
"""
Compilacao de clipes de teste, como um DVD de videoclipes: MPEG-2 PAL 720x576 entrelacado (TFF, 4:3), GOP aberto de
12 quadros com quadros B (os GOPs NAO caem nas bordas dos clipes), AC3 48 kHz, MPEG-PS (-f vob, pacotes de 2048 bytes).

Bordas conhecidas (quadros, 25 por segundo):
  clipe 1: 0..199 (fade-in/out de 12 quadros; o quadro 0 do fade e preto)
  preto + silencio: 200..229
  clipe 2: 231..429 (o 230 e o 1o quadro do fade, ainda preto) - som de 230 a 429
  preto: 430..450; o som do clipe 3 comeca no quadro 435 (introducao sobre a tela preta)
  clipe 3: 435 (som) / 451 (imagem) .. 649
  clipe 4: 650..849 (corte seco, o som continua: so a frequencia muda) - fim do arquivo
"""
import subprocess

PARTES = [
    ("testsrc2=s=720x576:r=25", 200, 440, 12, 12, 0),
    ("black", 30, 0, 0, 0, 0),
    ("smptehdbars=s=720x576:r=25,drawbox=x='mod(t*90,600)':y=200:w=100:h=160:c=yellow:t=fill", 200, 660, 10, 10, 0),
    ("black", 20, 0, 0, 0, 15),
    ("testsrc=s=720x576:r=25,hue=h=120", 200, 330, 8, 0, 0),
    ("mandelbrot=s=720x576:r=25:maxiter=60", 200, 880, 0, 10, 0),
]
FPS = 25
BORDAS = {"clipe2": (231, 429), "clipe3": (435, 649), "clipe4": (650, 849)}


def gerar(ffmpeg, saida, audio=("-c:a", "ac3", "-b:a", "192k"), canais="stereo"):
    inputs, filt, vs = [], [], []
    k = 0
    for i, (src, n, f, fi, fo, intro) in enumerate(PARTES):
        if src == "black":
            inputs += ["-f", "lavfi", "-i", "color=c=black:s=720x576:r=25:d=%f" % (n / FPS + 1)]
        else:
            inputs += ["-f", "lavfi", "-i", src + (",trim=end_frame=%d" % (n + 5) if "mandelbrot" in src else "")]
        v = "[%d:v]trim=end_frame=%d,setpts=N/FRAME_RATE/TB,format=yuv420p" % (k, n)
        if fi:
            v += ",fade=t=in:st=0:d=%f" % (fi / FPS)
        if fo:
            v += ",fade=t=out:st=%f:d=%f" % ((n - fo) / FPS, fo / FPS)
        filt.append(v + "[v%d]" % i)
        k += 1
        smp = n * 1920
        if f:
            inputs += ["-f", "lavfi", "-i", "sine=f=%d:r=48000:d=%f" % (f, n / FPS + 1)]
            filt.append("[%d:a]atrim=end_sample=%d,volume=0.5[a%d]" % (k, smp, i))
        else:
            inputs += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=%f" % (n / FPS + 1)]
            if intro:
                filt.append("[%d:a]atrim=end_sample=%d[s%d];" % (k, smp - intro * 1920, i) +
                            "sine=f=330:r=48000:d=%f,volume=0.5[x%d];[s%d][x%d]concat=n=2:v=0:a=1[a%d]"
                            % (intro / FPS, i, i, i, i))
            else:
                filt.append("[%d:a]atrim=end_sample=%d[a%d]" % (k, smp, i))
        k += 1
        vs.append("[v%d][a%d]" % (i, i))
    filt.append("".join(vs) + "concat=n=%d:v=1:a=1[vc][ac];[vc]setfield=tff,setsar=16/15[v];"
                "[ac]aformat=channel_layouts=%s[a]" % (len(PARTES), canais))
    cmd = [ffmpeg, "-hide_banner", "-v", "error", "-y"] + inputs + [
        "-filter_complex", ";".join(filt), "-map", "[v]", "-map", "[a]",
        "-c:v", "mpeg2video", "-b:v", "6M", "-maxrate", "9M", "-bufsize", "1835k", "-g", "12", "-bf", "2",
        "-sc_threshold", "1000000000", "-flags", "+ilme+ildct", "-alternate_scan", "1", "-aspect", "4:3",
        *audio, "-f", "vob", saida]
    subprocess.run(cmd, check=True)
    return saida
