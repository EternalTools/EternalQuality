<p align="center">
  <img src="icone.png" alt="EternalQuality" width="128">
</p>

# EternalQuality

> Several copies of the same music video (a VOB, an AVI, a YouTube MKV, a DVD chapter, a slice of a live show):
> **which one has the best picture?** EternalQuality compares them on the same frames, picks the best and explains
> **why**, then hands the winner to EternalDub **losslessly**. Part of the EternalTools family. Audio is not scored.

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
- Before/after slider: two aligned copies, one over the other, with a line you drag (mouse wheel zooms without
  smoothing). The side-by-side magnifier is still there.
- Writes a self-contained HTML report (with the slider and the side-by-side magnifier) and a JSON provenance file.

Run `Iniciar_EternalQuality.bat` (Python + PySide6 6.12.0) or build `dist\EternalQuality\EternalQuality.exe` with
`Gerar_EXE.bat`. FFmpeg required. Tests: `python -m unittest discover -s tests -t .`
