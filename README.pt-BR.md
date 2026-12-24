<p align="center">
  <img src="icone.png" alt="EternalQuality" width="128">
</p>

# EternalQuality

> Você baixou o mesmo videoclipe de vários lugares — um VOB, um AVI, um MKV do YouTube, o capítulo de um DVD de
> compilação, o trecho de uma live. **Qual tem a melhor imagem?** O EternalQuality compara todas nos mesmos quadros,
> aponta a melhor e explica **por que** ela venceu. Depois, leva a vencedora para o EternalDub **sem perder nada**.

**⬇️ O jeito mais fácil:** baixe o **[EternalTools-Instalador.exe](https://github.com/EternalTools/EternalTools/releases/latest/download/EternalTools-Instalador.exe)**, abra e clique em **Instalar** no EternalQuality. Ele cuida do FFmpeg e das atualizações, e não precisa de Python. Se o Windows avisar, clique em **Mais informações ▸ Executar assim mesmo**. [Conheça o EternalTools](https://github.com/EternalTools/EternalTools).

<!-- imagens -->
<p align="center">
  <img src="docs/demo.gif" alt="O EternalQuality compara três cópias da mesma cena e aponta a melhor" width="760">
</p>

<p align="center">
  <a href="docs/resultado.png"><img src="docs/resultado.png" alt="A vencedora e o porquê" title="A vencedora e o porquê" width="380"></a>
  <a href="docs/lupa.png"><img src="docs/lupa.png" alt="O mesmo quadro nas três cópias" title="O mesmo quadro nas três cópias" width="380"></a>
</p>

<sub>Nas imagens: <i>Viagem à Lua</i> (Georges Méliès, 1902), em domínio público (Wikimedia Commons e Internet Archive).</sub>
<!-- /imagens -->

Da família **EternalTools** (EternalDub, EternalCut, EternalFanEdit, EternalRemux, EternalTube, Ambário…).
**Só a imagem conta**: o áudio original não entra na nota, porque a música boa entra depois, pelo EternalDub.

**Idioma:** português ou inglês, em **Opções**. A escolha vale para todas as ferramentas EternalTools (o EternalDub e o EternalSite têm a opção deles).

---

## Como abrir

- **Pelo EternalTools (o mais fácil):** baixe o [instalador](https://github.com/EternalTools/EternalTools/releases/latest/download/EternalTools-Instalador.exe) e clique em **Instalar** no canal
  **EternalQuality**.
- **Pelo código:** dois cliques em `Iniciar_EternalQuality.bat`. Na primeira vez ele instala o que falta (PySide6
  6.12.0, numpy e Pillow), **sem `--upgrade`**: não troca a versão do PySide6 que já funciona.
- **Como programa:** dois cliques em `Gerar_EXE.bat` e depois use `dist\EternalQuality\EternalQuality.exe`.
  O `Gerar_EXE.bat` roda um autoteste no .exe antes de dizer "Pronto".

Precisa do **FFmpeg** (o mesmo do EternalDub; `winget install Gyan.FFmpeg`). O FFmpeg *essentials* basta. O DVD é
lido pelo próprio EternalQuality, sem libdvdnav.

## Usando

1. **Junte as fontes:** arraste arquivos e pastas de DVD para a janela, ou use **+ Arquivos…** e **+ DVD (pasta
   VIDEO_TS)…**. O botão **Achar pelo nome…** procura nas suas pastas (no `D:\`, por exemplo). Ele ignora acentos,
   pontuação e até o "А" cirílico das pastas de torrent: `sun always shines tv` acha
   `03. The Sun Always Shines On T.V..VOB` e `03 The sun always shines on TV 1985.avi`.
2. **Comparar.** A referência (★) é o arquivo mais curto, normalmente o clipe sozinho. Nos arquivos longos (DVD de
   compilação, live, programa de TV), o EternalQuality **acha o clipe sozinho**. Num DVD, primeiro confere os
   capítulos com a duração certa.
   - Se **todas** as fontes forem longas, marque o trecho numa delas: botão direito ▸ **Trecho do clipe…**, depois o
     capítulo ou o começo/fim.
3. **Leia o resultado.**
   - **Resultado:** o vencedor, *por que venceu* (contra o 2º), *onde perde* e o placar por critério.
   - **Lupa:** o mesmo instante em todas as fontes, com o quadro inteiro e o mesmo recorte alinhado, ampliado sem
     suavizar.
   - **Detalhe por faixa:** gráfico do detalhe de cada cópia.
   - **Fichas:** os dados técnicos de cada fonte.
4. **Exportar o vencedor (sem perda)** e **Abrir no EternalDub**. Do EternalDub, o vídeo com a música boa vai para o
   **Ambário**. Junto vão um relatório HTML e um JSON com todas as medidas (a proveniência da cópia escolhida).

## O que é medido

Todas as fontes são medidas **nos mesmos quadros** do clipe, então a diferença entre elas é a cópia, não a cena.

| Critério (peso padrão) | O que conta |
|---|---|
| **Resolução real** (35) | Detalhe *confirmado pelas outras cópias*, faixa por faixa, em **linhas de TV por altura** (DVD ≈ 500, VHS ≈ 240). O que só uma cópia tem não conta como detalhe. |
| **Compressão** (20) | Degrau nas bordas da grade 8×8 (blocos) e bits por pixel do **trecho** (num DVD de compilação, cada clipe tem o seu). |
| **Ruído e artefatos** (10) | Energia que só aquela cópia tem: ruído, chuvisco, "mosquitos", blocos. |
| **Movimento** (15) | Quadros **mesclados** (conversão PAL↔NTSC mal feita), **pente** queimado num arquivo progressivo, instantes de movimento por segundo (uma cópia desentrelaçada para 25 qps perde metade do movimento das partes em vídeo). |
| **Imagem completa** (15) | Quanto da cena aparece (uma cópia corta as laterais?), **logo de TV / marca d'água**, **proporção errada**. A proporção se conserta sem perda, mudando só a marca no MKV. |
| **Cores e níveis** (5) | Pretos esmagados, brancos estourados, cores desbotadas em relação às outras. |

Os pesos mudam em **Opções**, e o placar é refeito na hora, sem comparar de novo.

**Indícios de ampliação (upscale):**
- espectro com "penhasco": o detalhe acaba de repente bem antes do limite do arquivo nas duas direções;
- uma cópia com **mais pixels** que outra, mas **sem mais detalhe confirmado**;
- degrau periódico **fora** da grade 8×8: blocos de uma compressão anterior que foi ampliada, ou seja, cópia de
  cópia;
- etiquetas de programas de IA (Topaz, ESRGAN…);
- detalhe acima do que as outras cópias mostram e quase sem ruído. Isso pode ser um scan novo do filme **ou**
  reconstrução por IA, e o relatório diz que não dá para confirmar.

### Como o "detalhe verdadeiro" é medido

1. Cada fonte é alinhada numa **tela comum** (escala e posição ao centésimo de pixel, por Gauss-Newton em pirâmide,
   com pesos robustos: um logo ou um defeito não puxa o alinhamento).
2. A imagem é dividida em pedaços. O **espectro cruzado** entre as cópias separa o que é da cena (igual em todas) do
   que é ruído ou artefato (só naquela cópia).
3. Com **3 fontes ou mais**, o "chapéu de três cantos" (|G_ij|·|G_ik|/|G_jk|) estima o sinal e o ruído de cada uma.
   Com **2**, só o detalhe em comum é verificável, e o app avisa isso.

## Avaliar edições (releases) — IA local grátis (1.2)

Antes de baixar ou comprar: **qual edição em mídia física tem a melhor imagem?** O botão **🔎 Avaliar edições (IA)…**
(no alto da janela) abre uma janela onde você escreve o título e junta o material. **Não precisa de arquivo de vídeo.**

**O material (abas):**

- **Capturas:** arraste screenshots do **mesmo quadro** em cada edição — as comparações do caps-a-holic e do
  DVDBeaver, ou quadros que você mesmo salvou — e escreva a edição de cada uma (o programa chuta pelo nome da pasta ou
  do arquivo: `BD_JP_01.png` → "BD JP"). PNG de preferência: JPEG apaga grão.
- **Links:** um por linha (análises, tópicos de fórum, blogs). O EternalQuality baixa a página e só os parágrafos que
  falam de imagem (DNR, grão, cor, corte, master, compressão… em inglês, italiano, francês, espanhol) vão para a IA.
- **Texto colado:** para páginas que não abrem direto (login, proteção contra robôs).
- **Minhas cópias:** as fontes da lista principal (padrão, proporção, duração, idiomas do DVD lidos do IFO…), para a
  IA dizer a qual edição cada uma corresponde.

**O que acontece:**

1. **As capturas são medidas pelo próprio EternalQuality (sem IA, sempre o mesmo resultado).** Ele acha o mesmo quadro
   em cada edição e alinha tudo, mesmo com resoluções, proporções (DVD anamórfico 720×576) e cortes diferentes. Depois
   mede:
   - **enquadramento:** quanto de imagem falta de cada lado em relação à edição que mais mostra;
   - **cor e brilho** na área que todas mostram: dourado/amarelado, azulado, esverdeado, mais escura, sombras
     fechadas, pretos esmagados, brancos estourados, saturação;
   - **grão e textura fina na mesma escala para todas** (a da edição de menor resolução, para ser justo). **DNR
     exagerado** aparece como grão e textura muito abaixo da edição que mais preserva, mesmo com mais resolução — a
     "pele de cera";
   - **resolução nativa** e penhasco no espectro (ampliação de fonte menor).

   Mostra também um **recorte lado a lado** do mesmo pedaço em cada edição.
2. **A IA lê os textos e as medidas** e escreve o veredito: edição recomendada e o porquê, um cartão por edição, o que
   não deu para confirmar e as fontes (só as que você deu — a IA não inventa links).

**A IA local (padrão): grátis, sem conta, no seu PC.** Usa o [Ollama](https://ollama.com) com o modelo **Qwen3-VL
4B** (3,3 GB; lê texto e imagem). Sem placa de vídeo ela roda no processador: uma avaliação leva de 2 a 6 minutos.
Para preparar, uma vez só:

1. Instale o Ollama (ollama.com/download, grátis). Ele fica aberto perto do relógio do Windows.
2. Na janela de avaliação, **Preparar a IA local…** ▸ **Baixar o modelo** (o próprio Ollama baixa, com progresso).

Em **Opções ▸ Avaliação de edições (IA)** dá para trocar o modelo (2B: mais rápido e simples; 8B: melhor, bem lento
sem placa de vídeo; ou qualquer outro do Ollama), o endereço do Ollama e quanto texto a IA lê de uma vez. A caixa
**Mostrar as capturas para a IA também** manda os recortes para ela olhar (lento sem placa de vídeo; as medidas já vão
sempre). Sem o Ollama, as capturas ainda são medidas.

A IA local **não pesquisa sozinha**: ela avalia o que você dá. Para uma pesquisa automática na internet existe a opção
**Claude** (pago, pela API da Anthropic; precisa de chave em Opções, cobrança por uso: tokens + US$ 10 a cada 1.000
buscas). Ele também lê os seus links e as medidas das capturas.

Cada avaliação fica guardada (**Avaliações anteriores**) e vira um relatório HTML com **Salvar relatório…**. A IA
resume o que recebeu: confira nas fontes antes de comprar.

<p align="center"><img src="docs/pesquisa.png" alt="Avaliar edições" width="760"></p>

## Arquivos longos (DVD, live, compilação)

- **Impressão digital:** 1 quadro a cada 0,5 s da área útil, reduzido a 32×24 em cinza e normalizado. Não depende de
  resolução, codec, bordas ou proporção.
- **Velocidades testadas:** a mesma, **24→25 qps** (filme passado para PAL é 4% mais rápido) e 1000/1001.
- **Ajuste fino:** acerta o quadro em janelas no começo, no meio e no fim.
- **Cobertura:** se menos de 75% do clipe bate, é **outra edição**, por exemplo o *RockAmerica Remix*. O app avisa e
  compara só as partes iguais.
- **DVD:** o IFO é lido pelo programa (títulos, capítulos, células, setores). Cada trecho contínuo de células é lido
  pelos **bytes exatos** (`subfile`/`concat` do FFmpeg), então horários que recomeçam a cada célula não atrapalham.

## Gravar só o clipe, no quadro exato (1.3)

Quando o vencedor é um **capítulo de DVD, um VOB/MPG ou um arquivo longo** (live, compilação), **Exportar o clipe do
vencedor…** acha onde o clipe começa e termina e grava **só o clipe**, nada do clipe vizinho.

1. **Pedaço de trabalho:** só o clipe ±12 s, copiado sem perda. No DVD, o programa acha os setores pelo relógio que
   cada pacote do VOB traz, sem ler o disco inteiro e sem depender das células (a 1.2 copiava as células inteiras: no
   a-ha, uma célula que passava do fim do clipe trazia o clipe seguinte junto).
2. **Bordas:** cada quadro e o som das pontas são lidos e comparados (a leitura do EternalCut e a "assinatura" de cada
   quadro do EternalFanEdit). Candidatos:
   - tela preta com silêncio entre os clipes (o clipe começa no 1º quadro com imagem; o fade-in entra inteiro);
   - corte seco de imagem (com ou sem o som parando);
   - a marca de capítulo do DVD/MKV;
   - o mesmo quadro da cópia de referência, quando ela é só o clipe;
   - o começo ou o fim do próprio arquivo.

   O **som** manda também: se a música começa sobre a tela preta ou continua depois da imagem, a borda vai até onde o
   som vai. Nunca corta o começo ou o fim da música.
3. **Conferir e perguntar:** antes de gravar aparece o 1º e o último quadro do clipe, com o porquê e a certeza. Se o
   programa não tem certeza (um corte seco com a música continuando, por exemplo), ele **pergunta**: mostra 24 quadros
   seguidos, com o som de cada um, e você clica no quadro certo. **Ajustar…** abre a mesma escolha a qualquer hora.
4. **Gravar** (num `.mkv`, pelo motor de emendas do EternalCut):
   - **Quadro exato** (padrão): tudo entre os quadros-chave é copiado **byte a byte**. Só os quadros das pontas até o
     quadro-chave mais perto (no máximo ~½ s em cada ponta) são recodificados, na qualidade máxima (MPEG-2 q 1,
     ~50 dB, o mais perto de sem perda que o MPEG-2 chega; H.264 qp 1).
   - **Sem recodificar nada:** do quadro-chave de antes até o de depois; pode sobrar até ~½ s do vizinho em cada ponta.

   Tudo é conferido: cada pacote copiado igual ao do disco (MD5), os quadros copiados em volta das emendas
   decodificando idênticos, os recodificados acima de 40 dB, o som no horário.

No DVD1 da *a-ha Video Collection*: os clipes dos capítulos 2, 3 e 4 foram achados com certeza alta. No capítulo 2
("Take On Me"), o logo da Rhino antes da marca ficou de fora, o clipe começa no 1º quadro do "TAKE ON ME" aparecendo e
termina no último quadro do fade-out: 3 min 46 s, 5.644 quadros, 5.630 copiados byte a byte do DVD e 12 + 2
recodificados nas pontas (~51 dB, cada um no quadro certo), som AC3 copiado pacote por pacote.

## Outras exportações (sem perda)

| O vencedor é… | O que acontece |
|---|---|
| o clipe sozinho | Nada a cortar: vai para o EternalDub como está (ou é copiado byte a byte, com SHA-256 conferido). |
| capítulo de DVD, VOB/MPG, live ou compilação | **Só o clipe, no quadro exato** (acima). |
| vídeo que não é MPEG-2 nem H.264 sem quadros B (HEVC, H.264 com B…) | O clipe sai do quadro-chave de antes, sem recodificar (motor do EternalCut: pacotes copiados, conferência pacote a pacote). |

Se algo não confere, o arquivo fica com `_NAO_CONFERIDO` no nome. Nunca grava por cima de nada.

## Pastas e arquivos

| | |
|---|---|
| `~\.eternalquality\config.json` | opções (pesos, pastas de busca, pasta de saída, FFmpeg, EternalDub) |
| `.eternalquality-peca-*` na pasta de saída | pedaço de trabalho do recorte (apagado no fim; se ficar um, pode apagar) |
| `~\.eternalquality\pesquisas\` | as avaliações de edições (JSON + recortes PNG; viram relatório em **Salvar relatório…**) |
| `~\.eternalquality\segredo_*.bin` | chaves da API (Anthropic, TMDB), criptografadas pelo Windows |
| `~\.eternalquality\cache\` | impressões digitais (refeitas se o arquivo ou o FFmpeg mudar; dá para limpar em Opções) |
| `Vídeos\EternalQuality\<clipe>\` | o exportado, `<clipe> - EternalQuality.html` (relatório) e `<clipe>.eternalquality.json` |

## Testes

`python -m unittest discover -s tests -t .`

A mídia é gerada pelo FFmpeg com defeitos conhecidos: cópia boa, com blocos, ampliada, com logo, esticada, dentro de
um arquivo longo, 4% mais rápida e dentro de um DVD feito pelo `dvdauthor`, se instalado. Também lê o IFO real do
DVD1 da *a-ha Video Collection* (`tests/dados`). A avaliação de edições é testada com capturas sintéticas de três
"edições" com defeitos conhecidos (DNR, filtro dourado, cortes, DVD anamórfico) e contra servidores falsos do Ollama e
da API do Claude (streaming, `pause_turn`, erros), sem internet, sem modelo e sem chave.
