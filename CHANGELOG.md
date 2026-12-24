# EternalQuality — histórico

**Português**

## 1.5.1 (24/12/2026)

- **Conserto: no deslizador da Lupa a imagem "andava" quando a linha passava**, mesmo com dois arquivos iguais
  (a mesma cópia salva em dois lugares). O alinhamento automático de cada cópia com a de referência sempre achava
  alguns centésimos ou décimos de pixel de diferença, e a cópia era reamostrada com esse deslocamento: as duas metades
  ficavam fora de lugar por uma fração de pixel e um pouco mais macias.
  - Quando o alinhamento achado fica a menos de ⅓ de pixel da posição normal (o mesmo recorte levado à tela comum),
    vale a posição normal. Um deslocamento de verdade (⅓ de pixel para cima) continua corrigido.
  - Quadros iguais pixel a pixel aos da referência: a mesma geometria, sem conta nenhuma.
  - Cópias com o mesmo tamanho e o mesmo recorte que ficaram a menos de ⅓ de pixel uma da outra usam a mesma
    geometria.
  - De quebra, a mesma cópia em dois lugares agora tem **a mesma nota** (antes podia variar um pouco por causa desse
    deslocamento).

## 1.5 (24/12/2026)

- **Deslizador antes/depois na Lupa.** Duas cópias, uma sobre a outra, e uma linha no meio: à esquerda da linha uma
  cópia, à direita a outra, **no mesmo ponto da imagem** (as cópias são alinhadas na tela comum antes, então o mesmo
  pixel é o mesmo pedaço da cena nas duas). Abre com o 1º colocado à esquerda e o 2º à direita; dá para escolher
  qualquer par e trocar os lados (⇄).
  - Arrastar com o botão esquerdo (ou ← →, com Shift anda mais) move a linha.
  - Roda do mouse: zoom de 1× a 8× no ponto do mouse, **sem suavizar** (cada pixel vira um quadradinho, como na lupa
    lado a lado). Botão direito ou do meio: mover a imagem. Duplo clique: o quadro inteiro de novo.
  - O jeito antigo continua em **Lado a lado**.
- O relatório HTML também tem o deslizador (1º contra 2º) em cada instante da lupa.
- A comparação agora guarda a tela comum inteira de cada cópia, alinhada, em PNG (sem perda). O recorte alinhado é
  um pedaço dela, pixel por pixel.

## 1.4.1 (22/12/2026)

- **Conserto: "O FFmpeg não conseguiu ler os quadros da borda: -t value must be non-negative" ao exportar o clipe de
  um DVD em que cada clipe é uma célula com o relógio recomeçando** (o a-ha 2010 em `D:\A-HA 2010`: "The Sun Always
  Shines on T.V." é a célula 3, 7:32,40 → 12:09,56). Com a margem de 12 s, as pontas do pedaço caíam nas células
  vizinhas (2 e 4) e o programa escolhia entre essas duas: ficava com a célula 4, o clipe **seguinte**, e a borda do
  começo caía fora do pedaço. Agora o pedaço é a célula que tem mais do clipe, e a ponta numa descontinuidade do
  disco conta como borda de verdade ("começo/fim da célula do DVD").
- As janelas de procura das bordas ficam sempre dentro do pedaço (nunca mais um tempo negativo para o FFmpeg).
- **Conserto: som LPCM do DVD** ("O FFmpeg não conseguiu separar o som (faixa 1): No wav codec tag found for codec
  pcm_dvd"). O disco a-ha 2010 tem o som em LPCM 16 bits estéreo, e o Matroska não guarda esse formato como ele vem
  do disco. Agora a faixa vai como PCM comum (16 bits → `pcm_s16le`, 20/24 bits → `pcm_s24le`): **as mesmas amostras,
  bit a bit**, cada pacote do disco no mesmo horário; conferido pacote a pacote (MD5 das amostras). Vale para "Quadro
  exato" e "Só cópia" (e para o LPCM de Blu-ray, `pcm_bluray`).
  - O LPCM é desembalado a partir do começo da célula do DVD, não do começo do pedaço copiado. No LPCM de 20/24 bits
    os blocos de amostras podem ficar divididos entre pacotes, e o FFmpeg, começando no meio, perde o passo e tira
    ruído. A conferência não perceberia, porque compararia o pedaço com ele mesmo.
- **Conserto: pedaço que começa num GOP aberto** ("Não consegui descobrir o horário de todos os quadros"): os
  quadros B logo depois do 1º quadro-chave, que o decodificador descarta, voltam para a lista com o horário deles.
- **Bolinha da opção marcada:** no tema escuro o Windows não desenhava o ponto da opção escolhida ("Quadro exato"
  ficava sem bolinha e "Só cópia" parecia a marcada). Agora a marcada tem o ponto verde e o texto branco.
- Teste novo com um DVD de três clipes, um por célula, cada um com o relógio recomeçando: grava só a célula do meio,
  com os 750 quadros (só as pontas recodificadas), nada do vizinho.

## 1.4 (22/12/2026)

- **Interface em inglês.** O programa inteiro (janelas, avisos, registro e relatórios) agora existe em português e inglês. A escolha fica em **Opções** e vale para todas as ferramentas EternalTools; na primeira vez, segue o idioma do Windows. O EternalDub e o EternalSite continuam com a opção deles.
- **Pesquisa com IA:** em inglês, a resposta da IA também vem em inglês.

## 1.3 (21/12/2026)

- **Interface com texto mínimo (22/12/2026):** rótulos de 1 ou 2 palavras; explicações, codecs e regras aparecem ao parar o mouse (e no leitor de tela). Nada mudou no funcionamento.
- **Gravar só o clipe, no quadro exato.** Conserto do clipe "mal recortado" de um DVD: a 1.2 copiava as **células
  inteiras** do disco, e quando o clipe encostava em duas, o clipe seguinte vinha junto (no a-ha: 8 min 56 s).
  - O programa agora acha o **começo e o fim do clipe**: tela preta com silêncio, corte seco de imagem, marca de
    capítulo, o mesmo quadro de uma cópia de referência, começo/fim do arquivo. O som manda também: a introdução da
    música sobre a tela preta e o fim da música depois da imagem entram junto.
  - Antes de gravar mostra o 1º e o último quadro, com o motivo e a certeza. Quando não tem certeza, **pergunta**
    mostrando 24 quadros seguidos (com o som de cada um) para você clicar no certo. **Ajustar…** a qualquer hora.
  - Grava num MKV com o motor de emendas do **EternalCut 1.6.1**: tudo entre os quadros-chave copiado byte a byte; só
    os quadros das pontas até o quadro-chave mais perto recodificados na qualidade máxima (MPEG-2 q 1, ~50 dB). Ou
    "sem recodificar nada" (pode sobrar até ~½ s do vizinho). Tudo conferido.
  - No DVD o pedaço do clipe é achado pelos setores, pelo relógio dos pacotes do VOB (sem ler o disco inteiro).
  - Testado no DVD1 da a-ha Video Collection: capítulos 2, 3 e 4 com certeza alta; "Take On Me" gravado com 5.630 de
    5.644 quadros idênticos ao DVD e 14 recodificados nas pontas (~51 dB).
- O motor do EternalCut que vem junto passou da 1.1 para a 1.6.1 (`EternalCut_core.py` + `EternalCut_anuncios.py`).
- Horários com centésimos nas janelas do recorte (dá para ver a diferença de um quadro).
- O autoteste também acha as bordas e grava um clipe de teste no quadro exato com o FFmpeg instalado.

## 1.2 (11/12/2026)

- **Avaliar edições com IA local, grátis e sem conta:** o padrão agora é um modelo aberto rodando no seu PC pelo
  Ollama (Qwen3-VL 4B, 3,3 GB; roda no processador). **Preparar a IA local…** confere o Ollama e baixa o modelo com
  progresso. O Claude continua como opção (pago).
- **Capturas medidas pelo programa:** arraste screenshots do mesmo quadro em cada edição; o EternalQuality acha os
  pares, alinha (resoluções, proporções e cortes diferentes) e mede enquadramento, cor/brilho e grão/textura fina na
  mesma escala — o DNR exagerado aparece como falta de grão e textura. Recorte lado a lado de cada quadro. Funciona
  mesmo sem IA.
- **Links e texto colado:** o programa baixa as páginas e só os parágrafos sobre imagem vão para a IA; as fontes do
  veredito são só as que você deu.
- Opções em abas: **Comparação** e **Avaliação de edições (IA)**.

## 1.1 (11/12/2026)

- **Pesquisar releases (IA):** botão novo no alto da janela. Escreva o título (ou cole o link do TMDB) e o Claude,
  pela API da Anthropic, pesquisa análises e fóruns e diz qual edição em mídia física (DVD, Blu-ray, UHD…) tem a
  melhor imagem — DNR, master, cor, enquadramento, compressão, cortes —, com as fontes. Não precisa de arquivo.
  - Rastro ao vivo das buscas e páginas lidas; **Parar**; histórico; relatório HTML.
  - As fontes da lista vão junto como "minhas cópias" e a IA diz a qual edição cada uma corresponde.
  - Opções: chave da API (criptografada pelo Windows, com **Testar**), modelo, limite de buscas, chave do TMDB.
  - Busca/leitura da web no servidor da Anthropic; se o modelo não aceitar as ferramentas novas, usa as básicas.
    Tenta de novo sozinho quando a API está sobrecarregada.
- **DVD:** o IFO agora informa os idiomas e codecs de áudio e de legenda de cada título (aparecem no registro ao
  adicionar o DVD e vão para a pesquisa).

## 1.0 (06/12/2026)

Primeira versão.

- **Fontes:** compara várias cópias do mesmo clipe. Aceita arquivos (VOB, MPG, AVI, MKV, MP4, WEBM, TS, WMV…) e DVDs
  (pasta VIDEO_TS, a pasta do disco, IFO ou VOB de título), com o IFO lido pelo próprio programa. **Achar pelo
  nome…** procura nas pastas sem ligar para acentos, pontuação e letras cirílicas.
- **Localizar o clipe em arquivos longos:**
  - impressão digital da imagem;
  - velocidades 1, 24/25 (PAL) e 1000/1001;
  - ajuste ao quadro e cobertura (aviso de "outra edição");
  - no DVD, capítulos com a duração certa primeiro.
- **Medidas:**
  - detalhe verdadeiro por faixa (espectro cruzado entre as cópias; chapéu de três cantos com 3 ou mais fontes);
  - resolução útil em linhas de TV;
  - blocos 8×8, ruído, espectro (ampliação) e blocos herdados fora da grade;
  - movimento (idet, mesclas, pente, instantes por segundo);
  - área mostrada, logo de TV, proporção errada;
  - níveis e cores;
  - bitrate do trecho e bits por pixel equivalentes a MPEG-2.
- **Placar** com pesos ajustáveis e o texto "por que venceu / onde perde". Lupa lado a lado e gráfico do detalhe.
- **Exportar sem perda:**
  - cópia de setores do DVD;
  - motor do EternalCut 1.1 para MKV/MP4;
  - corte por GOP do MPEG-PS, conferido quadro a quadro;
  - arquivo inteiro como está.

  Depois, **Abrir no EternalDub**. Relatório HTML e JSON de proveniência.
- **Leitura segura de quadros:** no MPEG-PS a busca do FFmpeg às vezes cai depois do ponto pedido. A leitura começa
  antes e descarta pelo horário de cada quadro.

**English**

## 1.5.1 (2026-12-24)

- **Fix: in the Magnifier slider the picture "moved" as the line passed**, even with two identical files (the same
  copy saved in two places). The automatic alignment of each copy with the reference always found a few hundredths
  or tenths of a pixel of difference, and the copy was resampled with that offset: the two halves were off by a
  fraction of a pixel and slightly softer.
  - When the alignment found is within ⅓ pixel of the normal position (the same crop taken to the common screen), the
    normal position is used. A real shift (⅓ pixel or more) is still corrected.
  - Frames identical pixel for pixel to the reference's: the same geometry, no estimate at all.
  - Copies with the same size and crop that ended up within ⅓ pixel of each other share the same geometry.
  - As a bonus, the same copy in two places now gets **the same score** (it could differ slightly because of that
    offset).

## 1.5 (2026-12-24)

- **Before/after slider in the Magnifier.** Two copies, one over the other, with a line in the middle: one copy left
  of the line, the other right of it, **on the same point of the picture** (the copies are aligned to the common
  screen first, so the same pixel is the same piece of the scene in both). Opens with 1st place on the left and 2nd
  on the right; pick any pair and swap sides (⇄).
  - Drag with the left button (or ← →, Shift for bigger steps) to move the line.
  - Mouse wheel: 1× to 8× zoom on the mouse point, **unsmoothed** (each pixel becomes a little square, like the
    side-by-side magnifier). Right or middle button: pan. Double-click: whole frame again.
  - The old view is still there under **Side by side**.
- The HTML report also has the slider (1st vs 2nd) at each magnifier instant.
- The comparison now keeps each copy's whole common screen, aligned, as PNG (lossless). The aligned crop is a piece
  of it, pixel for pixel.

## 1.4.1 (2026-12-22)

- **Fix: "FFmpeg could not read the border frames: -t value must be non-negative" when exporting a clip from a DVD
  where every clip is its own cell with the clock restarting.** The work piece is now the cell holding most of the
  clip (1.4 picked one of the neighbour cells, i.e. the next clip); a piece edge at a disc discontinuity counts as a
  real border. Border search windows always stay inside the piece.
- Radio buttons: the selected option now shows a green dot (the dark theme hid it on Windows).
- Fix: DVD LPCM audio (`pcm_dvd`; also `pcm_bluray`) can't go into Matroska as-is. It is now written as plain PCM
  with the very same samples (bit for bit), unpacked from the start of the DVD cell (20/24-bit LPCM decoded from
  the middle of a stream turns into noise). Pieces starting on an open GOP are read correctly.

## 1.4 (2026-12-22)

- **English interface.** The whole program (windows, messages, log and reports) is now available in Portuguese and English. The choice is in **Options** and applies to all EternalTools; the first time, it follows the Windows language. EternalDub and EternalSite keep their own option.
- **AI research:** in English, the AI also answers in English.

## 1.3 (2026-12-21)

- **Frame-exact clip export.** Fixes clips cut from DVDs that included the next clip (1.2 copied whole DVD cells).
  Clip boundaries are detected from black+silence gaps, hard cuts, chapter marks, a reference copy and the file edges,
  extended to keep the music intro/outro; the user confirms first/last frames and is asked (24-frame strip with audio)
  when confidence is low. Written to MKV with EternalCut 1.6.1's splice engine: byte-exact between keyframes, only the
  boundary frames re-encoded at max quality (or a no-re-encode mode). DVD pieces are located via the VOB pack clock.
- Bundled EternalCut engine updated from 1.1 to 1.6.1. Self-test covers the new flow.

## 1.2 (2026-12-11)

- **Free local AI by default:** an open model running on the PC through Ollama (Qwen3-VL 4B, CPU-friendly), with a
  setup dialog that downloads the model. Claude stays as a paid option.
- **Measured screenshots:** same-frame screenshots of each edition are paired, aligned and measured for framing,
  colour/brightness and grain/fine texture at a common scale (heavy DNR = missing grain and texture), with
  side-by-side crops. Works without any AI.
- **Links and pasted text** are read for the AI (only picture-related paragraphs); the verdict cites only them.

## 1.1 (2026-12-11)

- **Release research (AI):** new button. Type a title or paste a TMDB link; Claude (Anthropic API, server-side web
  search + web fetch) reads reviews and forum reports and recommends the physical-media edition with the best picture,
  with sources. No file needed; listed sources are sent as "my copies". Live trail, stop, history, HTML report.
  API key stored with Windows DPAPI.
- **DVD:** audio and subtitle languages/codecs are read from the IFO.

## 1.0 (2026-12-06)

First release: compares copies of the same music video (files and DVDs) and picks the one with the best picture.

- Finds the clip inside long files.
- Measures verified detail, compression, noise, motion defects, framing, logos, aspect and levels.
- Explains why the winner won.
- Exports losslessly (DVD sectors, EternalCut engine, GOP-aligned MPEG-PS cut) and opens EternalDub.
