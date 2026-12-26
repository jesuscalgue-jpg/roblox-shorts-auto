"""
unir_clips.py
Une los clips 3D renderizados en output/ (escena_1.mp4 .. escena_N.mp4) en output/short_final.mp4
a resolución 1080x1920, quemando los subtítulos sincronizados con la voz (estilo YouTube Shorts:
fuente grande blanca con borde negro grueso en el tercio inferior) y mezclando al fotograma la
pista de voz de cada escena (output/voz_escena_1.mp3 .. voz_escena_N.mp3) junto con
assets/musica_fondo.mp3 en bucle presente y claro (volume=0.18 con nivelación y ducking suave,
~ -16 dB a -14 dB respecto a la voz) en AAC 192k.

Ejecución:
    python unir_clips.py
    python unir_clips.py --guion guion.json --salida short_final.mp4
"""

import argparse
import glob
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from assets.multimedia import encontrar_binario_multimedia
from assets.miniatura import generar_miniatura
from assets.sfx import evento_escena

# Recorta el silencio inicial (0.65 s) y la cola final (4 s), nivela la pista base (~ -18.5 LUFS,
# equivalente a la referencia de la voz TTS) y la repite sin cortes.
BUCLE_MUSICA = (
    "atrim=start=0.65,areverse,atrim=start=4,areverse,asetpts=N/SR/TB,"
    "acompressor=threshold=-22dB:ratio=2.5:attack=10:release=150:makeup=9.5dB,"
    "aloop=loop=-1:size=2147483647"
)
DUCKING_MUSICA = "sidechaincompress=threshold=0.09:ratio=2.4:attack=15:release=240:makeup=1"

VOLUMEN_MUSICA_DEFECTO = 0.18
VOLUMEN_VOZ_DEFECTO = 1.0
NOMBRE_SALIDA_DEFECTO = "short_final.mp4"

ANCHO_FINAL = 1080
ALTO_FINAL = 1920
FPS_FINAL_CI = 30

# Estilo ASS para YouTube Shorts (1080x1920):
# Fuente grande blanca en negrita, borde negro grueso, centrada en el tercio inferior
# (por encima de la interfaz inferior de título/descripción de YouTube Shorts).
ASS_CABECERA_SHORTS = f"""[Script Info]
Title: Subtitulos Roblox Short
ScriptType: v4.00+
PlayResX: {ANCHO_FINAL}
PlayResY: {ALTO_FINAL}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Shorts,Arial,80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7.5,3,2,85,85,400,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

_PATRON_TIEMPO_SRT = re.compile(
    r"(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})\s*-->\s*(\d{1,2}):(\d{2}):(\d{2})[,.](\d{1,3})"
)


def encontrar_ffmpeg():
    return encontrar_binario_multimedia("ffmpeg")


def verificar_soporte_subtitulos_ffmpeg(ffmpeg_bin):
    """Comprueba que el binario de FFmpeg tenga compilado libass y el filtro 'subtitles'."""
    if not ffmpeg_bin:
        return False
    res = subprocess.run(
        [ffmpeg_bin, "-hide_banner", "-filters"],
        capture_output=True,
        text=True,
    )
    salida = (res.stdout or "") + "\n" + (res.stderr or "")
    return bool(re.search(r"\bsubtitles\b", salida))


def escapar_ruta_filtro_ffmpeg(ruta):
    """
    Escapa una ruta de archivo de subtítulos para que sea 100 % compatible con el
    parser de filtros de FFmpeg (subtitles=filename='...') tanto en Windows
    (letras de unidad C:, barras invertidas, espacios en OneDrive) como en Ubuntu.
    """
    ruta_posix = os.path.abspath(ruta).replace("\\", "/")
    ruta_escapada = (
        ruta_posix
        .replace("\\", "\\\\")
        .replace(":", "\\:")
        .replace("[", r"\[")
        .replace("]", r"\]")
        .replace(",", r"\,")
        .replace(";", r"\;")
        .replace("'", r"'\\\''")
    )
    return ruta_escapada


def formatear_tiempo_srt(segundos):
    total_ms = int(round(max(0.0, float(segundos)) * 1000))
    total_s, ms = divmod(total_ms, 1000)
    minutos, seg = divmod(total_s, 60)
    horas, minutos = divmod(minutos, 60)
    return f"{horas:02d}:{minutos:02d}:{seg:02d},{ms:03d}"


def formatear_tiempo_ass(segundos):
    total_cs = int(round(max(0.0, float(segundos)) * 100))
    total_s, cs = divmod(total_cs, 100)
    minutos, seg = divmod(total_s, 60)
    horas, minutos = divmod(minutos, 60)
    return f"{horas}:{minutos:02d}:{seg:02d}.{cs:02d}"


def escapar_texto_ass(texto):
    limpio = str(texto).replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}")
    return limpio.replace("\n", r"\N")


def renderizar_srt(bloques):
    lineas = []
    for idx, b in enumerate(bloques, start=1):
        ini = float(b["inicio"])
        fin = max(ini + 0.05, float(b["fin"]))
        texto = str(b["texto"]).strip()
        if not texto:
            continue
        lineas.append(
            f"{idx}\n{formatear_tiempo_srt(ini)} --> {formatear_tiempo_srt(fin)}\n{texto}\n"
        )
    return "\n".join(lineas) + ("\n" if lineas else "")


def renderizar_ass_shorts(bloques):
    eventos = []
    for b in bloques:
        ini = float(b["inicio"])
        fin = max(ini + 0.05, float(b["fin"]))
        texto = escapar_texto_ass(str(b["texto"]).strip())
        if not texto:
            continue
        eventos.append(
            f"Dialogue: 0,{formatear_tiempo_ass(ini)},{formatear_tiempo_ass(fin)},Shorts,,0,0,0,,{texto}"
        )
    return ASS_CABECERA_SHORTS + "\n".join(eventos) + ("\n" if eventos else "")


def parsear_archivo_srt(ruta_srt):
    """Lee un archivo .srt y devuelve una lista de bloques [{'inicio', 'fin', 'texto'}]."""
    if not os.path.exists(ruta_srt):
        return []
    try:
        contenido = open(ruta_srt, "r", encoding="utf-8-sig").read()
    except Exception:
        return []

    bloques = []
    for trozo in re.split(r"\r?\n\s*\r?\n", contenido.strip()):
        lineas = [ln.strip() for ln in trozo.splitlines() if ln.strip()]
        if len(lineas) < 2:
            continue
        idx_tiempo = 0 if "-->" in lineas[0] else 1
        if idx_tiempo >= len(lineas):
            continue
        m = _PATRON_TIEMPO_SRT.search(lineas[idx_tiempo])
        if not m:
            continue
        h1, m1, s1, ms1, h2, m2, s2, ms2 = m.groups()
        ini = int(h1) * 3600 + int(m1) * 60 + int(s1) + int(ms1.ljust(3, "0")) / 1000.0
        fin = int(h2) * 3600 + int(m2) * 60 + int(s2) + int(ms2.ljust(3, "0")) / 1000.0
        texto = "\n".join(lineas[idx_tiempo + 1 :]).strip()
        if texto and fin > ini:
            bloques.append({"inicio": ini, "fin": fin, "texto": texto})
    return bloques


def preparar_subtitulos_quemados(
    dir_proyecto,
    output_dir,
    clips_relativos,
    duraciones_clips,
    escenas_guion,
    ruta_subtitulos_arg=None,
    desactivar_subtitulos=False,
    efectos=None,
):
    """
    Prepara el archivo .ass final en 1080x1920 alineado al milisegundo con la
    duración real de cada clip renderizado (evitando cualquier deriva entre local a 24 fps
    y GitHub Actions a 15 fps). Devuelve la ruta al .ass listo para quemar, o None.
    """
    if desactivar_subtitulos:
        return None

    # 1. Ruta explícita indicada por CLI (--subtitulos)
    if ruta_subtitulos_arg:
        ruta_custom = (
            ruta_subtitulos_arg
            if os.path.isabs(ruta_subtitulos_arg)
            else os.path.join(dir_proyecto, ruta_subtitulos_arg)
        )
        if not os.path.exists(ruta_custom):
            raise FileNotFoundError(f"No existe el archivo de subtítulos indicado: {ruta_custom}")
        if ruta_custom.lower().endswith(".ass"):
            return ruta_custom
        bloques_srt = parsear_archivo_srt(ruta_custom)
        if not bloques_srt:
            return None
        ruta_ass_conv = os.path.join(output_dir, "subtitulos.ass")
        with open(ruta_ass_conv, "w", encoding="utf-8") as f:
            f.write(renderizar_ass_shorts(bloques_srt))
        return ruta_ass_conv

    # 2. Reconstrucción exacta escena por escena según las duraciones reales de los MP4
    bloques_alineados = []
    offset_escena = 0.0

    for idx, (clip_rel, dur_clip) in enumerate(zip(clips_relativos, duraciones_clips), start=1):
        bloques_escena = []
        esc = {}
        if escenas_guion and idx - 1 < len(escenas_guion):
            esc = escenas_guion[idx - 1]
            if isinstance(esc, dict) and isinstance(esc.get("subtitulos"), list):
                bloques_escena = esc["subtitulos"]

        if not bloques_escena:
            m = re.search(r"escena_(\d+)\.mp4$", clip_rel)
            num_esc = int(m.group(1)) if m else idx
            ruta_srt_esc = os.path.join(output_dir, f"voz_escena_{num_esc}.srt")
            bloques_escena = parsear_archivo_srt(ruta_srt_esc)

        for b in bloques_escena:
            try:
                ini_rel = max(0.0, float(b["inicio"]))
                fin_rel = float(b["fin"])
                texto = str(b["texto"]).strip()
            except (KeyError, TypeError, ValueError):
                continue
            # Las marcas de voces ya incluyen la pausa calculada al sintetizar.
            # Si el archivo cambió o falta en montaje, ajustar solo la diferencia.
            if efectos is not None and isinstance(esc, dict):
                evento = efectos[idx - 1]
                pausa_anterior = esc.get("pausa_sfx", 0.0)
                inicio = esc.get("inicio_sfx", 0.0)
                if ini_rel >= inicio + pausa_anterior - 0.001:
                    ajuste = (evento.pausa if evento else 0.0) - pausa_anterior
                    ini_rel += ajuste
                    fin_rel += ajuste
            if not texto or ini_rel >= dur_clip:
                continue
            ini_abs = offset_escena + ini_rel
            fin_abs = min(
                offset_escena + max(0.05, dur_clip - 0.01),
                offset_escena + max(ini_rel + 0.08, fin_rel),
            )
            if fin_abs > ini_abs:
                bloques_alineados.append(
                    {
                        "inicio": round(ini_abs, 3),
                        "fin": round(fin_abs, 3),
                        "texto": texto,
                    }
                )

        offset_escena += dur_clip

    ruta_srt_global = os.path.join(output_dir, "subtitulos.srt")
    ruta_ass_global = os.path.join(output_dir, "subtitulos.ass")

    if bloques_alineados:
        with open(ruta_srt_global, "w", encoding="utf-8") as f:
            f.write(renderizar_srt(bloques_alineados))
        with open(ruta_ass_global, "w", encoding="utf-8") as f:
            f.write(renderizar_ass_shorts(bloques_alineados))
        return ruta_ass_global

    # 3. Respaldo: usar subtitulos.ass o subtitulos.srt globales si ya existen en output/
    if os.path.exists(ruta_ass_global) and os.path.getsize(ruta_ass_global) > 0:
        with open(ruta_ass_global, "r", encoding="utf-8-sig") as f:
            if "Dialogue:" in f.read():
                return ruta_ass_global

    if os.path.exists(ruta_srt_global) and os.path.getsize(ruta_srt_global) > 0:
        bloques_srt = parsear_archivo_srt(ruta_srt_global)
        if bloques_srt:
            with open(ruta_ass_global, "w", encoding="utf-8") as f:
                f.write(renderizar_ass_shorts(bloques_srt))
            return ruta_ass_global

    return None


def obtener_info_video(ffprobe_bin, ruta_clip):
    """Devuelve (ancho, alto, fps) del primer stream de vídeo, o None si no se puede leer."""
    if not ffprobe_bin:
        return None
    res = subprocess.run(
        [
            ffprobe_bin, "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate",
            "-of", "json", ruta_clip,
        ],
        capture_output=True,
        text=True,
    )
    try:
        st = json.loads(res.stdout or "{}")["streams"][0]
        num, den = str(st["r_frame_rate"]).split("/")
        return int(st["width"]), int(st["height"]), float(num) / max(1.0, float(den))
    except Exception:
        return None


def construir_args_video(info, en_ci, ruta_subtitulos=None):
    """
    Construye los argumentos de codificación y filtrado de vídeo a 1080x1920.
    - Si hay subtítulos (.ass/.srt), reescala primero a 1080x1920 (si hace falta),
      quema los subtítulos nítidos a resolución final con libass y exporta H.264 yuv420p.
    - Si no hay subtítulos y el clip local ya es 1080x1920, copia sin recodificar (-c:v copy).
    """
    exacto = info is not None and info[0] == ANCHO_FINAL and info[1] == ALTO_FINAL

    if not ruta_subtitulos and exacto and not en_ci:
        return ["-c:v", "copy"]

    filtros_v = []
    if not exacto or en_ci:
        filtros_v.append(f"scale={ANCHO_FINAL}:{ALTO_FINAL}:flags=lanczos,setsar=1")
    else:
        filtros_v.append("setsar=1")

    if ruta_subtitulos:
        ruta_esc = escapar_ruta_filtro_ffmpeg(ruta_subtitulos)
        filtros_v.append(f"subtitles=filename='{ruta_esc}':charenc=UTF-8")

    filtros_v.append("format=yuv420p")

    args = [
        "-vf", ",".join(filtros_v),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
    ]
    if en_ci or info is None or info[2] < 23.5:
        args += ["-r", str(FPS_FINAL_CI)]
    return args


def cargar_escenas_guion(dir_proyecto, ruta_guion_arg=None):
    """Carga la lista de escenas desde guion.json (o guion_prueba.json como respaldo)."""
    candidatos = []
    if ruta_guion_arg:
        candidatos.append(
            ruta_guion_arg
            if os.path.isabs(ruta_guion_arg)
            else os.path.join(dir_proyecto, ruta_guion_arg)
        )
    else:
        candidatos.append(os.path.join(dir_proyecto, "guion.json"))
        candidatos.append(os.path.join(dir_proyecto, "guion_prueba.json"))

    for ruta in candidatos:
        if os.path.exists(ruta):
            try:
                with open(ruta, "r", encoding="utf-8") as f:
                    datos = json.load(f)
                if isinstance(datos, list) and datos:
                    return datos, ruta
            except (OSError, ValueError):
                if ruta_guion_arg:
                    raise
    if ruta_guion_arg:
        raise ValueError(f"Guion ausente, vacío o inválido: {ruta_guion_arg}")
    return None, None


def detectar_clips_por_defecto(dir_proyecto, output_dir, ruta_guion_arg=None):
    """Obtiene la lista ordenada de clips a partir del guion JSON o de output/escena_*.mp4."""
    escenas, _ = cargar_escenas_guion(dir_proyecto, ruta_guion_arg)
    if escenas:
        return [f"escena_{i}.mp4" for i in range(1, len(escenas) + 1)], escenas

    candidatos = glob.glob(os.path.join(output_dir, "escena_*.mp4"))
    if candidatos:
        def clave_orden(ruta):
            m = re.search(r"escena_(\d+)\.mp4$", os.path.basename(ruta))
            return int(m.group(1)) if m else 999999

        ordenados = [os.path.basename(r) for r in sorted(candidatos, key=clave_orden)]
        return ordenados, None

    return ["escena_1.mp4", "escena_2.mp4"], None


def obtener_duracion_exacta_clip(ffprobe_bin, ruta_clip):
    """
    Calcula la duración exacta del clip MP4 a partir de nb_frames / r_frame_rate
    (con respaldo a format=duration) para que el audio y los subtítulos encajen sin deriva.
    """
    if ffprobe_bin:
        res = subprocess.run(
            [
                ffprobe_bin,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=nb_frames,r_frame_rate:format=duration",
                "-of",
                "json",
                ruta_clip,
            ],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            try:
                info = json.loads(res.stdout or "{}")
                streams = info.get("streams") or []
                if not streams:
                    raise ValueError("Sin vídeo")
                st = streams[0]
                nb_frames = int(st.get("nb_frames") or 0)
                rate_str = str(st.get("r_frame_rate") or "24/1")
                if "/" in rate_str:
                    num, den = rate_str.split("/", 1)
                    fps = float(num) / max(1.0, float(den))
                else:
                    fps = float(rate_str)
                if nb_frames > 0 and fps > 0:
                    return nb_frames / fps
                dur_fmt = float((info.get("format") or {}).get("duration") or 0.0)
                if dur_fmt > 0:
                    return dur_fmt
            except Exception:
                pass

    raise RuntimeError(f"ffprobe no pudo validar la duración de {ruta_clip}")


def resolver_audios_por_escena(output_dir, clips_relativos, escenas_guion):
    """Devuelve para cada clip la ruta a su archivo de voz (o None si la escena es muda)."""
    rutas_voz = []
    hay_alguna_voz = False

    for idx, clip_rel in enumerate(clips_relativos, start=1):
        nombre_audio = None
        if escenas_guion and idx - 1 < len(escenas_guion):
            esc = escenas_guion[idx - 1]
            if isinstance(esc, dict) and esc.get("audio"):
                nombre_audio = str(esc["audio"]).strip()

        if not nombre_audio:
            m = re.search(r"escena_(\d+)\.mp4$", clip_rel)
            num_esc = int(m.group(1)) if m else idx
            nombre_audio = f"voz_escena_{num_esc}.mp3"

        ruta_audio = (
            nombre_audio
            if os.path.isabs(nombre_audio)
            else os.path.join(output_dir, nombre_audio)
        )
        if os.path.exists(ruta_audio) and os.path.getsize(ruta_audio) > 0:
            rutas_voz.append(ruta_audio)
            hay_alguna_voz = True
        else:
            rutas_voz.append(None)

    return rutas_voz, hay_alguna_voz


def unir_clips(
    clips_relativos=None,
    nombre_salida=NOMBRE_SALIDA_DEFECTO,
    volumen_musica=VOLUMEN_MUSICA_DEFECTO,
    ruta_guion=None,
    ruta_subtitulos=None,
    desactivar_subtitulos=False,
):
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.environ.get("SHORT_DIR") or os.path.join(dir_proyecto, "output")
    ruta_musica = os.path.join(dir_proyecto, "assets", "musica_fondo.mp3")

    escenas_guion = None
    if clips_relativos is None:
        clips_relativos, escenas_guion = detectar_clips_por_defecto(
            dir_proyecto,
            output_dir,
            ruta_guion_arg=ruta_guion,
        )
    else:
        escenas_guion, _ = cargar_escenas_guion(dir_proyecto, ruta_guion_arg=ruta_guion)
        if escenas_guion:
            por_clip = {f"escena_{i}.mp4": esc for i, esc in enumerate(escenas_guion, 1)}
            escenas_guion = [por_clip.get(os.path.basename(clip), {}) for clip in clips_relativos]

    ffmpeg_bin = encontrar_ffmpeg()
    ffprobe_bin = encontrar_binario_multimedia("ffprobe")
    if not ffmpeg_bin:
        print(
            "[ERROR] No se encontró 'ffmpeg' en el PATH del sistema.",
            file=sys.stderr,
        )
        sys.exit(1)

    faltantes = [
        os.path.join(output_dir, clip)
        for clip in clips_relativos
        if not os.path.exists(os.path.join(output_dir, clip))
    ]
    if faltantes:
        print("[ERROR] Faltan los siguientes clips antes de unir:", file=sys.stderr)
        for ruta in faltantes:
            print(f"  - {ruta}", file=sys.stderr)
        sys.exit(1)

    os.makedirs(output_dir, exist_ok=True)
    ruta_lista = os.path.join(output_dir, "_concat_lista.txt")
    ruta_salida = (
        nombre_salida
        if os.path.isabs(nombre_salida)
        else os.path.join(output_dir, nombre_salida)
    )

    duraciones_clips = [
        obtener_duracion_exacta_clip(ffprobe_bin, os.path.join(output_dir, clip))
        for clip in clips_relativos
    ]
    duracion_total = sum(duraciones_clips)
    rutas_voz, hay_voces = resolver_audios_por_escena(output_dir, clips_relativos, escenas_guion)
    efectos = [evento_escena(esc) for esc in escenas_guion] if escenas_guion else [None] * len(rutas_voz)
    if os.environ.get("SHORT_DIR"):
        for i, (escena, voz) in enumerate(zip(escenas_guion, rutas_voz), 1):
            if duraciones_clips[i - 1] + 0.1 < float(escena["duracion"]):
                raise RuntimeError(f"Clip incompleto en la escena {i}")
            if escena.get("texto") and (not voz or escena.get("audio") != f"voz_escena_{i}.mp3"):
                raise RuntimeError(f"Falta la voz nueva de la escena {i}")
    existe_musica = os.path.exists(ruta_musica)
    en_ci = os.environ.get("GITHUB_ACTIONS") == "true"

    ruta_ass_quemar = preparar_subtitulos_quemados(
        dir_proyecto=dir_proyecto,
        output_dir=output_dir,
        clips_relativos=clips_relativos,
        duraciones_clips=duraciones_clips,
        escenas_guion=escenas_guion,
        ruta_subtitulos_arg=ruta_subtitulos,
        desactivar_subtitulos=desactivar_subtitulos,
        efectos=efectos,
    )

    if ruta_ass_quemar:
        if not verificar_soporte_subtitulos_ffmpeg(ffmpeg_bin):
            print(
                "[ERROR] Esta compilación de FFmpeg no incluye soporte para 'libass' / filtro 'subtitles'. "
                "Instala un build completo de FFmpeg con libass.",
                file=sys.stderr,
            )
            sys.exit(1)
        print(f"[SUBS] Subtítulos ASS listos para quemar en 1080x1920: {ruta_ass_quemar}")
    elif hay_voces and not desactivar_subtitulos:
        print(
            "[WARN] Hay pistas de voz pero no se encontraron subtítulos (.srt/.ass ni metadatos en guion.json).",
            file=sys.stderr,
        )

    info_video = obtener_info_video(ffprobe_bin, os.path.join(output_dir, clips_relativos[0]))
    args_video = construir_args_video(info_video, en_ci, ruta_subtitulos=ruta_ass_quemar)
    print(f"[VIDEO] clip={info_video} ci={en_ci} subs={bool(ruta_ass_quemar)} -> {' '.join(args_video)}")

    try:
        with open(ruta_lista, "w", encoding="utf-8") as f:
            for clip in clips_relativos:
                f.write(f"file '{clip}'\n")

        if hay_voces or any(efectos):
            comando = [
                ffmpeg_bin,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                ruta_lista,
            ]

            filtros = []
            etiquetas_escenas = []
            siguiente_input_idx = 1

            for idx_esc, (ruta_voz, dur_clip) in enumerate(zip(rutas_voz, duraciones_clips), start=1):
                etiqueta = f"[va{idx_esc}]"
                evento = efectos[idx_esc - 1]
                if ruta_voz is not None:
                    comando.extend(["-i", ruta_voz])
                    voz = (f"[{siguiente_input_idx}:a]aresample=44100,"
                           "aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=N/SR/TB,apad")
                    if evento and evento.pausa:
                        muestras = round(evento.pausa * 44100)
                        corte = round(evento.inicio * 44100)
                        if corte:
                            filtros.extend([
                                f"{voz},asplit=2[pre{idx_esc}][post{idx_esc}]",
                                f"[pre{idx_esc}]atrim=end_sample={corte},apad=pad_len={muestras}[antes{idx_esc}]",
                                f"[post{idx_esc}]atrim=start_sample={corte},asetpts=N/SR/TB[despues{idx_esc}]",
                            ])
                            voz = f"[antes{idx_esc}][despues{idx_esc}]concat=n=2:v=0:a=1"
                        else:
                            voz += f",adelay={muestras}S:all=1"
                    filtros.append(f"{voz},atrim=duration={dur_clip:.6f}{etiqueta}")
                    siguiente_input_idx += 1
                else:
                    filtros.append(
                        f"anullsrc=r=44100:cl=stereo,"
                        f"atrim=0:{dur_clip:.6f},asetpts=PTS-STARTPTS{etiqueta}"
                    )
                if evento:
                    comando.extend(["-i", str(evento.ruta)])
                    mezcla = f"[escena_sfx{idx_esc}]"
                    volumen = 0.28 if evento.modo == "fondo" else 0.85
                    filtros.append(
                        f"[{siguiente_input_idx}:a]aresample=44100,volume={volumen},"
                        f"adelay={round(evento.inicio * 44100)}S:all=1[fx{idx_esc}]"
                    )
                    filtros.append(
                        f"{etiqueta}[fx{idx_esc}]amix=inputs=2:duration=first:normalize=0{mezcla}"
                    )
                    siguiente_input_idx += 1
                    etiqueta = mezcla
                etiquetas_escenas.append(etiqueta)

            entradas_concat = "".join(etiquetas_escenas)
            filtros.append(
                f"{entradas_concat}concat=n={len(etiquetas_escenas)}:v=0:a=1,"
                f"volume={VOLUMEN_VOZ_DEFECTO}[voz_total]"
            )

            if existe_musica:
                comando.extend(["-i", ruta_musica])
                idx_musica = siguiente_input_idx
                filtros.append("[voz_total]asplit=2[voz_mix][voz_sc]")
                filtros.append(
                    f"[{idx_musica}:a]{BUCLE_MUSICA},aresample=44100,"
                    f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
                    f"volume={volumen_musica},atrim=0:{duracion_total:.6f},"
                    f"asetpts=PTS-STARTPTS[musica_base]"
                )
                filtros.append(f"[musica_base][voz_sc]{DUCKING_MUSICA}[musica]")
                filtros.append(
                    "[voz_mix][musica]amix=inputs=2:duration=first:"
                    "dropout_transition=0:normalize=0,"
                    "alimiter=limit=0.97:attack=5:release=50[aout]"
                )
                desc_audio = (
                    f"voz sincronizada ({sum(1 for r in rutas_voz if r)} escenas) + "
                    f"música con ducking (volume={volumen_musica})"
                )
            else:
                print(
                    f"[WARN] No se encontró {ruta_musica}; mezclando únicamente la voz en off.",
                    file=sys.stderr,
                )
                filtros.append("[voz_total]anull[aout]")
                desc_audio = f"voz sincronizada ({sum(1 for r in rutas_voz if r)} escenas, sin música)"

            comando.extend(
                [
                    "-filter_complex",
                    ";".join(filtros),
                    "-map",
                    "0:v:0",
                    "-map",
                    "[aout]",
                    *args_video,
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    "-movflags",
                    "+faststart",
                    "-shortest",
                    ruta_salida,
                ]
            )
            desc_subs = " + subtítulos quemados" if ruta_ass_quemar else ""
            print(
                f"[FFMPEG] Uniendo {len(clips_relativos)} clips ({duracion_total:.2f}s) + "
                f"{desc_audio}{desc_subs} -> {ruta_salida}"
            )

        elif existe_musica:
            comando = [
                ffmpeg_bin,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                ruta_lista,
                "-i",
                ruta_musica,
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                *args_video,
                "-af",
                f"{BUCLE_MUSICA},volume={volumen_musica},atrim=duration={duracion_total:.6f}",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                "-shortest",
                ruta_salida,
            ]
            print(
                f"[FFMPEG] Uniendo {', '.join(clips_relativos)} + música en bucle "
                f"(volume={volumen_musica}, AAC 192k) -> {ruta_salida}"
            )
        else:
            print(
                f"[WARN] No se encontró {ruta_musica} ni pistas de voz; uniendo vídeo sin audio.",
                file=sys.stderr,
            )
            comando = [
                ffmpeg_bin,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                ruta_lista,
                *args_video,
                "-movflags",
                "+faststart",
                ruta_salida,
            ]
            print(f"[FFMPEG] Uniendo {', '.join(clips_relativos)} -> {ruta_salida}")

        if os.environ.get("SHORT_DIR") and os.path.exists(ruta_salida):
            raise FileExistsError(f"Ya existe el montaje de este intento: {ruta_salida}")
        subprocess.run(comando, check=True)
        duracion_final = obtener_duracion_exacta_clip(ffprobe_bin, ruta_salida)
        if abs(duracion_final - duracion_total) > 0.5:
            raise RuntimeError(f"Duración inesperada: {duracion_final} frente a {duracion_total}")
        if os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("SHORT_DIR"):
            from control_short import registrar_montaje
            registrar_montaje(Path(ruta_salida), Path(dir_proyecto) / "historial_temas.json")
        print(f"[OK] Short final generado en: {ruta_salida}")
        ruta_metadata = (Path(dir_proyecto) / (ruta_guion or "guion.json")).with_name("metadata.json")
        metadata = json.loads(ruta_metadata.read_text(encoding="utf-8")) if ruta_metadata.exists() else {}
        generar_miniatura(
            ffmpeg_bin, [Path(output_dir) / clip for clip in clips_relativos],
            duraciones_clips, escenas_guion, metadata, Path(ruta_salida).with_name("miniatura.jpg"),
        )
    finally:
        if os.path.exists(ruta_lista):
            os.remove(ruta_lista)


def main():
    parser = argparse.ArgumentParser(
        description="Concatena los clips 3D, quema subtítulos Shorts y sincroniza voz + música de fondo."
    )
    parser.add_argument(
        "clips",
        nargs="*",
        help="Lista opcional de clips relativos dentro de output/ (por defecto usa guion.json).",
    )
    parser.add_argument(
        "--guion",
        default=None,
        help="Ruta opcional al archivo JSON del guion (por defecto: guion.json).",
    )
    parser.add_argument(
        "--salida",
        default=NOMBRE_SALIDA_DEFECTO,
        help=f"Nombre del archivo MP4 final en output/ (por defecto: {NOMBRE_SALIDA_DEFECTO}).",
    )
    parser.add_argument(
        "--volumen-musica",
        type=float,
        default=VOLUMEN_MUSICA_DEFECTO,
        help=f"Volumen de assets/musica_fondo.mp3 (por defecto: {VOLUMEN_MUSICA_DEFECTO}).",
    )
    parser.add_argument(
        "--subtitulos",
        default=None,
        help="Ruta opcional a un archivo .ass o .srt personalizado para quemar en el vídeo.",
    )
    parser.add_argument(
        "--sin-subtitulos",
        action="store_true",
        help="Desactiva el quemado de subtítulos en el vídeo final.",
    )
    args = parser.parse_args()

    clips_cli = args.clips if args.clips else None
    unir_clips(
        clips_relativos=clips_cli,
        nombre_salida=args.salida,
        volumen_musica=args.volumen_musica,
        ruta_guion=args.guion,
        ruta_subtitulos=args.subtitulos,
        desactivar_subtitulos=args.sin_subtitulos,
    )


if __name__ == "__main__":
    main()
