<p align="center">
  <img src="icone.png" alt="EternalQuality" width="128">
</p>

# EternalQuality

> Several copies of the same music video (a VOB, an AVI, a YouTube MKV, a DVD chapter, a slice of a live show):
> **which one has the best picture?** EternalQuality compares them on the same frames, picks the best and explains
> **why**, then hands the winner to EternalDub **losslessly**. Part of the EternalTools family. Audio is not scored.

**⬇️ The easiest way:** download **[EternalTools-Instalador.exe](https://github.com/EternalTools/EternalTools/releases/latest/download/EternalTools-Instalador.exe)**, open it and click **Install** on EternalQuality. It takes care of FFmpeg and updates, with no Python needed. If Windows warns you, click **More info ▸ Run anyway**. [About EternalTools](https://github.com/EternalTools/EternalTools).

<!-- imagens -->
<p align="center">
  <img src="docs/en/demo.gif" alt="EternalQuality compares three copies of the same scene and picks the best" width="760">
</p>

<p align="center">
  <a href="docs/en/resultado.png"><img src="docs/en/resultado.png" alt="The winner and why" title="The winner and why" width="380"></a>
  <a href="docs/en/lupa.png"><img src="docs/en/lupa.png" alt="The same frame in all three copies" title="The same frame in all three copies" width="380"></a>
</p>

<sub>In the pictures: <i>A Trip to the Moon</i> (Georges Méliès, 1902), in the public domain (Wikimedia Commons and Internet Archive).</sub>
<!-- /imagens -->

*The interface is available in English and Portuguese (**Options**). Full documentation in Portuguese: [README.pt-BR.md](README.pt-BR.md).*

- Finds the clip inside long files: visual fingerprint, 24→25 fps PAL speed-up, frame-accurate fit, DVD chapters
  read straight from the IFO (no libdvdnav), "different edit" warning.
- Measures:
  - true detail confirmed by the other copies (cross-spectrum, "three-cornered hat"), in TV lines per picture
    height;
  - blockiness on the 8×8 grid and bits per pixel of the segment;
  - noise;
  - upscale clues (spectral cliff, inherited block grid, more pixels without more detail);
  - blended frames, burnt-in combing, motion cadence;
  - shown area / cropping, TV logos, wrong aspect ratio, crushed blacks.
- **Frame-exact clip export (1.3):** finds where the clip starts and ends inside a DVD title, VOB/MPG or long file
  (black + silence gaps, hard cuts, chapter marks, a reference copy, and the audio so the music is never clipped),
  asks with frame strips when unsure, and writes only the clip to MKV with EternalCut's splice engine: everything
  between keyframes copied byte for byte, only the boundary frames re-encoded at maximum quality (MPEG-2 q1 / H.264
  qp1). DVDs are located by the pack clock (SCR), no longer by whole cells.
- The analysis never re-encodes. Other exports are DVD sector copies, packet copies (EternalCut engine) or GOP-aligned byte cuts of
  MPEG-PS, always verified.
- **Edition (release) evaluation (1.2):** drop screenshots of the same frame from each edition, links to reviews and
  forum threads, or pasted text. EternalQuality aligns the screenshots and *measures* framing, colour/brightness shifts
  and grain/fine texture at a common scale (heavy DNR shows up as missing grain and texture), then a **free local AI**
  (Ollama + Qwen3-VL 4B, runs on the CPU) reads the texts and the measurements and recommends an edition, citing only
  the sources you gave. Optional: Claude through the Anthropic API (paid), which also searches the web by itself.
- Writes a self-contained HTML report (with a side-by-side magnifier) and a JSON provenance file.

From source: run `Iniciar_EternalQuality.bat` (Python + PySide6 6.12.0) or build `dist\EternalQuality\EternalQuality.exe` with
`Gerar_EXE.bat`. FFmpeg required. Tests: `python -m unittest discover -s tests -t .`
