# -*- coding: utf-8 -*-
"""Capturas sinteticas de 3 'edicoes' do mesmo filme, com defeitos conhecidos (para os testes)."""
import os

import numpy as np
from PIL import Image, ImageFilter


def mestre(seed, W=1920, H=1080):
    """Cena: degrade suave (ceu/pele), formas com borda, detalhe fino (tecido) e grao de filme."""
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    base = 90 + 60 * np.sin(x / W * 3.1 + seed) * np.cos(y / H * 2.3) + 30 * (y / H)
    img = np.stack([base * 1.05, base, base * 0.9], -1)
    for _ in range(18):
        cx, cy, r = rng.uniform(0, W), rng.uniform(0, H), rng.uniform(40, 220)
        cor = rng.uniform(30, 220, 3)
        m = (x - cx) ** 2 + (y - cy) ** 2 < r * r
        img[m] = img[m] * 0.3 + cor * 0.7
    # "tecido": detalhe fino numa faixa
    tec = 18 * np.sin(x * 0.9 + seed) * np.sin(y * 0.7)
    img[int(H * .55):int(H * .8), int(W * .1):int(W * .45)] += tec[int(H * .55):int(H * .8), int(W * .1):int(W * .45),
                                                                    None]
    limpo = np.clip(img, 0, 255)
    grao = rng.normal(0, 7.0, (H, W)).astype(np.float32)
    grao = 0.5 * grao + 0.125 * (np.roll(grao, 1, 0) + np.roll(grao, -1, 0) + np.roll(grao, 1, 1) + np.roll(grao, -1, 1))
    com_grao = np.clip(limpo + grao[..., None] * 2.0, 0, 255)
    return limpo, com_grao


def _salvar(a, caminho, size=None, fmt="PNG"):
    im = Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8), "RGB")
    if size:
        im = im.resize(size, Image.Resampling.LANCZOS)
    im.save(caminho, fmt)
    return caminho


def gerar(pasta, n_quadros=2):
    """Devolve [(caminho, edicao)] para: Blu-ray (DNR forte, dourado, escuro, cortado), DVD FR (bom), DVD IT (4:3?)."""
    os.makedirs(pasta, exist_ok=True)
    saida = []
    for q in range(n_quadros):
        limpo, grao = mestre(10 + q)
        H, W = limpo.shape[:2]
        # Blu-ray "remasterizado": DNR (sem grao, textura amaciada), filtro dourado, mais escuro, corta esq/baixo
        bd = np.asarray(Image.fromarray(limpo.astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(1.3)),
                        np.float32)
        bd = 255 * (bd / 255) ** 1.25
        bd = bd * np.array([1.07, 1.0, 0.78])
        x0, y1 = int(W * 0.05), int(H * 0.96)
        bd = bd[0:y1, x0:W]
        im = Image.fromarray(np.clip(bd, 0, 255).astype(np.uint8), "RGB").resize((W, H), Image.Resampling.LANCZOS)
        saida.append((_salvar(np.asarray(im, np.float32), os.path.join(pasta, "BD_JP_%02d.png" % (q + 1))),
                      "Blu-ray JP"))
        # DVD frances: PAL anamorfico 720x576, com grao, quadro completo
        saida.append((_salvar(grao, os.path.join(pasta, "DVD_FR_%02d.png" % (q + 1)), (720, 576)), "DVD FR"))
        # DVD italiano: 1024x576 (proporcao corrigida), com grao, um pouco mais de imagem em cima cortada
        it = grao[int(H * 0.02):, :]
        saida.append((_salvar(it, os.path.join(pasta, "DVD_IT_%02d.png" % (q + 1)), (1024, 563)), "DVD IT"))
    return saida
