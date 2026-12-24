# SPDX-License-Identifier: MIT
# -*- coding: utf-8 -*-
"""EternalQuality_en.py - interface em inglês: {texto em português: texto em inglês}.

A chave é o modelo exato passado a _t() no código, com os mesmos campos (%s, %d, {nome}...). Para melhorar uma
tradução, mude só o segundo texto. tests/test_idioma.py (ou rodar este arquivo) confere campos e sobras.
"""

EN = {
    "Arraste para comparar":
        "Drag to compare",
    "Escolha duas cópias":
        "Pick two copies",
    "Deslizar":
        "Slider",
    "Uma cópia sobre a outra, alinhadas: arraste a linha para comparar":
        "One copy over the other, aligned: drag the line to compare",
    "Lado a lado":
        "Side by side",
    "Todas as cópias, uma ao lado da outra":
        "All copies, next to each other",
    "Cópia à esquerda da linha":
        "Copy on the left of the line",
    "Cópia à direita da linha":
        "Copy on the right of the line",
    "Trocar os lados":
        "Swap sides",
    "As duas cópias alinhadas, no mesmo ponto da imagem. Arraste a linha (ou ← →). Roda do mouse: zoom "
    "no ponto do mouse, sem suavizar. Botão direito ou do meio: mover. Duplo clique: quadro inteiro.":
        "Both copies aligned, on the same point of the picture. Drag the line (or ← →). Mouse wheel: zoom on the "
        "mouse point, without smoothing. Right or middle button: pan. Double-click: whole frame.",
    "O arquivo não tem vídeo.":
        "The file has no video.",
    "Lendo o arquivo inteiro (imagem pequena, som e lista de pacotes)...":
        "Reading the whole file (small picture, sound and packet list)...",
    "O FFmpeg não conseguiu ler o arquivo:\n%s":
        "FFmpeg could not read the file:\n%s",
    "  %d quadros do vídeo não têm horário no arquivo (normal em MPEG-PS): lendo o tipo de cada quadro para "
    "completar...":
        "  %d video frames have no timestamp in the file (normal in MPEG-PS): reading each frame's type to fill "
        "them in...",
    "Não consegui descobrir o horário de todos os quadros deste arquivo (%d sem horário). Tente remuxar "
    "antes para MKV (sem recodificar).":
        "Could not work out the timestamp of every frame in this file (%d without one). Try remuxing it to MKV "
        "first (without re-encoding).",
    "  %d cortes de imagem com silêncio.":
        "  %d picture cuts with silence.",
    "  %d trechos de som que passam de novo mais adiante (comerciais repetidos).":
        "  %d stretches of sound that air again later (repeated commercials).",
    "%d comercia%s de duração padrão (%s)":
        "%d commercial%s of standard length (%s)",
    "l":
        "",
    "is":
        "s",
    "o mesmo som passa de novo em %s":
        "the same sound airs again at %s",
    "trecho sozinho entre dois cortes com silêncio, bem mais claro que o show":
        "a lone clip between two cuts with silence, much brighter than the show",
    "pedaço logo depois de um intervalo, fora da duração padrão: confira":
        "a piece right after a break, not a standard length: check it",
    "; vai até o fim do arquivo":
        "; runs to the end of the file",
    "; desde o começo do arquivo":
        "; from the start of the file",
    "%.1f s fora da duração padrão":
        "%.1f s off the standard length",
    "%d comercia%s (%s)":
        "%d commercial%s (%s)",
    "intervalo":
        "break",
    "vinheta / encerramento":
        "ident / closing",
    "cartões de patrocínio / vinheta do canal":
        "sponsor cards / channel ident",
    "noticiário":
        "news",
    "no fim da transmissão":
        "at the end of the broadcast",
    "na abertura":
        "at the opening",
    "entre partes do show":
        "between parts of the show",
    "  %d trecho(s) fora do show: %s":
        "  %d part(s) outside the show: %s",
    "imagem quase parada com locutor (estúdio, gráficos, cartazes)":
        "nearly still picture with an announcer (studio, graphics, cards)",
    "cartões claros e parados (\"提供\", logotipos, \"THE END\")":
        "bright, still cards (\"提供\", logos, \"THE END\")",
    "imagem mais clara e parada que o show, em silêncio":
        "picture brighter and stiller than the show, in silence",
    "fora do show %s — %s (~%d s): %s":
        "outside the show %s — %s (~%d s): %s",
    "Não consegui decodificar os quadros em volta de %s.":
        "Could not decode the frames around %s.",
    "não consegui reler a fronteira em tamanho cheio":
        "could not reread the boundary at full size",
    "no %s há uma troca de imagem mais forte %d quadro(s) %s: confira":
        "at the %s there is a stronger picture change %d frame(s) %s: check it",
    "começo":
        "start",
    "fim":
        "end",
    "antes":
        "before",
    "depois":
        "after",
    "último do show (1º campo)":
        "last of the show (1st field)",
    "1º da propaganda (2º campo)":
        "1st of the commercial (2nd field)",
    "último do show":
        "last of the show",
    "1º da propaganda":
        "1st of the commercial",
    "último da propaganda (1º campo)":
        "last of the commercial (1st field)",
    "1º do show (2º campo)":
        "1st of the show (2nd field)",
    "último da propaganda":
        "last of the commercial",
    "1º do show":
        "1st of the show",
    "Arquivo já lido antes (cache).":
        "File already read before (cache).",
    "Procurando os intervalos comerciais...":
        "Looking for the commercial breaks...",
    "Afinando cada fronteira no quadro (e no campo) exato...":
        "Refining each boundary to the exact frame (and field)...",
    "Quadro exato (recodifica só o pedacinho de cada emenda)":
        "Exact frame (re-encodes only the small piece at each splice)",
    "Sem recodificar nada (pode sobrar até ~0,5 s de propaganda em cada emenda)":
        "No re-encoding at all (up to ~0.5 s of commercial may remain at each splice)",
    "O vídeo é %s: a emenda no quadro exato está pronta para MPEG-2 (TV, DVD, gravador de DVD) e H.264. Use "
    "\"Mandar os trechos do show para a Lista\" e grave cada trecho.":
        "The video is %s: exact-frame splicing is ready for MPEG-2 (TV, DVD, DVD recorder) and H.264. Use \"Send "
        "the show clips to the List\" and save each clip.",
    "Este H.264 tem quadros B: a emenda no quadro exato ainda só funciona em H.264 sem quadros B (como os "
    "vídeos de celular, de captura e vários do YouTube). Use \"Mandar os trechos do show para a Lista\" e "
    "grave cada trecho.":
        "This H.264 has B-frames: exact-frame splicing still only works on H.264 without B-frames (such as "
        "phone, capture and many YouTube videos). Use \"Send the show clips to the List\" and save each clip.",
    "Plano da emenda inconsistente em %s (aviso para o desenvolvedor).":
        "Inconsistent splice plan at %s (note for the developer).",
    "Sem recodificar: em cada emenda pode sobrar até meio segundo de propaganda.":
        "No re-encoding: up to half a second of commercial may remain at each splice.",
    "Este FFmpeg não tem o libx264 (o codificador de H.264): não dá para recodificar as emendas. Use o modo "
    "\"Sem recodificar nada\" ou instale o FFmpeg completo.":
        "This FFmpeg does not have libx264 (the H.264 encoder): the splices cannot be re-encoded. Use the \"No "
        "re-encoding at all\" mode or install the full FFmpeg.",
    "O FFmpeg não conseguiu codificar MPEG-2 para as emendas:\n%s":
        "FFmpeg could not encode MPEG-2 for the splices:\n%s",
    "FFmpeg não encontrado.":
        "FFmpeg not found.",
    "O FFmpeg não conseguiu recodificar a emenda:\n%s":
        "FFmpeg could not re-encode the splice:\n%s",
    "Este vídeo H.264 tem quadros com duração diferente (buracos na linha do tempo): a gravação inteira "
    "ainda não sabe lidar com isso. Use \"Mandar os trechos do show para a Lista\".":
        "This H.264 video has frames of different durations (gaps in the timeline): saving it whole is not "
        "supported yet. Use \"Send the show clips to the List\".",
    "Separando o som do show (faixa %d de %d)...":
        "Extracting the show's sound (track %d of %d)...",
    "O FFmpeg não conseguiu separar o som (faixa %d):\n%s":
        "FFmpeg could not extract the sound (track %d):\n%s",
    "Recodificando %d quadros nas emendas (%s, qualidade máxima)...":
        "Re-encoding %d frames at the splices (%s, maximum quality)...",
    "Gravando o show sem as propagandas (vídeo copiado byte a byte)...":
        "Writing the show without the commercials (video copied byte for byte)...",
    "O FFmpeg que grava o arquivo parou no meio:\n%s":
        "The FFmpeg writing the file stopped midway:\n%s",
    "O FFmpeg não conseguiu ler o vídeo do arquivo:\n%s":
        "FFmpeg could not read the file's video:\n%s",
    "O vídeo do arquivo acabou antes do esperado (%d de %d pacotes).":
        "The file's video ended earlier than expected (%d of %d packets).",
    "O pacote %d do vídeo não tem o tipo de quadro esperado (aviso para o desenvolvedor).":
        "Video packet %d does not have the expected frame type (note for the developer).",
    "O FFmpeg não conseguiu gravar o arquivo:\n%s":
        "FFmpeg could not write the file:\n%s",
    "Não consegui ler os pacotes de %s:\n%s":
        "Could not read the packets of %s:\n%s",
    "Não consegui ler a ordem dos pacotes do arquivo novo:\n%s":
        "Could not read the packet order of the new file:\n%s",
    "Conferindo os pacotes de vídeo do arquivo novo...":
        "Verifying the new file's video packets...",
    "O vídeo novo tem %d quadros; deveria ter %d.":
        "The new video has %d frames; it should have %d.",
    "O pacote de vídeo copiado %d (%s) não ficou idêntico ao do arquivo.":
        "Copied video packet %d (%s) is not identical to the one in the file.",
    "O pacote de vídeo %d mudou de tamanho.":
        "Video packet %d changed size.",
    "Um quadro do vídeo novo ficou %.1f ms fora do horário certo.":
        "A frame of the new video is %.1f ms off its correct time.",
    "Conferindo se o som e a imagem estão bem misturados no arquivo...":
        "Checking that sound and picture are properly interleaved in the file...",
    "O som e a imagem ficaram mal misturados no arquivo novo (um pedaço de uma faixa foi gravado %.0f s "
    "depois do lugar). Os players (VLC, Kodi) tocariam sem som ou pulando.":
        "Sound and picture are badly interleaved in the new file (a piece of one track was written %.0f s after "
        "its place). Players (VLC, Kodi) would play it without sound or skipping.",
    "Vídeo: %d quadros; %d pacotes copiados idênticos ao arquivo (MD5) e %d quadros recodificados nas "
    "emendas; todos no horário certo (diferença máxima %.1f ms, o MKV guarda milissegundos).":
        "Video: %d frames; %d copied packets identical to the file (MD5) and %d frames re-encoded at the "
        "splices; all at the correct time (maximum difference %.1f ms, MKV stores milliseconds).",
    "Conferindo o áudio %d...":
        "Verifying audio %d...",
    "O áudio %d tem %d pacotes; deveria ter %d.":
        "Audio %d has %d packets; it should have %d.",
    "Um pacote do áudio %d não ficou idêntico ao do arquivo (em %s).":
        "A packet of audio %d is not identical to the one in the file (at %s).",
    "Um pacote do áudio %d ficou %.1f ms fora do horário certo.":
        "A packet of audio %d is %.1f ms off its correct time.",
    "Áudio %d: %d pacotes copiados idênticos ao arquivo, cada um no lugar exato (sincronia com o vídeo igual "
    "à do arquivo em cada trecho; diferença máxima %.1f ms).":
        "Audio %d: %d copied packets identical to the file, each in its exact place (sync with the video as in "
        "the file in every part; maximum difference %.1f ms).",
    "Conferindo os quadros em volta de cada emenda...":
        "Verifying the frames around each splice...",
    "O quadro recodificado de %s ficou diferente demais do original (%.1f dB).":
        "The re-encoded frame at %s is too different from the original (%.1f dB).",
    "O quadro copiado de %s não ficou idêntico ao original depois da emenda.":
        "The copied frame at %s is not identical to the original after the splice.",
    "Som e imagem bem misturados no arquivo (o maior atraso entre as faixas é de %.1f s): os players tocam "
    "os dois juntos.":
        "Sound and picture properly interleaved in the file (the largest lag between tracks is %.1f s): players "
        "play both together.",
    "Emendas: %d quadros copiados em volta delas decodificam idênticos ao arquivo%s.":
        "Splices: %d copied frames around them decode identical to the file%s.",
    "; os %d recodificados ficaram a %.1f dB ou mais do original (acima de 40 dB não se vê diferença)":
        "; the %d re-encoded ones are %.1f dB or more from the original (above 40 dB no difference is visible)",
    "Não consegui gerar o vídeo de teste:\n%s":
        "Could not generate the test video:\n%s",
    "A releitura das fronteiras errou o quadro (%.3f / %.3f).":
        "Rereading the boundaries missed the frame (%.3f / %.3f).",
    "%d quadros recodificados; %s":
        "%d frames re-encoded; %s",
    "MKV sem perda":
        "Lossless MKV",
    "MP4 sem perda":
        "Lossless MP4",
    "MP4 para editar no celular":
        "MP4 for phone editing",
    "janela curta (%s)":
        "short window (%s)",
    "O FFmpeg não foi encontrado (ffmpeg e ffprobe).":
        "FFmpeg was not found (ffmpeg and ffprobe).",
    "Este FFmpeg é antigo demais (falta o filtro '%s' com a opção '%s'). Instale o FFmpeg 6 ou mais novo.":
        "This FFmpeg is too old (the '%s' filter lacks the '%s' option). Install FFmpeg 6 or newer.",
    "filtro":
        "filter",
    "FFmpeg não encontrado (%s). Instale o FFmpeg ou indique o caminho em Opções.":
        "FFmpeg not found (%s). Install FFmpeg or set its path in Options.",
    "Digite um tempo (por exemplo 1:02:03.456).":
        "Type a time (for example 1:02:03.456).",
    "Para usar quadros (hh:mm:ss:qq) o filme precisa estar aberto.":
        "To use frames (hh:mm:ss:ff) the movie must be open.",
    "Não entendi o tempo \"%s\". Use por exemplo 1:02:03.456":
        "Could not understand the time \"%s\". Use for example 1:02:03.456",
    "Vídeo":
        "Video",
    "Áudio":
        "Audio",
    "Legenda":
        "Subtitle",
    "Anexo":
        "Attachment",
    "Dados":
        "Data",
    "entrelaçado":
        "interlaced",
    "%d canais":
        "%d channels",
    "padrão":
        "default",
    "forçada":
        "forced",
    "comentário":
        "commentary",
    "Não consegui abrir o arquivo:\n%s\n%s":
        "Could not open the file:\n%s\n%s",
    "EBML: número inválido":
        "EBML: invalid number",
    "O ffprobe não conseguiu ler os pacotes:\n%s":
        "ffprobe could not read the packets:\n%s",
    "Pedido: %s → %s (%s)":
        "Requested: %s → %s (%s)",
    "Vídeo: %s → %s (%s%s)":
        "Video: %s → %s (%s%s)",
    ", %d quadros":
        ", %d frames",
    "  começa no quadro-chave %s antes do início marcado (%d quadro(s))%s":
        "  starts at the keyframe %s before the marked start (%d frame(s))%s",
    ": sem recodificar, o vídeo só pode começar num quadro-chave":
        ": without re-encoding, video can only start at a keyframe",
    "  ATENÇÃO: começa %s DEPOIS do início marcado (no quadro-chave seguinte; %d quadro(s) do começo ficam "
    "de fora)":
        "  WARNING: starts %s AFTER the marked start (at the next keyframe; %d frame(s) of the start are left "
        "out)",
    "  começa exatamente no início marcado":
        "  starts exactly at the marked start",
    "  termina %d quadro(s) depois do fim marcado (necessários para decodificar os últimos)":
        "  ends %d frame(s) after the marked end (needed to decode the last ones)",
    "  termina no fim do vídeo do filme":
        "  ends at the end of the movie's video",
    "  %d quadro(s) B do GOP aberto ficaram de fora (são de antes do quadro-chave e dependiam de um quadro "
    "anterior)":
        "  %d open-GOP B-frame(s) were left out (they come before the keyframe and depended on an earlier frame)",
    "%s: nada dentro do trecho":
        "%s: nothing inside the clip",
    "vídeo":
        "video",
    "início marcado":
        "marked start",
    "%s: %s → %s (%d pacotes; %s)":
        "%s: %s → %s (%d packets; %s)",
    "começa junto com o %s":
        "starts together with the %s",
    "começa %s antes do %s":
        "starts %s before the %s",
    "começa %s depois do %s":
        "starts %s after the %s",
    "%s: %d fala(s)":
        "%s: %d line(s)",
    "%s: %s → %s (%d pacotes)":
        "%s: %s → %s (%d packets)",
    "O zero do arquivo novo é o tempo %s do filme (todas as faixas deslocadas igualmente).":
        "The new file's zero is time %s of the movie (all tracks shifted equally).",
    "A faixa de vídeo não tem nenhum quadro-chave marcado perto do trecho; não dá para cortar sem "
    "recodificar.":
        "The video track has no marked keyframe near the clip; it cannot be cut without re-encoding.",
    "Não há quadro-chave depois do início marcado.":
        "There is no keyframe after the marked start.",
    "O trecho é curto demais: não há nenhum quadro entre o quadro-chave (%s) e o fim marcado.":
        "The clip is too short: there is no frame between the keyframe (%s) and the marked end.",
    "O quadro-chave em %s não é um ponto de corte limpo (há quadros decodificados antes dele que aparecem "
    "depois). Tente o modo 'quadro-chave seguinte' ou outro ponto.":
        "The keyframe at %s is not a clean cut point (frames decoded before it are shown after it). Try the "
        "'next keyframe' mode or another point.",
    "vídeo só de quadros completos: o corte poderia começar em qualquer quadro":
        "intra-only video: the cut could start at any frame",
    "nenhum pacote perto do trecho":
        "no packets near the clip",
    "a faixa não tem som dentro do trecho":
        "the track has no sound inside the clip",
    "começa %d pacote(s) antes, num horário exato (o MKV guarda milissegundos e estes pacotes duram %s ms: o "
    "horário do primeiro erra %s ms em vez de %s ms)":
        "starts %d packet(s) earlier, at an exact timestamp (MKV stores milliseconds and these packets last %s "
        "ms: the first one's timestamp is off by %s ms instead of %s ms)",
    "%s: os horários dos pacotes não estão em ordem perto do trecho; não dá para cortar com segurança.":
        "%s: the packet timestamps are out of order near the clip; it cannot be cut safely.",
    "uma legenda em imagem que já estava na tela no começo não entra (só as que começam dentro do trecho)":
        "a picture subtitle already on screen at the start is left out (only those that start inside the clip go "
        "in)",
    "%d fala(s) que já estava(m) na tela no começo entra(m) a partir do primeiro quadro":
        "%d line(s) already on screen at the start go(es) in from the first frame",
    "O fim do trecho precisa vir depois do início.":
        "The end of the clip must come after the start.",
    "Nenhuma faixa escolhida.":
        "No track selected.",
    "capa embutida (não entra)":
        "embedded cover (not included)",
    "%s: há pacotes sem horário dentro do trecho; o EternalCut não corta este arquivo para não arriscar um "
    "buraco. Relate o problema na página do projeto.":
        "%s: there are packets without a timestamp inside the clip; EternalCut does not cut this file, to avoid "
        "the risk of a gap. Please report it on the project page.",
    "Não há nada do filme dentro do trecho escolhido.":
        "There is nothing from the movie inside the chosen clip.",
    "Aviso: os horários deste arquivo têm precisão diferente de 1 ms; o MKV gravado pelo FFmpeg guarda 1 ms, "
    "então cada pacote pode variar até 0,5 ms.":
        "Note: this file's timestamps have a precision other than 1 ms; the MKV written by FFmpeg stores 1 ms, "
        "so each packet can vary by up to 0.5 ms.",
    "Capítulo %d":
        "Chapter %d",
    "comment=EternalCut %s · %s · início %s":
        "comment=EternalCut %s · %s · start %s",
    "Lendo a lista de pacotes de %s a %s...":
        "Reading the packet list from %s to %s...",
    "Não consegui achar os quadros-chave em volta do trecho.":
        "Could not find the keyframes around the clip.",
    "Não consegui conferir o arquivo: %s":
        "Could not verify the file: %s",
    "%s\n\nO arquivo NÃO passou na conferência e ficou com o nome:\n%s":
        "%s\n\nThe file did NOT pass verification and was named:\n%s",
    "Falta espaço em %s: o trecho precisa de uns %d MB e há %d MB livres.":
        "Not enough space on %s: the clip needs about %d MB and %d MB are free.",
    "Formato desconhecido: %s":
        "Unknown format: %s",
    "O trecho não pode ser gravado por cima do próprio filme.":
        "The clip cannot be written over the movie itself.",
    "O MP4 sem perda precisa de um vídeo (este arquivo só tem som).":
        "Lossless MP4 needs a video (this file only has sound).",
    "O vídeo deste arquivo é %s: o MP4 sem perda só leva H.264, HEVC ou AV1 copiados.\n\nUse \"MP4 para editar "
    "no celular\" (recodifica em H.264) ou salve em MKV.":
        "This file's video is %s: lossless MP4 only carries copied H.264, HEVC or AV1.\n\nUse \"MP4 for phone "
        "editing\" (re-encodes to H.264) or save as MKV.",
    "%s: o MP4 vai com este áudio convertido para AAC %d kb/s estéreo (o celular não garante %s), de %s a %s "
    "do filme — o mesmo tempo do vídeo.":
        "%s: the MP4 carries this audio converted to AAC %d kb/s stereo (phones do not guarantee %s), from %s to "
        "%s of the movie — the same time span as the video.",
    "O MP4 vai sem áudio.":
        "The MP4 will have no audio.",
    "Gravando (cópia dos pacotes, sem recodificar%s)...":
        "Writing (packet copy, no re-encoding%s)...",
    " o vídeo":
        " of the video",
    "O FFmpeg não conseguiu gravar o trecho":
        "FFmpeg could not write the clip",
    "Conferindo pacote por pacote...":
        "Verifying packet by packet...",
    "Conferindo as imagens do começo e do fim...":
        "Verifying the pictures at the start and end...",
    "Conferindo o áudio AAC contra o do filme...":
        "Verifying the AAC audio against the movie's...",
    "O arquivo novo tem %d faixas e %d anexos; eram esperados %d e %d.":
        "The new file has %d tracks and %d attachments; %d and %d were expected.",
    "O anexo %s não veio igual.":
        "Attachment %s did not come out the same.",
    "A faixa %d mudou (%s %s -> %s %s).":
        "Track %d changed (%s %s -> %s %s).",
    "O arquivo novo tem pacotes numa faixa que não devia ter (%d).":
        "The new file has packets in a track that should have none (%d).",
    "%s: o arquivo novo tem pacotes a mais (o plano tinha %d).":
        "%s: the new file has extra packets (the plan had %d).",
    "%s: o pacote %d não é igual ao do filme (conteúdo diferente).":
        "%s: packet %d is not the same as the movie's (different content).",
    "%s: o pacote %d está em %s; devia estar em %s (a sincronia mudaria).":
        "%s: packet %d is at %s; it should be at %s (sync would change).",
    "As faixas do arquivo novo ficaram mal intercaladas (um pedaço de uma faixa foi gravado %.1f s depois do "
    "lugar). Os players podem pular ou perder a faixa.":
        "The new file's tracks are badly interleaved (a piece of one track was written %.1f s after its place). "
        "Players may skip or lose the track.",
    "%s: o arquivo novo tem %d pacotes; o plano tinha %d.":
        "%s: the new file has %d packets; the plan had %d.",
    "  %s: %d pacotes idênticos ao original":
        "  %s: %d packets identical to the original",
    "Conferido: %d pacotes, todos idênticos aos do filme e com o mesmo deslocamento de horário (%s) em todas "
    "as faixas.":
        "Verified: %d packets, all identical to the movie's and with the same time shift (%s) on every track.",
    "Não consegui decodificar as imagens para conferir:\n%s":
        "Could not decode the pictures to verify them:\n%s",
    "As imagens do %s do trecho não ficaram iguais às do filme (%d quadros no filme, %d no trecho; diferem a "
    "partir do quadro %d).":
        "The pictures at the %s of the clip are not the same as the movie's (%d frames in the movie, %d in the "
        "clip; they differ from frame %d on).",
    "Conferido: %d quadros do começo e do fim decodificados nos dois arquivos, imagens idênticas.":
        "Verified: %d frames from the start and end decoded from both files, identical pictures.",
    "Não consegui ler o som para conferir:\n%s":
        "Could not read the sound to verify it:\n%s",
    "O arquivo novo ficou sem a faixa de áudio.":
        "The new file came out without the audio track.",
    "O áudio do arquivo novo dura %s; devia durar %s.":
        "The new file's audio lasts %s; it should last %s.",
    "O som do %s do trecho ficou %+.1f ms fora do lugar em relação ao filme.":
        "The sound at the %s of the clip is %+.1f ms out of place compared with the movie.",
    "Conferido: o som (%s) está no mesmo lugar que no filme (%s; diferença máxima %.2f ms).":
        "Verified: the sound (%s) is in the same place as in the movie (%s; maximum difference %.2f ms).",
    "começo e fim":
        "start and end",
    "O som do trecho é quase silêncio: a sincronia foi conferida só pelos horários.":
        "The clip's sound is nearly silent: sync was verified by timestamps only.",
    "Não achei os quadros do vídeo em volta do trecho.":
        "Could not find the video frames around the clip.",
    "O trecho é curto demais (nenhum quadro inteiro).":
        "The clip is too short (no whole frame).",
    "Recodificado para o celular (H.264 + AAC): começa EXATAMENTE em %s e termina em %s (%d quadros, %s).":
        "Re-encoded for the phone (H.264 + AAC): starts EXACTLY at %s and ends at %s (%d frames, %s).",
    "  imagem %dx%d (pixel quadrado), %s quadros/s%s":
        "  picture %dx%d (square pixels), %s frames/s%s",
    "; telecine 3:2 desfeito (os quadros originais do filme)":
        "; 3:2 telecine undone (the movie's original frames)",
    "; desentrelaçado (um quadro por campo: nada do movimento se perde)":
        "; deinterlaced (one frame per field: no motion is lost)",
    "O MP4 para celular precisa de um vídeo (este arquivo só tem som).":
        "The phone MP4 needs a video (this file only has sound).",
    "Este FFmpeg não tem o libx264 (o codificador H.264). Instale o FFmpeg do gyan.dev (winget install "
    "Gyan.FFmpeg).":
        "This FFmpeg does not have libx264 (the H.264 encoder). Install the gyan.dev FFmpeg (winget install "
        "Gyan.FFmpeg).",
    "Medindo as barras pretas dentro do trecho...":
        "Measuring the black bars inside the clip...",
    "Este vídeo é HDR e este FFmpeg não tem o filtro zscale para converter para SDR (sem isso a imagem fica "
    "lavada no celular). Use o FFmpeg do gyan.dev (winget install Gyan.FFmpeg).":
        "This video is HDR and this FFmpeg lacks the zscale filter to convert it to SDR (without it the picture "
        "looks washed out on the phone). Use the gyan.dev FFmpeg (winget install Gyan.FFmpeg).",
    "comment=EternalCut %s · %s · %s a %s":
        "comment=EternalCut %s · %s · %s to %s",
    "O vídeo do MP4 não saiu em H.264 4:2:0 (%s %s).":
        "The MP4 video did not come out as H.264 4:2:0 (%s %s).",
    "O vídeo saiu %dx%d; devia ser %dx%d.":
        "The video came out %dx%d; it should be %dx%d.",
    "O MP4 devia ter uma faixa de áudio AAC.":
        "The MP4 should have one AAC audio track.",
    "Não consegui contar os quadros do MP4: %s":
        "Could not count the MP4's frames: %s",
    "O MP4 tem %d quadros; o trecho tem %d.":
        "The MP4 has %d frames; the clip has %d.",
    "Conferido: %d quadros (%s), imagem %dx%d H.264.":
        "Verified: %d frames (%s), %dx%d H.264 picture.",
    "O MP4 não decodifica sem erros:\n%s":
        "The MP4 does not decode without errors:\n%s",
    "Conferido: o MP4 decodifica inteiro sem nenhum erro.":
        "Verified: the whole MP4 decodes without any error.",
    "A imagem do %s do MP4 está %+d quadro(s) fora do lugar em relação ao filme.":
        "The picture at the %s of the MP4 is %+d frame(s) out of place compared with the movie.",
    "Conferido: a imagem do começo%s é a do filme no mesmo instante (nenhum quadro a mais ou a menos).":
        "Verified: the picture at the start%s is the movie's at the same instant (no frame more or less).",
    " e do fim":
        " and end",
    "A imagem do começo e do fim é parada demais para medir quadro a quadro: conferida pelos horários.":
        "The picture at the start and end is too still to measure frame by frame: verified by timestamps.",
    "Achando os quadros exatos do começo e do fim...":
        "Finding the exact start and end frames...",
    "  barras pretas tiradas: fica a imagem de %dx%d (de %dx%d)":
        "  black bars removed: the picture becomes %dx%d (from %dx%d)",
    "  HDR convertido para SDR (BT.709), para as cores ficarem certas no celular":
        "  HDR converted to SDR (BT.709), so colors look right on the phone",
    "  áudio: %s → AAC %d kb/s estéreo, cortado na mesma amostra do primeiro quadro":
        "  audio: %s → AAC %d kb/s stereo, cut at the same sample as the first frame",
    "  sem áudio":
        "  no audio",
    "Gravando (recodificando em H.264, CRF %d)...":
        "Writing (re-encoding to H.264, CRF %d)...",
    "O FFmpeg não conseguiu gravar o MP4":
        "FFmpeg could not write the MP4",
    "A placa de vídeo falhou; gravando de novo sem ela...":
        "The graphics card failed; writing again without it...",
    "Conferindo o MP4 (quadros, decodificação inteira, imagem e som do começo e do fim)...":
        "Verifying the MP4 (frames, full decode, picture and sound at the start and end)...",
    "Não consegui ler o áudio para desenhar a onda (%s a %s):\n%s":
        "Could not read the audio to draw the waveform (%s to %s):\n%s",
    "Não consegui ler o áudio para desenhar a onda:\n":
        "Could not read the audio to draw the waveform:\n",
    "Não achei os setores do título %d do DVD para o trecho.":
        "Could not find the sectors of DVD title %d for the clip.",
    "Copiando um pedaço do DVD em volta do clipe (%s, sem perda)...":
        "Copying a piece of the DVD around the clip (%s, lossless)...",
    "setores %d–%d do título %d":
        "sectors %d–%d of title %d",
    "Copiando um pedaço do arquivo em volta do clipe (%s, sem perda)...":
        "Copying a piece of the file around the clip (%s, lossless)...",
    "arquivo inteiro":
        "whole file",
    "Copiando o trecho do clipe pelo motor do EternalCut (sem recodificar)...":
        "Copying the clip with the EternalCut engine (no re-encoding)...",
    "O motor do EternalCut não conseguiu copiar o trecho:\n%s":
        "The EternalCut engine could not copy the clip:\n%s",
    "trecho copiado pelo EternalCut":
        "clip copied by EternalCut",
    "O arquivo %s acabou antes do esperado.":
        "The file %s ended earlier than expected.",
    "Lendo o pedaço quadro a quadro (imagem, som e pacotes)...":
        "Reading the piece frame by frame (picture, sound and packets)...",
    "O pedaço do clipe quase não tem quadros (%d).":
        "The piece of the clip has almost no frames (%d).",
    "O FFmpeg não conseguiu ler os quadros da borda:\n%s":
        "FFmpeg could not read the frames at the boundary:\n%s",
    "depois de %s de tela preta%s; a música começa %s antes da imagem (entra junto)":
        "after %s of black screen%s; the music starts %s before the picture (it goes in too)",
    " e silêncio":
        " and silence",
    "depois de %s de tela preta%s":
        "after %s of black screen%s",
    " (sem silêncio)":
        " (no silence)",
    "antes de %s de tela preta%s; a música continua %s depois da imagem (entra junto)":
        "before %s of black screen%s; the music continues %s after the picture (it goes in too)",
    "antes de %s de tela preta%s":
        "before %s of black screen%s",
    "corte seco de imagem":
        "hard picture cut",
    " com o som parando":
        " with the sound stopping",
    " e o som muda":
        " and the sound changes",
    " (o som continua)":
        " (the sound continues)",
    "começo do arquivo":
        "start of the file",
    "fim do arquivo":
        "end of the file",
    "Não consegui ler as amostras do áudio para conferir:\n%s":
        "Could not read the audio samples to verify them:\n%s",
    "  %s: %d pacotes com as mesmas amostras do original (LPCM do disco gravado como PCM comum, sem perda)":
        "  %s: %d packets with the same samples as the original (disc LPCM stored as plain PCM, lossless)",
    "%s: falta o arquivo do filme para conferir as amostras.":
        "%s: the movie file is missing, so the samples cannot be verified.",
    "%s: não consegui ler as amostras do filme para conferir.":
        "%s: could not read the movie's samples to verify them.",
    "%s: o pacote %d não tem as mesmas amostras do filme.":
        "%s: packet %d does not have the same samples as the movie.",
    "começo da célula do DVD (o relógio do disco recomeça aqui)":
        "start of the DVD cell (the disc clock restarts here)",
    "fim da célula do DVD (o relógio do disco recomeça depois)":
        "end of the DVD cell (the disc clock restarts after it)",
    "o mesmo quadro da cópia de referência (semelhança %.2f)":
        "the same frame as the reference copy (similarity %.2f)",
    "; bate com a marca de capítulo":
        "; matches the chapter mark",
    "marca de capítulo do disco (sem tela preta nem corte perto)":
        "disc chapter mark (no black screen or cut nearby)",
    "estimativa da comparação":
        "estimate from the comparison",
    "não achei um fim depois do começo":
        "no end found after the start",
    "Procurando o %s do clipe entre %s e %s...":
        "Looking for the clip's %s between %s and %s...",
    "Lendo o começo e o fim da cópia de referência...":
        "Reading the start and end of the reference copy...",
    "Vídeo %s: o corte no quadro exato não está disponível; o clipe sai do quadro-chave de antes (sem "
    "recodificar).":
        "%s video: exact-frame cutting is not available; the clip starts at the previous keyframe (no "
        "re-encoding).",
    "As bordas saíram erradas: quadros %d a %d (o certo é 126 a 224).":
        "The boundaries came out wrong: frames %d to %d (the right ones are 126 to 224).",
    "clipe de %d quadros (%d recodificados) conferido":
        "%d-frame clip (%d re-encoded) verified",
    "Quadro %s: %s":
        "Frame %s: %s",
    "Quadro %s: não achei o mesmo quadro nas outras edições":
        "Frame %s: the same frame was not found in the other editions",
    "Marque capturas de pelo menos duas edições diferentes (a coluna Edição).":
        "Tick captures from at least two different editions (the Edition column).",
    "Alinhando as capturas na tela de %s…":
        "Aligning the captures on the screen of %s…",
    "Não achei o mesmo quadro em duas edições. As capturas precisam mostrar a mesma cena (o mesmo instante "
    "do filme) em cada edição.":
        "The same frame was not found in two editions. The captures must show the same scene (the same instant "
        "of the movie) in each edition.",
    "Há capturas em JPEG/WEBP: a compressão da própria captura apaga grão; prefira PNG. Compare com cuidado "
    "o grão de uma edição em JPEG com outra em PNG.":
        "There are JPEG/WEBP captures: the capture's own compression erases grain; prefer PNG. Be careful when "
        "comparing the grain of a JPEG edition with a PNG one.",
    "avermelhado":
        "reddish",
    "alaranjado/dourado":
        "orange/golden",
    "amarelado/dourado":
        "yellowish/golden",
    "esverdeado":
        "greenish",
    "ciano/azul-esverdeado":
        "cyan/teal",
    "azulado":
        "bluish",
    "magenta/arroxeado":
        "magenta/purplish",
    "alterado":
        "altered",
    "cortado (":
        "cropped (",
    "completo":
        "complete",
    "Mostra menos imagem que outra edição: falta ":
        "Shows less picture than another edition: missing ",
    "Na mesma escala, tem %s do grão e %s da textura fina da edição que mais preserva%s: sinal de redução de "
    "ruído (DNR) %s.":
        "At the same scale, it has %s of the grain and %s of the fine texture of the edition that preserves the "
        "most%s: sign of %s noise reduction (DNR).",
    " — mesmo tendo mais resolução":
        " — even with a higher resolution",
    "É a que mais preserva grão e textura fina (as outras têm menos de 60% disso).":
        "It preserves grain and fine texture the most (the others have less than 60% of it).",
    "Resolução nativa maior (%s linhas úteis na área comum, contra %s).":
        "Higher native resolution (%s useful lines in the common area, against %s).",
    "O espectro cai num penhasco em %s ciclo/pixel: provável ampliação de uma fonte de menos resolução.":
        "The spectrum falls off a cliff at %s cycles/pixel: probably upscaled from a lower-resolution source.",
    "mais escura":
        "darker",
    "mais clara":
        "brighter",
    "sombras mais fechadas":
        "deeper shadows",
    "mais saturada":
        "more saturated",
    "menos saturada":
        "less saturated",
    "alterada (":
        "altered (",
    "parecida com as outras":
        "similar to the others",
    "diferente (":
        "different (",
    "parecida com a outra":
        "similar to the other",
    "que a maioria das edições":
        "than most editions",
    "que %s":
        "than %s",
    " (brilho %+.0f, sombras %+.0f em 0–255).":
        " (brightness %+.0f, shadows %+.0f in 0–255).",
    "Pretos esmagados: %s da área comum é preto chapado (nas outras, %s).":
        "Crushed blacks: %s of the common area is flat black (in the others, %s).",
    "Brancos estourados: %s da área comum (nas outras, %s).":
        "Blown-out whites: %s of the common area (in the others, %s).",
    "A captura estava em níveis de vídeo (16–235): expandi antes de comparar.":
        "The capture was in video levels (16–235): expanded before comparing.",
    "Nada fora do normal em relação às outras edições.":
        "Nothing out of the ordinary compared with the other editions.",
    "Com só duas edições, cor e brilho são a diferença ENTRE elas: a medida não diz qual é a fiel. Uma "
    "terceira edição (ou o que as análises dizem) desempata.":
        "With only two editions, color and brightness are the difference BETWEEN them: the measurement does not "
        "tell which is the faithful one. A third edition (or what the reviews say) breaks the tie.",
    "mais de 500%":
        "over 500%",
    "Aviso: ":
        "Note: ",
    "Todas as fontes são longas (mais de 15 minutos) e nenhuma tem o trecho do clipe marcado.\n\nClique com o "
    "botão direito numa delas ▸ \"Escolher o trecho do clipe…\" (num DVD, escolha o capítulo) e compare de "
    "novo: o EternalQuality acha o mesmo trecho nas outras sozinho.":
        "All the sources are long (over 15 minutes) and none has the clip marked.\n\nRight-click one of them ▸ "
        "\"Choose the clip…\" (on a DVD, choose the chapter) and compare again: EternalQuality finds the same "
        "stretch in the others on its own.",
    "Adicione pelo menos uma fonte.":
        "Add at least one source.",
    "Medindo a área útil (bordas pretas) de %s...":
        "Measuring the useful area (black borders) of %s...",
    "Lendo a impressão digital da referência (%s)...":
        "Reading the reference's fingerprint (%s)...",
    "Não consegui comparar a imagem de %s.":
        "Could not compare the picture of %s.",
    "trecho marcado":
        "marked clip",
    "%s: o clipe da referência quase não aparece nesta fonte (%d%% batem). É outro vídeo?":
        "%s: the reference clip hardly appears in this source (%d%% match). Is it another video?",
    "%s: só %d%% do clipe batem com a referência — parece OUTRA EDIÇÃO do clipe (outra montagem, remix, "
    "versão de TV). A comparação usa só as partes iguais.":
        "%s: only %d%% of the clip matches the reference — it looks like ANOTHER EDIT of the clip (another cut, "
        "remix, TV version). The comparison uses only the matching parts.",
    "Bitrate do trecho e movimento de %s...":
        "Clip bitrate and motion of %s...",
    "Lendo %d momentos do clipe em todas as fontes...":
        "Reading %d moments of the clip in every source...",
    "Pronto em %s.":
        "Done in %s.",
    "Tela comum: %d×%d (proporção %s, pela fonte %s).":
        "Common screen: %d×%d (aspect ratio %s, from source %s).",
    "Alinhando a geometria de %s com %s...":
        "Aligning the geometry of %s with %s...",
    "só uma fonte alinhada: o detalhe vem só do espectro de cada arquivo":
        "only one source aligned: the detail comes only from each file's spectrum",
    "O FFmpeg não foi encontrado (ffmpeg e ffprobe). Instale com:  winget install Gyan.FFmpeg  ou indique o "
    "caminho em Opções.":
        "FFmpeg was not found (ffmpeg and ffprobe). Install it with:  winget install Gyan.FFmpeg  or set its "
        "path in Options.",
    "Programa não encontrado: %s\nInstale o FFmpeg (winget install Gyan.FFmpeg) ou indique o caminho em "
    "Opções.":
        "Program not found: %s\nInstall FFmpeg (winget install Gyan.FFmpeg) or set its path in Options.",
    "tempo vazio":
        "empty time",
    "tempo inválido: %s":
        "invalid time: %s",
    "MPEG-4 Parte 2":
        "MPEG-4 Part 2",
    "FFV1 (sem perda)":
        "FFV1 (lossless)",
    "HuffYUV (sem perda)":
        "HuffYUV (lossless)",
    "Ut Video (sem perda)":
        "Ut Video (lossless)",
    "sem compressão":
        "uncompressed",
    "Fonte sem vídeo: %s":
        "Source without video: %s",
    "sem vídeo":
        "no video",
    "%s qps":
        "%s fps",
    "Não consegui abrir:\n%s\n\n%s":
        "Could not open:\n%s\n\n%s",
    "O ffprobe devolveu uma resposta estranha para:\n%s":
        "ffprobe returned a strange answer for:\n%s",
    "estéreo":
        "stereo",
    "upscaler por IA":
        "AI upscaler",
    "etiqueta %s: %s":
        "tag %s: %s",
    "Não achei: %s":
        "Not found: %s",
    "A pasta não é um DVD (não tem VIDEO_TS com os IFO):\n%s":
        "The folder is not a DVD (it has no VIDEO_TS with the IFO files):\n%s",
    "Este arquivo não tem vídeo (só som?):\n%s":
        "This file has no video (sound only?):\n%s",
    "O DVD não tem o título %s.":
        "The DVD does not have title %s.",
    "Não achei o vídeo do título %d do DVD.":
        "The video of DVD title %d was not found.",
    "%s (DVD, título %d)":
        "%s (DVD, title %d)",
    "O FFmpeg não conseguiu ler os quadros de %s em %s:\n%s":
        "FFmpeg could not read the frames of %s at %s:\n%s",
    "O FFmpeg não conseguiu ler %s:\n%s":
        "FFmpeg could not read %s:\n%s",
    "Título %d · %d capítulo%s · %s":
        "Title %d · %d chapter%s · %s",
    "Os setores %d–%d passam do fim dos arquivos VOB deste título (VOB faltando?).":
        "Sectors %d–%d go past the end of this title's VOB files (is a VOB missing?).",
    "Não achei uma pasta VIDEO_TS com os arquivos IFO em:\n%s":
        "No VIDEO_TS folder with IFO files found in:\n%s",
    "O arquivo VTS_%02d_0.IFO está estragado (%s).":
        "The file VTS_%02d_0.IFO is damaged (%s).",
    "O DVD em %s não tem nenhum título que eu consiga ler.":
        "The DVD in %s has no title that can be read.",
    "O arquivo já é só o clipe: nada a cortar (vai inteiro, como está)":
        "The file is already just the clip: nothing to cut (it goes whole, as it is)",
    "Falta o EternalCut_core.py ao lado do programa (motor de corte)":
        "EternalCut_core.py is missing next to the program (cutting engine)",
    "Clipe no quadro exato: acha o começo e o fim (tela preta, silêncio, corte de cena, capítulo; pergunta "
    "quando não tem certeza) e grava só o clipe num MKV, copiado byte a byte menos os quadros das pontas até "
    "o quadro-chave mais perto":
        "Clip at the exact frame: finds the start and end (black screen, silence, scene cut, chapter; asks when "
        "unsure) and writes only the clip to an MKV, copied byte for byte except for the frames at the ends up "
        "to the nearest keyframe",
    "Falta espaço em %s: precisa de %s e há %s livres.":
        "Not enough space on %s: it needs %s and %s are free.",
    "O arquivo %s acabou antes do esperado (disco com erro?).":
        "The file %s ended earlier than expected (disc with errors?).",
    "A cópia gravada não é igual ao que foi lido (SHA-256 diferente). O disco de destino pode estar com "
    "problema. O arquivo ficou como _NAO_CONFERIDO.":
        "The written copy is not the same as what was read (different SHA-256). The destination disk may have a "
        "problem. The file was kept as _NAO_CONFERIDO.",
    "Não achei as células do DVD para o trecho %s–%s.":
        "The DVD cells for the clip %s–%s were not found.",
    "Copiando %s do DVD (%d célula%s, setores %d–%d)...":
        "Copying %s from the DVD (%d cell%s, sectors %d–%d)...",
    "Cópia exata de %d setores do DVD (título %d%s): %s.":
        "Exact copy of %d DVD sectors (title %d%s): %s.",
    ", capítulo %d":
        ", chapter %d",
    "Trecho do título: %s → %s (%s).":
        "Stretch of the title: %s → %s (%s).",
    "SHA-256 do que foi lido do disco = SHA-256 do arquivo gravado: %s":
        "SHA-256 of what was read from the disc = SHA-256 of the written file: %s",
    "Não achei os quadros-chave (GOP) deste arquivo MPEG para cortar sem perda.":
        "The keyframes (GOP) of this MPEG file for a lossless cut were not found.",
    "Este arquivo MPEG não tem os cabeçalhos de pacote esperados (00 00 01 BA): não dá para cortar por bytes "
    "sem risco.":
        "This MPEG file does not have the expected packet headers (00 00 01 BA): it cannot be cut by bytes "
        "safely.",
    "Copiando os bytes %d–%d (%s): do GOP de %s ao GOP de %s...":
        "Copying bytes %d–%d (%s): from the GOP at %s to the GOP at %s...",
    "Conferindo quadro a quadro (decodificando o original e a cópia)...":
        "Verifying frame by frame (decoding the original and the copy)...",
    "A conferência falhou: %d de %d quadros do trecho saíram diferentes do original.\nO arquivo ficou como "
    "_NAO_CONFERIDO.":
        "Verification failed: %d of %d frames of the clip came out different from the original.\nThe file was "
        "kept as _NAO_CONFERIDO.",
    "Cópia de bytes do MPEG-PS: %s, do início do pacote antes do quadro-chave de %s até o quadro-chave de %s "
    "(os horários originais ficam no arquivo).":
        "MPEG-PS byte copy: %s, from the start of the packet before the keyframe at %s to the keyframe at %s "
        "(the original timestamps stay in the file).",
    "Conferido: %d quadros do trecho idênticos ao original (MD5 da imagem decodificada).":
        "Verified: %d frames of the clip identical to the original (MD5 of the decoded picture).",
    "Falta o EternalCut_core.py (motor de corte) na pasta do EternalQuality.":
        "EternalCut_core.py (cutting engine) is missing from the EternalQuality folder.",
    "O motor do EternalCut recusou ou não conferiu o corte:\n\n%s":
        "The EternalCut engine refused or did not verify the cut:\n\n%s",
    "Quadro exato: tudo copiado byte a byte, menos os quadros das pontas até o quadro-chave mais perto "
    "(recodificados na qualidade máxima)":
        "Exact frame: everything copied byte for byte, except the frames at the ends up to the nearest keyframe "
        "(re-encoded at maximum quality)",
    "Sem recodificar nada: o clipe sai do quadro-chave de antes até o de depois (pode sobrar até ~½ s do "
    "vizinho em cada ponta)":
        "No re-encoding at all: the clip goes from the keyframe before to the one after (up to ~½ s of the "
        "neighbor may remain at each end)",
    "O trecho do clipe ficou vazio (começo depois do fim?).":
        "The clip came out empty (start after the end?).",
    "%d quadros copiados byte a byte do original; %d recodificados nas pontas (%d no começo, %d no fim) até "
    "o quadro-chave mais perto, na qualidade máxima do %s.":
        "%d frames copied byte for byte from the original; %d re-encoded at the ends (%d at the start, %d at the "
        "end) up to the nearest keyframe, at the maximum quality of %s.",
    "Nada recodificado: do quadro-chave de antes até o de depois (%s a mais no começo, %s no fim).":
        "Nothing re-encoded: from the keyframe before to the one after (%s extra at the start, %s at the end).",
    "%s Saiu do quadro-chave de antes (sem recodificar): %s a mais no começo.":
        "%s Started at the previous keyframe (no re-encoding): %s extra at the start.",
    "O corte do clipe não passou:\n\n%s":
        "The clip cut did not pass:\n\n%s",
    "do título %d do DVD":
        "from DVD title %d",
    "do arquivo":
        "from the file",
    "Clipe %s: de %s a %s (%s, %d quadros).":
        "Clip %s: from %s to %s (%s, %d frames).",
    "Começo: %s.":
        "Start: %s.",
    "Fim: %s.":
        "End: %s.",
    "O arquivo vencedor já é só o clipe: vai para o EternalDub como está.":
        "The winning file is already just the clip: it goes to EternalDub as it is.",
    "Cópia byte a byte do arquivo vencedor (%s).":
        "Byte-for-byte copy of the winning file (%s).",
    "SHA-256 conferido: %s":
        "SHA-256 verified: %s",
    "Não achei o EternalDub (uma pasta EternalDub-<versão> ao lado do EternalQuality).\nIndique o "
    "EternalDub.exe ou o EternalDub_gui.py em Opções.":
        "EternalDub was not found (an EternalDub-<version> folder next to EternalQuality).\nSet EternalDub.exe or "
        "EternalDub_gui.py in Options.",
    "Registro":
        "Log",
    "Erro inesperado: %s":
        "Unexpected error: %s",
    "compare 2 fontes":
        "compare 2 sources",
    "linhas de TV →":
        "TV lines →",
    "detalhe por faixa · 100% = melhor":
        "detail per band · 100% = best",
    "Instante:":
        "Instant:",
    "Ampliar o recorte:":
        "Enlarge the crop:",
    "Em cima: o quadro inteiro como cada cópia é. Embaixo: o mesmo pedaço das cópias alinhadas, sem suavizar "
    "(o detalhe que sobrou, os blocos, o ruído).":
        "Top: the whole frame as each copy is. Bottom: the same piece of the aligned copies, unsmoothed (the "
        "detail left, the blocks, the noise).",
    "Mesmo pedaço das cópias alinhadas, ampliado %d× sem suavizar":
        "Same piece of the aligned copies, enlarged %d× without smoothing",
    "Trecho — %s":
        "Clip — %s",
    "Capítulos":
        "Chapters",
    "Capítulos (clique para usar):":
        "Chapters (click to use):",
    "Começo:":
        "Start:",
    "Fim:":
        "End:",
    "Ver":
        "See",
    "Ver os quadros":
        "See the frames",
    "★ Referência":
        "★ Reference",
    "Usar esta fonte como REFERÊNCIA (o clipe é procurado nas outras a partir dela)":
        "Use this source as the REFERENCE (the clip is searched for in the others from it)",
    "Tempos como 3:45,2 ou 1:02:03. Basta marcar o trecho numa fonte: nas outras o EternalQuality acha "
    "sozinho.":
        "Times such as 3:45.2 or 1:02:03. Marking the clip in one source is enough: EternalQuality finds it in "
        "the others on its own.",
    "Usar":
        "Use",
    "Arquivo inteiro":
        "Whole file",
    "Cancelar":
        "Cancel",
    "(sem imagem)":
        "(no picture)",
    "Tempo inválido: %s":
        "Invalid time: %s",
    "O trecho precisa ter pelo menos 2 segundos.":
        "The clip must be at least 2 seconds long.",
    "Achar fontes":
        "Find sources",
    "Nome:":
        "Name:",
    "Palavras do nome:":
        "Words in the name:",
    "ex.: sun always shines tv":
        "e.g. sun always shines tv",
    "Procurar":
        "Search",
    "Pastas":
        "Folders",
    "Pastas onde procurar (com as subpastas)":
        "Folders to search (with subfolders)",
    "+ Pasta":
        "+ Folder",
    "Adicionar pasta…":
        "Add folder…",
    "Tirar":
        "Remove",
    "Arquivo":
        "File",
    "Tamanho":
        "Size",
    "Pasta":
        "Folder",
    "DVDs (VIDEO_TS) entram se o nome da pasta do disco casar. Um DVD de compilação sem o nome do clipe pode "
    "ser adicionado à mão: o clipe é achado dentro dele.":
        "DVDs (VIDEO_TS) are included if the disc's folder name matches. A compilation DVD without the clip's "
        "name can be added by hand: the clip is found inside it.",
    "Adicionar":
        "Add",
    "Fechar":
        "Close",
    "Pasta onde procurar":
        "Folder to search",
    "Adicione pelo menos uma pasta (ex.: o disco D:\\).":
        "Add at least one folder (e.g. the D:\\ drive).",
    "Procurando…":
        "Searching…",
    "Desmarque o que não é o mesmo clipe.":
        "Untick what is not the same clip.",
    "Opções":
        "Options",
    "Comparação":
        "Comparison",
    "Edições (IA)":
        "Editions (AI)",
    "Pesos":
        "Weights",
    "Pesos dos critérios (o áudio nunca entra)":
        "Criteria weights (audio never counts)",
    "↺ Padrão":
        "↺ Default",
    "Voltar ao padrão":
        "Back to default",
    "Análise":
        "Analysis",
    "Quantos instantes do clipe são medidos em todas as fontes (mais = mais firme e mais lento)":
        "How many instants of the clip are measured in every source (more = steadier and slower)",
    "Momentos:":
        "Moments:",
    "Momentos medidos:":
        "Moments measured:",
    "%d linhas":
        "%d lines",
    "Altura máxima da tela comum onde as fontes são comparadas (4K acima disso é reduzido)":
        "Maximum height of the common screen where the sources are compared (4K above this is reduced)",
    "Tela:":
        "Screen:",
    "Tela comum até:":
        "Common screen up to:",
    "Programas":
        "Programs",
    "Programas e pastas":
        "Programs and folders",
    "automático":
        "automatic",
    "Vídeos\\EternalQuality":
        "Videos\\EternalQuality",
    "Saída:":
        "Output:",
    "Pasta de saída:":
        "Output folder:",
    "Limpar cache":
        "Clear cache",
    "Limpar o cache das impressões digitais":
        "Clear the fingerprint cache",
    "%d arquivo(s) de cache apagado(s).":
        "%d cache file(s) deleted.",
    "IA local":
        "Local AI",
    "IA local — grátis, no seu PC (Ollama)":
        "Local AI — free, on your PC (Ollama)",
    "IA local (grátis)":
        "Local AI (free)",
    "Claude · pago":
        "Claude · paid",
    "Claude (pesquisa sozinho na internet; pago)":
        "Claude (searches the internet on its own; paid)",
    "Padrão:":
        "Default:",
    "Usar por padrão:":
        "Use by default:",
    "Qualquer modelo do Ollama serve (o nome como no 'ollama list'); os que leem imagem podem receber as "
    "capturas":
        "Any Ollama model works (named as in 'ollama list'); the ones that read images can receive the captures",
    "Modelo:":
        "Model:",
    "Endereço do Ollama:":
        "Ollama address:",
    "Quanto texto a IA lê de uma vez. Mais = mais memória e mais lento":
        "How much text the AI reads at once. More = more memory and slower",
    "Contexto:":
        "Context:",
    "Memória de leitura:":
        "Reading memory:",
    "Claude, pela API da Anthropic (opcional, pago)":
        "Claude, through the Anthropic API (optional, paid)",
    "guardada: ":
        "stored: ",
    "Testar":
        "Test",
    "Chave:":
        "Key:",
    "Chave da API:":
        "API key:",
    "Máximo de buscas na web por pesquisa (cada busca custa US$ 0,01 na API, mais os tokens)":
        "Maximum web searches per research (each search costs US$ 0.01 on the API, plus tokens)",
    "Buscas:":
        "Searches:",
    "Buscas por pesquisa (até):":
        "Searches per research (up to):",
    "opcional":
        "optional",
    "🔒 criptografada":
        "🔒 encrypted",
    "As chaves ficam criptografadas pelo Windows no seu usuário (nunca no config.json). Deixe em branco para "
    "manter a atual.\nChave da API: console.anthropic.com ▸ API Keys. TMDB: chave v3 ou token de leitura.":
        "Keys are encrypted by Windows for your user (never in config.json). Leave blank to keep the current "
        "one.\nAPI key: console.anthropic.com ▸ API Keys. TMDB: v3 key or read token.",
    "Vazio = achar sozinho":
        "Empty = find automatically",
    "⚠ Sem chave":
        "⚠ No key",
    "Cole a chave primeiro.":
        "Paste the key first.",
    "Captura":
        "Capture",
    "Edição":
        "Edition",
    "ⓘ grátis · 2 a 6 min":
        "ⓘ free · 2 to 6 min",
    "A IA local roda no seu computador, de graça e sem conta, pelo <b>Ollama</b>. Sem placa de vídeo ela usa "
    "o processador: o modelo recomendado é o <b>Qwen3-VL 4B</b> (3,3 GB; lê texto e imagem). Uma avaliação "
    "costuma levar de 2 a 6 minutos.":
        "The local AI runs on your computer, free and with no account, through <b>Ollama</b>. Without a graphics "
        "card it uses the processor: the recommended model is <b>Qwen3-VL 4B</b> (3.3 GB; reads text and "
        "images). An assessment usually takes 2 to 6 minutes.",
    "Baixar Ollama":
        "Download Ollama",
    "Abrir ollama.com/download":
        "Open ollama.com/download",
    "Verificar":
        "Check",
    "Verificar de novo":
        "Check again",
    "2. Modelo":
        "2. Model",
    "Baixar":
        "Download",
    "Baixar o modelo":
        "Download the model",
    "✓ Ollama %s funcionando em %s":
        "✓ Ollama %s running at %s",
    "✗ sem Ollama":
        "✗ no Ollama",
    " Depois de instalar, clique em Verificar.":
        " After installing, click Check.",
    "✓ baixado":
        "✓ downloaded",
    "não baixado":
        "not downloaded",
    "✓ %s já está no Ollama.":
        "✓ %s is already in Ollama.",
    "Ainda não baixado.":
        "Not downloaded yet.",
    "Instale o Ollama primeiro.":
        "Install Ollama first.",
    "Baixando: %s":
        "Downloading: %s",
    "Avaliar edições":
        "Assess editions",
    "Qual edição em mídia física (DVD, Blu-ray, UHD, LaserDisc…) tem a melhor imagem? Dê capturas das "
    "edições, links de análises e fóruns ou texto colado: o EternalQuality mede as capturas (DNR, cor, "
    "enquadramento) e a IA junta tudo num veredito, com as fontes.":
        "Which physical media edition (DVD, Blu-ray, UHD, LaserDisc…) has the best picture? Provide captures of "
        "the editions, links to reviews and forums or pasted text: EternalQuality measures the captures (DNR, "
        "color, framing) and the AI puts it all together in a verdict, with its sources.",
    "título ou link do TMDB":
        "title or TMDB link",
    "ano":
        "year",
    "Obra:":
        "Work:",
    "O que você já ouviu falar — ex.: dizem que o Blu-ray tem DNR exagerado e o DVD italiano é melhor":
        "What you have already heard — e.g. they say the Blu-ray has heavy DNR and the Italian DVD is better",
    "Nota:":
        "Note:",
    "IA local (grátis, no seu PC)":
        "Local AI (free, on your PC)",
    "Capturas na IA":
        "Captures to the AI",
    "Mostrar as capturas para a IA também (lento sem placa de vídeo)":
        "Show the captures to the AI too (slow without a graphics card)",
    "Preparar…":
        "Prepare…",
    "Preparar a IA local…":
        "Prepare the local AI…",
    "IA:":
        "AI:",
    "Arraste capturas do MESMO quadro em cada edição (PNG de preferência) e escreva a edição de cada uma. "
    "Ex.: as comparações do caps-a-holic ou DVDBeaver.":
        "Drag captures of the SAME frame in each edition (PNG preferred) and type the edition of each one. E.g. "
        "the comparisons from caps-a-holic or DVDBeaver.",
    "+ Imagens…":
        "+ Images…",
    "+ Pasta…":
        "+ Folder…",
    "Remover":
        "Remove",
    "Capturas":
        "Captures",
    "um link por linha":
        "one link per line",
    "Um link por linha: análises (DVDBeaver, Blu-ray.com, caps-a-holic…), tópicos de fórum, blogs. O "
    "EternalQuality baixa o texto e a IA lê só o que fala de imagem.":
        "One link per line: reviews (DVDBeaver, Blu-ray.com, caps-a-holic…), forum threads, blogs. "
        "EternalQuality downloads the text and the AI reads only what talks about the picture.",
    "cole textos aqui":
        "paste texts here",
    "Textos de páginas que não abrem direto (fórum com login, proteção contra robôs…), em qualquer língua.":
        "Text from pages that do not open directly (forum with sign-in, robot protection…), in any language.",
    "Texto":
        "Text",
    "Incluir minhas cópias":
        "Include my copies",
    "Incluir as cópias que tenho (fontes da lista principal) — a IA diz a qual edição cada uma corresponde":
        "Include the copies I have (sources in the main list) — the AI says which edition each one corresponds to",
    "suas cópias":
        "your copies",
    "Cópias":
        "Copies",
    "Anteriores:":
        "Previous:",
    "Avaliações anteriores:":
        "Previous assessments:",
    "Relatório…":
        "Report…",
    "Salvar relatório…":
        "Save report…",
    "Parar":
        "Stop",
    "Avaliar":
        "Assess",
    "registro":
        "log",
    "Pesquisar":
        "Search",
    "Ollama não encontrado — só as capturas serão medidas. Use “Preparar…”.":
        "Ollama not found — only the captures will be measured. Use “Prepare…”.",
    "⚠ falta %s":
        "⚠ %s missing",
    "Ollama ✓ · falta baixar o modelo %s (“Preparar…”)":
        "Ollama ✓ · the model %s still needs downloading (“Prepare…”)",
    "✓ chave":
        "✓ key",
    "✗ sem chave":
        "✗ no key",
    "Chave da API %s":
        "API key %s",
    "— falta (Opções ▸ Edições)":
        "— missing (Options ▸ Editions)",
    "Capturas · %d":
        "Captures · %d",
    "%d, de %d %s":
        "%d, from %d %s",
    "edição":
        "edition",
    "edições":
        "editions",
    "Texto ✓":
        "Text ✓",
    "Imagens (%s)":
        "Images (%s)",
    "Pasta com capturas (uma subpasta por edição, de preferência)":
        "Folder with captures (preferably one subfolder per edition)",
    "Não consegui abrir: %s":
        "Could not open: %s",
    "As capturas precisam ser de pelo menos duas edições: escreva a edição de cada uma na coluna Edição.":
        "The captures must come from at least two editions: type the edition of each one in the Edition column.",
    "Estes links não começam com http:// ou https://:\n":
        "These links do not start with http:// or https://:\n",
    "Escreva o título da obra (ou cole o link do TMDB).":
        "Type the title of the work (or paste the TMDB link).",
    "A IA local ainda não está pronta (%s).\n\nAbrir “Preparar a IA local…”?":
        "The local AI is not ready yet (%s).\n\nOpen “Prepare the local AI…”?",
    "falta o Ollama":
        "Ollama is missing",
    "falta baixar %s":
        "%s still needs downloading",
    "A IA local ainda não está pronta. Medir só as capturas agora (sem o veredito da IA)?":
        "The local AI is not ready yet. Measure only the captures now (without the AI verdict)?",
    "A IA local não pesquisa sozinha: sem capturas, links ou texto ela não tem o que avaliar. Continuar "
    "mesmo assim?":
        "The local AI does not search on its own: without captures, links or text it has nothing to assess. "
        "Continue anyway?",
    "A pesquisa com o Claude usa a API da Anthropic e precisa de uma chave de API (console.anthropic.com ▸ "
    "API Keys; a cobrança é por uso, separada da assinatura do claude.ai).\n\nAbrir as Opções para colar a "
    "chave?":
        "Research with Claude uses the Anthropic API and needs an API key (console.anthropic.com ▸ API Keys; it "
        "is billed by usage, separately from the claude.ai subscription).\n\nOpen Options to paste the key?",
    "medindo %d captura(s) de %d edições…":
        "measuring %d capture(s) from %d editions…",
    "TMDB não respondeu (%s)":
        "TMDB did not respond (%s)",
    " · a IA escreveu %d pedaços":
        " · the AI wrote %d pieces",
    "Trabalhando…%s":
        "Working…%s",
    "📄 abrindo ":
        "📄 opening ",
    "… continuando (parte %s)":
        "… continuing (part %s)",
    "Gravado em %s":
        "Saved to %s",
    "Parado.":
        "Stopped.",
    "Erro.":
        "Error.",
    "Parando…":
        "Stopping…",
    "Salvar relatório":
        "Save report",
    " - edições.html":
        " - editions.html",
    "Página HTML (*.html)":
        "HTML page (*.html)",
    "A avaliação ainda está rodando. Parar e fechar?":
        "The assessment is still running. Stop and close?",
    "⚠ confira":
        "⚠ check it",
    "? incerto":
        "? uncertain",
    "Começo":
        "Start",
    "Fim":
        "End",
    "<b>? Onde %s</b>":
        "<b>? Where it %s</b>",
    "começa":
        "starts",
    "termina":
        "ends",
    "<b>Não tenho certeza de onde o clipe %s.</b> %s":
        "<b>I'm not sure where the clip %s.</b> %s",
    "Escolha o <b>%s</b> quadro":
        "Choose the <b>%s</b> frame",
    "último":
        "last",
    "Clique no <b>%s</b> quadro do clipe (a faixa verde embaixo de cada quadro é o som). A moldura verde é a "
    "escolha atual.":
        "Click the clip's <b>%s</b> frame (the green strip under each frame is the sound). The green outline is "
        "the current choice.",
    "PRIMEIRO":
        "FIRST",
    "ÚLTIMO":
        "LAST",
    "Sugestões:":
        "Suggestions:",
    "◀ 24 q":
        "◀ 24 f",
    "24 q ▶":
        "24 f ▶",
    "  ◀ clipe":
        "  ◀ clip",
    "  clipe ▶":
        "  clip ▶",
    "Escolhido: %s (quadro %d da leitura)":
        "Chosen: %s (frame %d of the reading)",
    "Recorte — %s":
        "Crop — %s",
    "Ajustar…":
        "Adjust…",
    "Gravar":
        "Write",
    "Como gravar":
        "How to write it",
    "Quadro exato":
        "Exact frame",
    "Só cópia":
        "Copy only",
    "%d quadros. Confira o primeiro e o último quadro do clipe. Só o clipe vai para o arquivo novo: nada do "
    "clipe vizinho, e o começo e o fim da música não são cortados.":
        "%d frames. Check the clip's first and last frame. Only the clip goes into the new file: nothing from "
        "the neighboring clip, and the start and end of the music are not cut.",
    "último antes":
        "last before",
    "1º DO CLIPE":
        "1st OF THE CLIP",
    "2º do clipe":
        "2nd of the clip",
    "penúltimo do clipe":
        "next to last of the clip",
    "ÚLTIMO DO CLIPE":
        "LAST OF THE CLIP",
    "1º depois":
        "1st after",
    "escolhido por você (quadro %s)":
        "chosen by you (frame %s)",
    "O fim ficou antes do começo: ajuste uma das bordas.":
        "The end came before the start: adjust one of the boundaries.",
    "Fonte":
        "Source",
    "Duração":
        "Duration",
    "Trecho":
        "Clip",
    "Nota":
        "Note",
    "Compara as cópias do mesmo clipe e aponta a melhor IMAGEM (o som vem depois, no EternalDub). Nada é "
    "recodificado.":
        "Compares copies of the same clip and points out the best PICTURE (the sound comes later, in "
        "EternalDub). Nothing is re-encoded.",
    "🔎 Edições…":
        "🔎 Editions…",
    "🔎 Avaliar edições (IA)…":
        "🔎 Assess editions (AI)…",
    "Qual edição em DVD/Blu-ray de um filme, show ou coletânea tem a melhor imagem: mede capturas e a IA "
    "(local e grátis, ou o Claude) avalia — não precisa de arquivo":
        "Which DVD/Blu-ray edition of a movie, show or compilation has the best picture: it measures captures "
        "and the AI (local and free, or Claude) assesses them — no file needed",
    "Sobre":
        "About",
    "Clipe:":
        "Clip:",
    "Artista - Música (ano)":
        "Artist - Song (year)",
    "+ Arquivos…":
        "+ Files…",
    "+ DVD (pasta VIDEO_TS)…":
        "+ DVD (VIDEO_TS folder)…",
    "Achar…":
        "Find…",
    "Achar pelo nome…":
        "Find by name…",
    "Trecho…":
        "Clip…",
    "Trecho do clipe…":
        "Clip range…",
    "Comparar":
        "Compare",
    "Arraste arquivos":
        "Drag files",
    "Arraste arquivos ou pastas de DVD para cá, ou use os botões.":
        "Drag files or DVD folders here, or use the buttons.",
    "Compare para ver qual cópia tem a melhor imagem.":
        "Compare to see which copy has the best picture.",
    "Exportar…":
        "Export…",
    "Exportar o vencedor (sem perda)…":
        "Export the winner (lossless)…",
    "Abrir no EternalDub":
        "Open in EternalDub",
    "Mostrar na pasta":
        "Show in folder",
    "Resultado":
        "Result",
    "Lupa":
        "Magnifier",
    "Detalhe":
        "Detail",
    "Fichas":
        "Sheets",
    "✓ FFmpeg · %s Corte · %s EternalDub":
        "✓ FFmpeg · %s Cut · %s EternalDub",
    "FFmpeg: %s · %s\nMotor de corte: %s\nEternalDub: %s":
        "FFmpeg: %s · %s\nCutting engine: %s\nEternalDub: %s",
    "faltando":
        "missing",
    "achado":
        "found",
    "não achado":
        "not found",
    "Usar…":
        "Use…",
    "Usar o vencedor (já é só o clipe)":
        "Use the winner (it is already just the clip)",
    "Exportar o clipe do vencedor":
        "Export the winner's clip",
    "Vídeos (%s);;Todos os arquivos (*)":
        "Videos (%s);;All files (*)",
    "Fontes do clipe":
        "Sources of the clip",
    "Pasta do DVD (VIDEO_TS ou a pasta do disco)":
        "DVD folder (VIDEO_TS or the disc's folder)",
    "Este DVD tem %d títulos. Qual tem os clipes?\n%s":
        "This DVD has %d titles. Which one has the clips?\n%s",
    "Abrindo %s…":
        "Opening %s…",
    "Abrindo %d fonte(s)…":
        "Opening %d source(s)…",
    "Já estava na lista: %s":
        "Already in the list: %s",
    "Fonte: %s — %s":
        "Source: %s — %s",
    "      áudios: %s%s":
        "      audio tracks: %s%s",
    " · legendas: ":
        " · subtitles: ",
    "%d fonte%s":
        "%d source%s",
    "referência":
        "reference",
    "inteiro":
        "whole",
    "★ Referência: o clipe é procurado nas outras a partir dela\n":
        "★ Reference: the clip is searched for in the others from it\n",
    "✎ Trecho marcado por você":
        "✎ Clip marked by you",
    "O arquivo inteiro":
        "The whole file",
    "O trecho do clipe é achado sozinho":
        "The clip is found automatically",
    "Esquecer trecho":
        "Forget clip",
    "Comparando %d fonte(s)…":
        "Comparing %d source(s)…",
    "Melhor imagem: %s — %s  ·  nota %s":
        "Best picture: %s — %s  ·  score %s",
    "<b>✓ Contra %s</b><ul>%s</ul>":
        "<b>✓ Against %s</b><ul>%s</ul>",
    "<p>1 fonte · veja Fichas</p>":
        "<p>1 source · see Sheets</p>",
    "<b>✗ Perde</b><ul>%s</ul>":
        "<b>✗ Loses</b><ul>%s</ul>",
    "Linhas":
        "Lines",
    "Notas":
        "Scores",
    "Resolução":
        "Resolution",
    "Ruído":
        "Noise",
    "Imagem":
        "Picture",
    "Cores":
        "Colors",
    "<h3>%s · %s — nota %s</h3>":
        "<h3>%s · %s — score %s</h3>",
    "Pasta de saída (será criada a subpasta \"%s\")":
        "Output folder (the subfolder \"%s\" will be created)",
    "%s já é só o clipe: não há nada a cortar.\n\nCopiar o arquivo (byte a byte, com SHA-256 conferido) para a "
    "pasta de saída também?\n\n(Não = usar o arquivo onde ele está; o relatório e o JSON vão para a pasta de "
    "saída do mesmo jeito.)":
        "%s is already just the clip: there is nothing to cut.\n\nCopy the file (byte for byte, with verified "
        "SHA-256) to the output folder too?\n\n(No = use the file where it is; the report and the JSON go to the "
        "output folder either way.)",
    " (fonte %s)":
        " (source %s)",
    "Exportando %s…":
        "Exporting %s…",
    "Cancelado":
        "Canceled",
    "Exportação cancelada.":
        "Export canceled.",
    "Gravando o clipe de %s…":
        "Writing the clip from %s…",
    "Procurando o começo e o fim do clipe em %s…":
        "Looking for the clip's start and end in %s…",
    "Pronto: %s":
        "Done: %s",
    "✓ Pronto · refaz %d q\n\n%s":
        "✓ Done · redoes %d f\n\n%s",
    "✓ Pronto · sem perda\n\n%s":
        "✓ Done · lossless\n\n%s",
    "\n\nRelatório e JSON em:\n":
        "\n\nReport and JSON in:\n",
    "O vencedor é um trecho de um arquivo maior: exporte primeiro (sem perda) e depois abra no EternalDub.":
        "The winner is a stretch of a larger file: export it first (lossless) and then open it in EternalDub.",
    "EternalDub aberto (%s) com %s":
        "EternalDub opened (%s) with %s",
    "Abrindo no EternalDub…":
        "Opening in EternalDub…",
    "comparação":
        "comparison",
    "Não consegui gravar: %s":
        "Could not write: %s",
    "Relatório: %s":
        "Report: %s",
    "<b>%s %s</b> — família EternalTools<br><br>Compara cópias do mesmo clipe (VOB, AVI, MKV, capítulo de "
    "DVD, trecho de uma live…) e aponta a melhor <b>imagem</b>: resolução real (detalhe confirmado pelas "
    "outras cópias), compressão, ruído, movimento (mesclas, pente), imagem completa (bordas, logo, "
    "proporção) e cores.<br><br>A análise só lê quadros. O clipe é gravado no quadro exato (começo e fim "
    "achados pela tela preta, silêncio, cortes e capítulos; pergunta quando não tem certeza): tudo copiado "
    "byte a byte pelo motor do EternalCut, menos os poucos quadros das pontas até o quadro-chave mais perto, "
    "recodificados na qualidade máxima. Sempre conferido.<br><br>FFmpeg: %s":
        "<b>%s %s</b> — EternalTools family<br><br>Compares copies of the same clip (VOB, AVI, MKV, DVD chapter, "
        "stretch of a live…) and points out the best <b>picture</b>: real resolution (detail confirmed by the "
        "other copies), compression, noise, motion (blends, combing), complete picture (borders, logo, aspect "
        "ratio) and colors.<br><br>The analysis only reads frames. The clip is written at the exact frame (start "
        "and end found by black screen, silence, cuts and chapters; it asks when unsure): everything copied byte "
        "for byte by the EternalCut engine, except the few frames at the ends up to the nearest keyframe, "
        "re-encoded at maximum quality. Always verified.<br><br>FFmpeg: %s",
    "Qwen3-VL 4B · 3,3 GB · recomendado sem placa de vídeo":
        "Qwen3-VL 4B · 3.3 GB · recommended without a graphics card",
    "Qwen3-VL 2B · 1,9 GB · mais rápido, mais simples":
        "Qwen3-VL 2B · 1.9 GB · faster, simpler",
    "Qwen3-VL 8B · 6,1 GB · melhor, bem lento sem placa de vídeo":
        "Qwen3-VL 8B · 6.1 GB · better, quite slow without a graphics card",
    "O modelo não está no Ollama (%s). Use “Preparar a IA local…” para baixar.":
        "The model is not in Ollama (%s). Use “Prepare the local AI…” to download it.",
    "O Ollama respondeu %d: %s":
        "Ollama responded %d: %s",
    "Não achei o Ollama em %s. Ele precisa estar instalado (ollama.com, grátis) e aberto — o ícone fica "
    "perto do relógio do Windows.":
        "Ollama was not found at %s. It must be installed (ollama.com, free) and open — its icon is near the "
        "Windows clock.",
    "O Ollama não conseguiu baixar %s: %s":
        "Ollama could not download %s: %s",
    "%s recusou o download (%d — proteção contra robôs). Abra no navegador, copie o texto e cole em “Texto "
    "colado”.":
        "%s refused the download (%d — robot protection). Open it in the browser, copy the text and paste it in "
        "“Pasted text”.",
    "%s respondeu %d.":
        "%s responded %d.",
    "Não consegui abrir %s: %s":
        "Could not open %s: %s",
    "%s veio quase sem texto (página montada por JavaScript ou bloqueada). Copie o texto no navegador e cole "
    "em “Texto colado”.":
        "%s came with almost no text (page built by JavaScript or blocked). Copy the text in the browser and "
        "paste it in “Pasted text”.",
    "IA local (Ollama)":
        "Local AI (Ollama)",
    "limite de texto atingido; %s ficou de fora":
        "text limit reached; %s was left out",
    "link informado":
        "given link",
    "%d caracteres lidos":
        "%d characters read",
    "Texto colado pela pessoa":
        "Text pasted by the person",
    "Texto colado":
        "Pasted text",
    "texto colado":
        "pasted text",
    "%d caracteres":
        "%d characters",
    "mandando %d imagem(ns) para a IA (sem placa de vídeo, cada uma leva um tempo)":
        "sending %d image(s) to the AI (without a graphics card, each one takes a while)",
    "a IA local está lendo (%d caracteres)…":
        "the local AI is reading (%d characters)…",
    "A IA local deu erro: %s":
        "The local AI returned an error: %s",
    "a IA local não devolveu um JSON válido; o texto dela está abaixo":
        "the local AI did not return valid JSON; its text is below",
    "mesma velocidade":
        "same speed",
    "PAL 4% mais rápido (24→25 qps)":
        "PAL 4% faster (24→25 fps)",
    "4% mais lento (25→24 qps)":
        "4% slower (25→24 fps)",
    "0,1% mais rápido":
        "0.1% faster",
    "0,1% mais lento":
        "0.1% slower",
    "Não consegui ler a imagem de %s entre %s e %s.":
        "Could not read the picture of %s between %s and %s.",
    "Conferindo o capítulo %d de %s (%s)...":
        "Checking chapter %d of %s (%s)...",
    "Procurando o clipe em %s (%s)...":
        "Looking for the clip in %s (%s)...",
    "Não deu para comparar a imagem de %s (a imagem é toda lisa?).":
        "Could not compare the picture of %s (is it all flat?).",
    "Ajuste fino ao quadro (%s)...":
        "Fine-tuning to the frame (%s)...",
    "impressão digital (capítulo %d)":
        "fingerprint (chapter %d)",
    "impressão digital":
        "fingerprint",
    "capítulo %d":
        "chapter %d",
    "%d%% do clipe":
        "%d%% of the clip",
    "OUTRA EDIÇÃO?":
        "ANOTHER EDIT?",
    "faixas em cima/embaixo (%d + %d px)":
        "strips at top/bottom (%d + %d px)",
    "faixas nas laterais (%d + %d px)":
        "strips at the sides (%d + %d px)",
    "progressivo com PENTE (entrelaçamento queimado na imagem)":
        "progressive with COMBING (interlacing burned into the picture)",
    "telecine (filme em 29,97 qps com campos repetidos)":
        "telecine (film at 29.97 fps with repeated fields)",
    "entrelaçado em %d%% dos quadros com movimento (partes em vídeo, %s campos/s)":
        "interlaced in %d%% of the frames with motion (parts on video, %s fields/s)",
    "progressivo (marcado como entrelaçado, mas a imagem é de quadros inteiros)":
        "progressive (flagged as interlaced, but the picture is whole frames)",
    "superior":
        "top",
    "inferior":
        "bottom",
    "do meio":
        "middle",
    "esquerdo":
        "left",
    "direito":
        "right",
    "canto %s %s":
        "%s %s corner",
    "parte %s":
        "%s part",
    "Claude Sonnet 5.5 (recomendado: bom e mais barato)":
        "Claude Sonnet 5.5 (recommended: good and cheaper)",
    "Claude Opus 5.5 (mais caprichado, mais caro)":
        "Claude Opus 5.5 (more thorough, more expensive)",
    "Claude Haiku 5.5 (rápido e barato, menos minucioso)":
        "Claude Haiku 5.5 (fast and cheap, less detailed)",
    "filme":
        "movie",
    "coletânea de videoclipes":
        "music video compilation",
    "show / concerto filmado":
        "show / filmed concert",
    "série / desenho":
        "series / cartoon",
    "DPAPI falhou":
        "DPAPI failed",
    "A chave da API foi recusada (401). Confira a chave em Opções ▸ Pesquisa com IA.":
        "The API key was refused (401). Check the key in Options ▸ Editions (AI).",
    "A chave não tem permissão para isso (403): %s":
        "The key does not have permission for this (403): %s",
    "Modelo ou endereço não encontrado (404): %s":
        "Model or address not found (404): %s",
    "Limite de uso da API atingido (429). Espere um pouco ou confira o saldo/limites no console.":
        "API usage limit reached (429). Wait a while or check the balance/limits in the console.",
    "A API da Anthropic está sobrecarregada ou fora do ar (%d). Tente de novo em alguns minutos.":
        "The Anthropic API is overloaded or down (%d). Try again in a few minutes.",
    "A API respondeu %d: %s":
        "The API responded %d: %s",
    "Chave OK. Modelos disponíveis: %s":
        "Key OK. Available models: %s",
    "Sem conexão com a API: %s":
        "No connection to the API: %s",
    "busca falhou: %s":
        "search failed: %s",
    "não abriu a página: %s":
        "did not open the page: %s",
    "A API interrompeu a resposta: %s":
        "The API interrupted the answer: %s",
    "Falta a chave da API da Anthropic. Crie uma em console.anthropic.com (API Keys) e cole em Opções ▸ "
    "Pesquisa com IA.":
        "The Anthropic API key is missing. Create one at console.anthropic.com (API Keys) and paste it in "
        "Options ▸ Editions (AI).",
    "usando a versão básica das ferramentas de busca (%s)":
        "using the basic version of the search tools (%s)",
    "%s — tentando de novo em %d s":
        "%s — trying again in %d s",
    "conexão caiu (%s) — tentando de novo":
        "connection dropped (%s) — trying again",
    "Sem conexão com a API da Anthropic: %s":
        "No connection to the Anthropic API: %s",
    "a resposta passou do limite de tamanho; pedindo para terminar":
        "the answer went over the size limit; asking it to finish",
    "a IA não devolveu o resumo estruturado (JSON); o texto dela está abaixo":
        "the AI did not return the structured summary (JSON); its text is below",
    "%s - quadro %d.png":
        "%s - frame %d.png",
    "DVD-Video %s %s, título %d de %d, %s, %d capítulos":
        "DVD-Video %s %s, title %d of %d, %s, %d chapters",
    "áudios: %s":
        "audio tracks: %s",
    "legendas: %s":
        "subtitles: %s",
    "outros títulos: %s":
        "other titles: %s",
    "vídeo: %s":
        "video: %s",
    "%s Mb/s no total":
        "%s Mb/s in total",
    "programas: %s":
        "programs: %s",
    "título nas etiquetas: %s":
        "title in the tags: %s",
    "nota de imagem no EternalQuality: %s%s":
        "EternalQuality picture score: %s%s",
    "<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\"><title>EternalQuality · releases · "
    "%s</title><style>%s .rel{margin:10px 0} .selo{display:inline-block;padding:1px 8px;border-radius:9px;font-size:12px;margin-right:6px;background:#2c313b} "
    ".bom{background:#1f6f45} .medio{background:#6b5a12} .ruim{background:#6b2323} "
    ".rec{border-color:#3ddc84}</style></head><body><main>":
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>EternalQuality · releases · "
        "%s</title><style>%s .rel{margin:10px 0} .selo{display:inline-block;padding:1px 8px;border-radius:9px;font-size:12px;margin-right:6px;background:#2c313b} "
        ".bom{background:#1f6f45} .medio{background:#6b5a12} .ruim{background:#6b2323} "
        ".rec{border-color:#3ddc84}</style></head><body><main>",
    "<div class=\"cab\">%s<div><div class=\"sub\">EternalQuality · avaliação de edições "
    "(%s)</div><h1>%s</h1><div class=\"sub\">%s%s · %s · %d buscas, %d páginas lidas</div></div></div><div "
    "class=\"linha-vermelha\"></div>":
        "<div class=\"cab\">%s<div><div class=\"sub\">EternalQuality · edition assessment (%s)</div><h1>%s</h1><div "
        "class=\"sub\">%s%s · %s · %d searches, %d pages read</div></div></div><div class=\"linha-vermelha\"></div>",
    "<footer>Feito pelo EternalQuality %s com o %s e busca na web. A IA resume o que achou; confira nas "
    "fontes.</footer></main></body></html>":
        "<footer>Made by EternalQuality %s with %s and web search. The AI summarizes what it found; check the "
        "sources.</footer></main></body></html>",
    "<h2>Medido nas capturas</h2><p class=\"sub\">%d quadro(s) iguais alinhados na tela de %s; grão e textura "
    "comparados na mesma escala (≈%s linhas), em relação à outra edição que mais preserva (100%% = igual). "
    "Medida, não opinião.</p>":
        "<h2>Measured on the captures</h2><p class=\"sub\">%d matching frame(s) aligned on the screen of %s; grain "
        "and texture compared at the same scale (≈%s lines), relative to the other edition that preserves the "
        "most (100%% = same). Measurement, not opinion.</p>",
    "<table class=\"ficha\"><tr><th>Edição</th><th>Captura</th><th>DNR</th><th>Grão</th><th>Textura "
    "fina</th><th>Enquadramento</th><th>Cor</th></tr>":
        "<table class=\"ficha\"><tr><th>Edition</th><th>Capture</th><th>DNR</th><th>Grain</th><th>Fine "
        "texture</th><th>Framing</th><th>Color</th></tr>",
    "<div class=\"cartao\"><p>A IA não devolveu o resumo estruturado. O texto completo:</p><div>%s</div></div>":
        "<div class=\"cartao\"><p>The AI did not return the structured summary. The full "
        "text:</p><div>%s</div></div>",
    "<div class=\"cartao vencedor rec\"><div class=\"sub\">EDIÇÃO RECOMENDADA · confiança %s</div><div "
    "class=\"titulo\" style=\"font-size:20px;font-weight:700\">%s</div><p>%s</p>%s%s</div>":
        "<div class=\"cartao vencedor rec\"><div class=\"sub\">RECOMMENDED EDITION · confidence %s</div><div "
        "class=\"titulo\" style=\"font-size:20px;font-weight:700\">%s</div><p>%s</p>%s%s</div>",
    "<p class=\"sub\">2ª opção: %s</p>":
        "<p class=\"sub\">2nd choice: %s</p>",
    "<h2>Suas cópias</h2><div class=\"cartao\"><p>%s</p></div>":
        "<h2>Your copies</h2><div class=\"cartao\"><p>%s</p></div>",
    "<h2>Edições encontradas</h2>":
        "<h2>Editions found</h2>",
    "realce":
        "sharpening",
    "cor":
        "color",
    "enquadr.":
        "framing",
    "compressão":
        "compression",
    " · imagem <span class=\"nota\">%s/10</span>":
        " · picture <span class=\"nota\">%s/10</span>",
    "Sistema":
        "System",
    "Proporção":
        "Aspect ratio",
    "Duração / versão":
        "Duration / version",
    "Códigos":
        "Codes",
    "<b>A favor:</b><ul class=\"pro\">%s</ul>":
        "<b>For:</b><ul class=\"pro\">%s</ul>",
    "<b>Contra:</b><ul class=\"contra\">%s</ul>":
        "<b>Against:</b><ul class=\"contra\">%s</ul>",
    "<p class=\"sub\">Fontes: %s</p>":
        "<p class=\"sub\">Sources: %s</p>",
    "<h2>O que não deu para confirmar</h2><div class=\"aviso\">%s</div>":
        "<h2>What could not be confirmed</h2><div class=\"aviso\">%s</div>",
    "<h2>Rastro da pesquisa</h2><p class=\"sub\">Buscas: %s</p>":
        "<h2>Research trail</h2><p class=\"sub\">Searches: %s</p>",
    "<p class=\"sub\">Páginas lidas inteiras:</p><ul>%s</ul>":
        "<p class=\"sub\">Pages read in full:</p><ul>%s</ul>",
    "<p class=\"sub\">IA local %s (grátis, no seu PC) · %s tokens lidos, %s escritos · %d link(s) · %s</p>":
        "<p class=\"sub\">Local AI %s (free, on your PC) · %s tokens read, %s written · %d link(s) · %s</p>",
    "<p class=\"sub\">Só medida (sem IA) · %s</p>":
        "<p class=\"sub\">Measurement only (no AI) · %s</p>",
    "<p class=\"sub\">%s · %s tokens de entrada, %s de saída · %d buscas (US$ 10 por 1.000 buscas, mais os "
    "tokens) · %s</p>":
        "<p class=\"sub\">%s · %s input tokens, %s output · %d searches (US$ 10 per 1,000 searches, plus tokens) · "
        "%s</p>",
    "Resolução real":
        "Real resolution",
    "Compressão":
        "Compression",
    "Ruído e artefatos":
        "Noise and artifacts",
    "Movimento":
        "Motion",
    "Imagem completa":
        "Complete picture",
    "Cores e níveis":
        "Colors and levels",
    "Detalhe de verdade (confirmado pelas outras cópias), em linhas de TV por altura da imagem.":
        "Real detail (confirmed by the other copies), in TV lines per picture height.",
    "Blocos de compressão visíveis e quantos bits cada pixel recebe.":
        "Visible compression blocks and how many bits each pixel receives.",
    "Ruído, chuvisco e \"mosquitos\" que só esta cópia tem.":
        "Noise, snow and \"mosquitoes\" only this copy has.",
    "Quadros mesclados (conversão PAL↔NTSC), pente queimado, quadros repetidos.":
        "Blended frames (PAL↔NTSC conversion), burned-in combing, repeated frames.",
    "Quanto da cena aparece, logo de TV/marca d'água, proporção da tela.":
        "How much of the scene shows, TV logo/watermark, screen aspect ratio.",
    "Pretos esmagados, brancos estourados, cores desbotadas.":
        "Crushed blacks, blown-out whites, washed-out colors.",
    "verificada pelas outras cópias":
        "verified by the other copies",
    "espectro do arquivo (com 2 fontes só o detalhe em comum é verificável)":
        "file spectrum (with 2 sources only the shared detail can be verified)",
    "espectro do arquivo":
        "file spectrum",
    "AMPLIADO: o detalhe acaba bem antes do limite do arquivo nas duas direções — a imagem de origem tinha ≈ "
    "%d×%d pixels (%s × %s linhas)":
        "UPSCALED: the detail ends well before the file's limit in both directions — the source picture had ≈ "
        "%d×%d pixels (%s × %s lines)",
    "Degrau periódico a cada %s px fora da grade do codec: blocos de uma compressão anterior (cópia de uma "
    "cópia, provavelmente ampliada)":
        "Periodic step every %s px off the codec's grid: blocks from an earlier compression (a copy of a copy, "
        "probably upscaled)",
    "Etiquetas indicam processamento: ":
        "Tags indicate processing: ",
    "Detalhe acima do que as outras cópias mostram e quase sem ruído: pode ser um scan novo do filme OU "
    "reconstrução por IA (não dá para confirmar)":
        "Detail above what the other copies show and almost no noise: it may be a new film scan OR an AI "
        "reconstruction (cannot be confirmed)",
    "Blocos de compressão visíveis (degrau %s maior nas bordas da grade 8×8)":
        "Visible compression blocks (step %s larger at the edges of the 8×8 grid)",
    "%s dos quadros são MESCLAS de dois quadros (conversão de padrão PAL↔NTSC mal feita: fantasmas no "
    "movimento)":
        "%s of the frames are BLENDS of two frames (badly done PAL↔NTSC standard conversion: ghosts in motion)",
    "Entrelaçamento queimado na imagem (pente nas bordas quando há movimento)":
        "Interlacing burned into the picture (combing on the edges when there is motion)",
    "Menos instantes de movimento por segundo que as outras (%s contra %s): cópia desentrelaçada/convertida "
    "que perdeu parte do movimento, ou quadros repetidos":
        "Fewer instants of motion per second than the others (%s against %s): deinterlaced/converted copy that "
        "lost part of the motion, or repeated frames",
    "%s a menos na largura":
        "%s less in width",
    "%s a menos na altura":
        "%s less in height",
    "Mostra menos da cena que a cópia mais completa (%s)":
        "Shows less of the scene than the most complete copy (%s)",
    "Logo / marca d'água fixa no %s":
        "Fixed logo / watermark at the %s",
    "Proporção errada: o arquivo diz %s, a imagem é %s (fica %s %s). Dá para consertar SEM PERDA mudando só "
    "a marca de proporção no MKV":
        "Wrong aspect ratio: the file says %s, the picture is %s (it looks %s %s). It can be fixed LOSSLESSLY by "
        "changing only the aspect-ratio flag in the MKV",
    "esticada":
        "stretched",
    "achatada":
        "squeezed",
    "Proporção talvez errada: %d×%d com pixel quadrado (DVD sem a marca de proporção?)":
        "Aspect ratio may be wrong: %d×%d with square pixels (DVD without the aspect-ratio flag?)",
    "Barras pretas: ":
        "Black bars: ",
    "Pretos esmagados":
        "Crushed blacks",
    "Brancos estourados":
        "Blown-out whites",
    "%s (%s da imagem no limite, contra %s nas outras)":
        "%s (%s of the picture at the limit, against %s in the others)",
    "Cores desbotadas (saturação %s das outras)":
        "Washed-out colors (saturation %s of the others')",
    "Cores exageradas (saturação %s das outras)":
        "Exaggerated colors (saturation %s of the others')",
    "Outra edição do clipe: só %s bate com a referência":
        "Another edit of the clip: only %s matches the reference",
    "Imagem entrelaçada em %d%% dos quadros com movimento: o player precisa desentrelaçar (o Ambário faz "
    "isso sozinho)":
        "Interlaced picture in %d%% of the frames with motion: the player must deinterlace it (Ambário does it "
        "automatically)",
    "O clipe da referência quase não aparece aqui: nota pela metade":
        "The reference clip hardly appears here: score halved",
    "AMPLIADA: tem %d linhas de imagem contra %d de %s, mas não mais detalhe confirmado (≈ %s contra %s "
    "linhas úteis)":
        "UPSCALED: it has %d picture lines against %d in %s, but no more confirmed detail (≈ %s against %s "
        "useful lines)",
    "Todas as cópias têm bem menos detalhe que os pixels do arquivo (a melhor usa ≈ %s da resolução): o "
    "master deste clipe já é suave — a diferença entre elas está na compressão e no que cada uma perdeu a "
    "mais.":
        "All the copies have much less detail than the file's pixels (the best uses ≈ %s of the resolution): "
        "this clip's master is already soft — the difference between them is in the compression and in what each "
        "one lost further.",
    "Mais detalhe na faixa que as duas cópias têm em comum (até ≈ %s linhas): %s guarda só %s da energia de "
    "detalhe de %s":
        "More detail in the band both copies share (up to ≈ %s lines): %s keeps only %s of the detail energy of "
        "%s",
    "Mais detalhe de verdade: ≈ %s × %s linhas úteis (horizontal × vertical) contra %s × %s de %s":
        "More real detail: ≈ %s × %s useful lines (horizontal × vertical) against %s × %s in %s",
    " (%s é ampliado)":
        " (%s is upscaled)",
    "Compressão mais leve: %s de bloco contra %s; %s Mb/s em %s contra %s Mb/s em %s":
        "Lighter compression: %s of blocking against %s; %s Mb/s in %s against %s Mb/s in %s",
    "Menos ruído/artefatos: %s da energia de detalhe é ruído, contra %s em %s":
        "Less noise/artifacts: %s of the detail energy is noise, against %s in %s",
    "Menos ruído (%s contra %s níveis)":
        "Less noise (%s against %s levels)",
    "%s tem %s de quadros mesclados":
        "%s has %s of blended frames",
    "%s tem pente queimado":
        "%s has burned-in combing",
    "cadência mais fiel":
        "more faithful cadence",
    "Movimento mais limpo: ":
        "Cleaner motion: ",
    "sem logo (%s tem logo no %s)":
        "no logo (%s has a logo at the %s)",
    "mostra mais da cena (%s contra %s)":
        "shows more of the scene (%s against %s)",
    "proporção certa (%s está em %s em vez de %s)":
        "right aspect ratio (%s is at %s instead of %s)",
    "Imagem mais completa: ":
        "More complete picture: ",
    "enquadramento melhor":
        "better framing",
    "Níveis e cores mais fiéis (menos pretos esmagados/brancos estourados)":
        "More faithful levels and colors (fewer crushed blacks/blown-out whites)",
    "%s  (+%s pontos)":
        "%s  (+%s points)",
    "Empate técnico com %s: as duas cópias são praticamente iguais na imagem (diferença de %s ponto). "
    "Qualquer uma serve; %s ficou na frente por pouco.":
        "Technical tie with %s: the two copies are practically the same in picture (difference of %s point). "
        "Either one works; %s came out ahead by a little.",
    "%s: %s é melhor (%s pontos)":
        "%s: %s is better (%s points)",
    "%s · %s — nota %s":
        "%s · %s — score %s",
    "<svg viewBox=\"0 0 %d %d\" width=\"100%%\" role=\"img\" aria-label=\"Detalhe por faixa\">":
        "<svg viewBox=\"0 0 %d %d\" width=\"100%%\" role=\"img\" aria-label=\"Detail per band\">",
    "<text x=\"%d\" y=\"%d\" fill=\"#8a8f98\" font-size=\"12\" text-anchor=\"middle\">linhas de TV por altura da "
    "imagem (detalhe mais fino →)</text>":
        "<text x=\"%d\" y=\"%d\" fill=\"#8a8f98\" font-size=\"12\" text-anchor=\"middle\">TV lines per picture height "
        "(finer detail →)</text>",
    "Contêiner":
        "Container",
    "título %d de %d · %s · %s · %d capítulos":
        "title %d of %d · %s · %s · %d chapters",
    "pixel %s · tela %s%s":
        "pixel %s · screen %s%s",
    " · imagem útil %s":
        " · useful picture %s",
    "Quadros por segundo":
        "Frames per second",
    "Bitrate do vídeo no trecho":
        "Video bitrate in the clip",
    "%s Mb/s%s · %s bits/pixel (≈ %s em MPEG-2)":
        "%s Mb/s%s · %s bits/pixel (≈ %s in MPEG-2)",
    " (declarado)":
        " (declared)",
    "Quadro-chave a cada":
        "Keyframe every",
    "Área útil":
        "Useful area",
    "%d×%d px (%s do quadro)%s":
        "%d×%d px (%s of the frame)%s",
    "Da cena mostrada":
        "Scene shown",
    "%s da cópia mais completa":
        "%s of the most complete copy",
    "Resolução útil":
        "Useful resolution",
    "≈ %s × %s linhas (H × V) · %s":
        "≈ %s × %s lines (H × V) · %s",
    "Detalhe em comum com a outra cópia":
        "Detail shared with the other copy",
    "até ≈ %s linhas":
        "up to ≈ %s lines",
    "Espectro do arquivo":
        "File spectrum",
    "corte em %s × %s linhas%s":
        "cutoff at %s × %s lines%s",
    " · AMPLIADO (corte abrupto)":
        " · UPSCALED (abrupt cutoff)",
    " · sem sinal de ampliação":
        " · no sign of upscaling",
    "Blocos (grade 8×8)":
        "Blocks (8×8 grid)",
    "Ruído nas partes lisas":
        "Noise in flat areas",
    "%s níveis (σ)":
        "%s levels (σ)",
    "Ruído/artefato no detalhe":
        "Noise/artifacts in the detail",
    "%s da energia":
        "%s of the energy",
    "%s instantes/s · %s quadros mesclados · %s repetidos":
        "%s instants/s · %s blended frames · %s repeated",
    "Níveis":
        "Levels",
    "pretos no limite %s · brancos no limite %s · saturação %s":
        "blacks at the limit %s · whites at the limit %s · saturation %s",
    "Áudio (não entra na nota)":
        "Audio (does not count in the score)",
    "Programas / origem":
        "Programs / origin",
    "Onde está o clipe":
        "Where the clip is",
    "referência: %s → %s":
        "reference: %s → %s",
    "Tamanho do arquivo":
        "File size",
    "<p class=\"sub\">Nenhum defeito encontrado.</p>":
        "<p class=\"sub\">No defect found.</p>",
    "<table class=\"ficha\">%s</table><h3>Observações</h3>%s":
        "<table class=\"ficha\">%s</table><h3>Remarks</h3>%s",
    "<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">":
        "<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">",
    "<div class=\"cab\">%s<div><div class=\"sub\">EternalQuality · comparação de fontes · só a IMAGEM conta (o "
    "áudio vem depois, pelo EternalDub)</div><h1>%s</h1><div class=\"sub\">%s · %d fonte%s · %s · "
    "%s</div></div></div><div class=\"linha-vermelha\"></div>":
        "<div class=\"cab\">%s<div><div class=\"sub\">EternalQuality · source comparison · only the PICTURE counts "
        "(the audio comes later, through EternalDub)</div><h1>%s</h1><div class=\"sub\">%s · %d source%s · %s · "
        "%s</div></div></div><div class=\"linha-vermelha\"></div>",
    "<p>Nota <b class=\"%s\" style=\"font-size:20px\">%s</b> de 100 · %s</p>":
        "<p>Score <b class=\"%s\" style=\"font-size:20px\">%s</b> out of 100 · %s</p>",
    "<b>Por que venceu (contra o 2º colocado, %s):</b><ul class=\"pro\">%s</ul>":
        "<b>Why it won (against 2nd place, %s):</b><ul class=\"pro\">%s</ul>",
    "<b>Onde perde:</b><ul class=\"contra\">%s</ul>":
        "<b>Where it loses:</b><ul class=\"contra\">%s</ul>",
    "<h3>Exportado sem perda</h3><p class=\"mono\">%s</p><ul>%s</ul>":
        "<h3>Exported losslessly</h3><p class=\"mono\">%s</p><ul>%s</ul>",
    "<h2>Placar</h2><table><tr><th>#</th><th>Fonte</th><th>Nota</th>%s<th>Resolução "
    "útil</th><th>Vídeo</th></tr>":
        "<h2>Scoreboard</h2><table><tr><th>#</th><th>Source</th><th>Score</th>%s<th>Useful "
        "resolution</th><th>Video</th></tr>",
    "<th title=\"%s\">%s<br><span class=\"sub\">peso %s</span></th>":
        "<th title=\"%s\">%s<br><span class=\"sub\">weight %s</span></th>",
    "<tr><td>%dº</td><td><span class=\"letra\" style=\"background:%s\">%s</span>%s<div "
    "class=\"sub\">%s</div></td><td class=\"n\"><span class=\"nota %s\">%s</span><br><span class=\"barra\"><i "
    "style=\"width:%d%%\"></i></span></td>%s<td class=\"n\">%s × %s</td><td>%s<div class=\"sub\">%s "
    "Mb/s</div></td></tr>":
        "<tr><td>#%d</td><td><span class=\"letra\" style=\"background:%s\">%s</span>%s<div "
        "class=\"sub\">%s</div></td><td class=\"n\"><span class=\"nota %s\">%s</span><br><span class=\"barra\"><i "
        "style=\"width:%d%%\"></i></span></td>%s<td class=\"n\">%s × %s</td><td>%s<div class=\"sub\">%s "
        "Mb/s</div></td></tr>",
    "<h2>Lupa: o mesmo instante em todas as fontes</h2><p class=\"sub\">Primeiro, o 1º e o 2º "
    "colocados, alinhados, um sobre o outro: arraste a linha para comparar. Depois, o quadro inteiro "
    "como cada cópia é (com a proporção certa) e o mesmo pedaço das cópias alinhadas, sem "
    "suavizar: clique para ampliar 2× e 3×.</p>":
        "<h2>Magnifier: the same instant in every source</h2><p class=\"sub\">First, the 1st and 2nd places, "
        "aligned, one over the other: drag the line to compare. Then the whole frame as each copy is (with the "
        "right aspect ratio) and the same piece of the aligned copies, unsmoothed: click to enlarge 2× and 3×.</p>",
    "<h3>%s do clipe (tempo da referência)</h3>":
        "<h3>%s of the clip (reference time)</h3>",
    "<figure><div class=\"recortes-caixa\"><div class=\"recortes\">%s</div></div><figcaption><b>%s</b> · recorte "
    "alinhado %d×%d da tela comum</figcaption></figure>":
        "<figure><div class=\"recortes-caixa\"><div class=\"recortes\">%s</div></div><figcaption><b>%s</b> · aligned "
        "%d×%d crop of the common screen</figcaption></figure>",
    "três cantos (cada fonte confirmada pelas outras)":
        "three-cornered (each source confirmed by the others)",
    "par (só o detalhe em comum)":
        "pair (only the shared detail)",
    "<h2>Detalhe por faixa</h2><p class=\"sub\">Quanto do detalhe de cada faixa de frequência cada cópia "
    "guarda, comparado com a melhor naquela faixa (100%%). Método: %s. Detalhe que só uma cópia tem não "
    "conta (pode ser ruído, blocos ou um logo).</p><div class=\"cartao\">%s</div>":
        "<h2>Detail per band</h2><p class=\"sub\">How much of the detail in each frequency band each copy keeps, "
        "compared with the best one in that band (100%%). Method: %s. Detail only one copy has does not count "
        "(it may be noise, blocks or a logo).</p><div class=\"cartao\">%s</div>",
    "<h2>Ficha de cada fonte</h2>":
        "<h2>Sheet for each source</h2>",
    "<div class=\"cartao\" style=\"margin-bottom:14px\"><div class=\"titulo\"><span class=\"letra\" "
    "style=\"background:%s\">%s</span><b>%s</b> · nota %s</div>%s</div>":
        "<div class=\"cartao\" style=\"margin-bottom:14px\"><div class=\"titulo\"><span class=\"letra\" "
        "style=\"background:%s\">%s</span><b>%s</b> · score %s</div>%s</div>",
    "<h2>Como foi medido</h2><div class=\"metodo\">\n<p><b>Os mesmos quadros em todas as fontes.</b> O clipe é "
    "achado em cada arquivo por uma impressão digital da imagem\n(1 quadro a cada 0,5 s, reduzido a 32×24) e "
    "ajustado ao quadro; num DVD, os capítulos com a duração certa são\nconferidos primeiro. As medidas são "
    "feitas em %d momentos do clipe, de preferência em cenas paradas.</p>\n<p><b>Tela comum.</b> Cada fonte é "
    "alinhada à de mais pixels (escala e posição ao centésimo de pixel). Daí saem\nquanto da cena cada cópia "
    "mostra e se a proporção marcada no arquivo está errada.</p>\n<p><b>Detalhe verdadeiro.</b> Em cada faixa "
    "de frequência, o que é igual entre as cópias é a cena; o que só uma\ncópia tem é ruído, bloco, chuvisco "
    "ou logo. Com 3 ou mais fontes, o \"chapéu de três cantos\" separa sinal e ruído de\ncada uma; com 2, só o "
    "detalhe em comum é verificável. A resolução útil é onde o sinal confirmado fica abaixo do\nruído, em "
    "linhas de TV por altura da imagem (DVD ≈ 500, VHS ≈ 240).</p>\n<p><b>Ampliação.</b> Uma imagem ampliada "
    "tem um \"penhasco\" no espectro: a energia cai de repente e fica num piso.\nBlocos de uma compressão "
    "anterior que aparecem fora da grade 8×8 também denunciam cópia de cópia.</p>\n<p><b>Nada foi "
    "recodificado.</b> A análise só lê quadros; a exportação é cópia de setores (DVD), de pacotes (motor do\n"
    "EternalCut) ou de bytes alinhados ao GOP (VOB/MPG), sempre conferida.</p></div>":
        "<h2>How it was measured</h2><div class=\"metodo\">\n<p><b>The same frames in every source.</b> The clip is "
        "located in each file by a picture fingerprint\n(1 frame every 0.5 s, reduced to 32×24) and adjusted to "
        "the frame; on a DVD, chapters with the right duration are\nchecked first. Measurements are made at %d "
        "moments of the clip, preferably in still scenes.</p>\n<p><b>Common screen.</b> Each source is aligned to "
        "the one with the most pixels (scale and position to a hundredth of a pixel). This gives\nhow much of the "
        "scene each copy shows and whether the aspect ratio flagged in the file is wrong.</p>\n<p><b>Real "
        "detail.</b> In each frequency band, what is the same between the copies is the scene; what only one\n"
        "copy has is noise, blocks, snow or a logo. With 3 or more sources, the \"three-cornered hat\" separates "
        "each one's signal and\nnoise; with 2, only the shared detail can be verified. The useful resolution is "
        "where the confirmed signal falls below the\nnoise, in TV lines per picture height (DVD ≈ 500, VHS ≈ "
        "240).</p>\n<p><b>Upscaling.</b> An upscaled picture has a \"cliff\" in the spectrum: the energy drops "
        "suddenly and stays at a floor.\nBlocks from an earlier compression that appear off the 8×8 grid also "
        "give away a copy of a copy.</p>\n<p><b>Nothing was re-encoded.</b> The analysis only reads frames; "
        "exporting is a copy of sectors (DVD), of packets (the\nEternalCut engine) or of bytes aligned to the GOP "
        "(VOB/MPG), always verified.</p></div>",
    "<footer>EternalQuality %s · família EternalTools · %s</footer>":
        "<footer>EternalQuality %s · EternalTools family · %s</footer>",
    "Não consegui guardar o idioma: %s":
        "Could not save the language: %s",
    # partes de frase que o programa procura ou monta
    "medindo":
        "measuring",
    "a IA local":
        "the local AI",
    "IA":
        "AI",
    "etiqueta":
        "tag",
    "diferente":
        "different",
    "nenhum":
        "none",
    "leve":
        "light",
    "moderado":
        "moderate",
    "forte":
        "strong",
    "desconhecido":
        "unknown",
    "fiel":
        "faithful",
    "alterada":
        "altered",
    "cortado":
        "cropped",
    "errado":
        "wrong",
    "boa":
        "good",
    "regular":
        "fair",
    "ruim":
        "poor",
    "alta":
        "high",
    "média":
        "medium",
    "baixa":
        "low",
    "análise":
        "review",
    "fórum":
        "forum",
    "comparação de capturas":
        "capture comparison",
    "base de dados":
        "database",
    "loja":
        "store",
}
