"""
generar_voces.py
Genera los audios de narración y diálogo de cada escena de guion.json usando
exclusivamente edge-tts como motor principal, con voces neuronales en español
distintas para narrador (es-MX-JorgeNeural) y personajes (es-ES-AlvaroNeural),
configurables por variables de entorno.

Guarda cada audio en MP3 en output/voz_escena_N.mp3, mide la duración real con
ffprobe, genera subtítulos (.srt y .ass) sincronizados a partir de los eventos
WordBoundary de edge-tts y actualiza "duracion" (cuantizado a múltiplos exactos
de 1/24 s para Blender a 24 FPS), "audio", "voz_usada" y "subtitulos" en
guion.json.

Ejecución:
    python generar_voces.py --guion guion.json
"""

import argparse
import asyncio
import inspect
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

import edge_tts
from assets.multimedia import encontrar_binario_multimedia
from assets.eventos_visuales import guardar_marcas
from assets.sfx import evento_escena, inicio_tras_frase

# =====================================================================
# CONFIGURACIÓN DE EDGE-TTS Y SUBTÍTULOS
# =====================================================================
VOZ_TTS = os.environ.get("EDGE_TTS_VOICE", "es-MX-JorgeNeural").strip()
EDGE_TTS_VOICE_NARRADOR = os.environ.get("EDGE_TTS_VOICE_NARRADOR", VOZ_TTS).strip()
EDGE_TTS_VOICE_PERSONAJE = os.environ.get(
    "EDGE_TTS_VOICE_PERSONAJE", "es-ES-AlvaroNeural"
).strip()
VELOCIDAD_TTS = os.environ.get("EDGE_TTS_RATE", "+12%").strip()
TONO_TTS = os.environ.get("EDGE_TTS_PITCH", "+35Hz").strip()
VELOCIDAD_TTS_PERSONAJE = os.environ.get("EDGE_TTS_RATE_PERSONAJE", VELOCIDAD_TTS).strip()
TONO_TTS_PERSONAJE = os.environ.get("EDGE_TTS_PITCH_PERSONAJE", TONO_TTS).strip()

FPS_BLENDER = 24
PAUSA_EXTRA_ESCENA_SEG = 0.08
DURACION_MINIMA_ESCENA_SEG = 1.0
MAX_REINTENTOS_TTS = 3

# Agrupación de palabras para subtítulos dinámicos tipo YouTube Shorts
MAX_PALABRAS_BLOQUE = 4
MAX_CARACTERES_BLOQUE = 24
PAUSA_CORTE_BLOQUE_SEG = 0.30

# Resolución y estilo ASS para YouTube Shorts (1080x1920, tercio inferior)
ASS_PLAY_RES_X = 1080
ASS_PLAY_RES_Y = 1920
ASS_CABECERA = f"""[Script Info]
Title: Subtitulos Roblox Short
ScriptType: v4.00+
PlayResX: {ASS_PLAY_RES_X}
PlayResY: {ASS_PLAY_RES_Y}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Shorts,Arial,80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7.5,3,2,85,85,400,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

_ACEPTA_BOUNDARY = "boundary" in inspect.signature(edge_tts.Communicate.__init__).parameters


def limpiar_texto_tts(texto: str) -> str:
    texto = re.sub(r"\[[^\]]*\]", "", texto)
    texto = re.sub(r"\([^)]*\)", "", texto)
    texto = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", texto)
    texto = texto.replace("*", "").replace('"', "").replace("“", "").replace("”", "")
    return " ".join(texto.split()).strip()


def obtener_tipo_voz_escena(escena: dict) -> str:
    """Devuelve 'personaje' o 'narrador' según el campo tipo_voz (o hablante)."""
    tipo = str(escena.get("tipo_voz") or "").strip().lower()
    if tipo in ("personaje", "dialogo", "diálogo", "character"):
        return "personaje"
    if tipo in ("narrador", "narracion", "narración", "narrator"):
        return "narrador"
    hablante = str(escena.get("hablante") or "").strip().lower()
    if hablante and hablante not in ("narrador", "none", "null"):
        return "personaje"
    return "narrador"


def obtener_config_voz_edge(tipo_voz: str) -> tuple[str, str, str]:
    """Devuelve (voz, rate, pitch) de edge-tts según el rol de la escena."""
    if tipo_voz == "personaje":
        return EDGE_TTS_VOICE_PERSONAJE, VELOCIDAD_TTS_PERSONAJE, TONO_TTS_PERSONAJE
    return EDGE_TTS_VOICE_NARRADOR, VELOCIDAD_TTS, TONO_TTS


def _normalizar_token_comparacion(token: str) -> str:
    """Elimina signos de puntuación para emparejar palabras de WordBoundary con el texto original."""
    return re.sub(r"[^\wáéíóúüñÁÉÍÓÚÜÑ]", "", token, flags=re.UNICODE).lower()


def _alinear_puntuacion_original(texto_original: str, eventos_palabra: list[dict]) -> list[dict]:
    """
    Recupera signos de puntuación del texto original (¡!, ¿?, comas, puntos)
    cuando los tokens de WordBoundary coinciden con las palabras del guion.
    """
    if not eventos_palabra:
        return []

    tokens_orig = [t for t in texto_original.split() if t.strip()]
    if not tokens_orig:
        return eventos_palabra

    norm_orig = [_normalizar_token_comparacion(t) for t in tokens_orig]
    norm_ev = [_normalizar_token_comparacion(ev["texto"]) for ev in eventos_palabra]

    if len(tokens_orig) == len(eventos_palabra) and norm_orig == norm_ev:
        return [
            {**ev, "texto": tok}
            for ev, tok in zip(eventos_palabra, tokens_orig)
        ]

    # Alineación tolerante con ventana corta por si algún signo quedó separado
    resultado: list[dict] = []
    cursor_orig = 0
    total_orig = len(tokens_orig)
    for ev, n_ev in zip(eventos_palabra, norm_ev):
        reemplazo = ev["texto"]
        if n_ev:
            for j in range(cursor_orig, min(total_orig, cursor_orig + 3)):
                if norm_orig[j] == n_ev:
                    reemplazo = tokens_orig[j]
                    cursor_orig = j + 1
                    break
        resultado.append({**ev, "texto": reemplazo})
    return resultado


def construir_bloques_subtitulos_escena(
    texto_escena: str,
    eventos_palabra: list[dict],
    duracion_voz: float,
) -> list[dict]:
    """
    Convierte eventos WordBoundary (o texto de respaldo si el servicio no emitió marcas)
    en bloques cortos y legibles de 2 a 4 palabras sincronizados con el audio real.
    """
    palabras = _alinear_puntuacion_original(texto_escena, eventos_palabra)

    # Respaldo proporcional si edge-tts devolvió SentenceBoundary único largo o lista vacía
    if not palabras or (
        len(palabras) == 1
        and len(palabras[0]["texto"].split()) > MAX_PALABRAS_BLOQUE
    ):
        tokens = [t for t in texto_escena.split() if t.strip()]
        if not tokens:
            return []
        t_ini_base = palabras[0]["inicio"] if palabras else 0.0
        t_fin_base = palabras[0]["fin"] if palabras else max(0.2, duracion_voz)
        span = max(0.2, min(duracion_voz, t_fin_base) - t_ini_base)
        pesos = [max(1, len(t)) for t in tokens]
        peso_total = float(sum(pesos))
        acum = t_ini_base
        palabras = []
        for tok, peso in zip(tokens, pesos):
            dur_w = span * (peso / peso_total)
            palabras.append(
                {
                    "inicio": acum,
                    "fin": acum + dur_w,
                    "texto": tok,
                }
            )
            acum += dur_w

    grupos: list[list[dict]] = []
    actual: list[dict] = []
    chars_actual = 0

    for item in palabras:
        palabra = str(item["texto"]).strip()
        if not palabra:
            continue

        if not actual:
            actual = [item]
            chars_actual = len(palabra)
            continue

        prev = actual[-1]
        prev_txt = str(prev["texto"]).strip()
        pausa = float(item["inicio"]) - float(prev["fin"])
        corte_fuerte = prev_txt.endswith((".", "!", "?", ":", ";"))
        corte_coma = prev_txt.endswith(",") and len(actual) >= 2
        excede_tam = (
            len(actual) >= MAX_PALABRAS_BLOQUE
            or (chars_actual + 1 + len(palabra)) > MAX_CARACTERES_BLOQUE
        )

        if corte_fuerte or corte_coma or excede_tam or pausa >= PAUSA_CORTE_BLOQUE_SEG:
            grupos.append(actual)
            actual = [item]
            chars_actual = len(palabra)
        else:
            actual.append(item)
            chars_actual += 1 + len(palabra)

    if actual:
        grupos.append(actual)

    # Evitar que una palabra final muy corta (p. ej. "no!") quede huérfana un instante
    if len(grupos) >= 2 and len(grupos[-1]) == 1:
        ultima_palabra = str(grupos[-1][0]["texto"]).strip()
        texto_prev = " ".join(str(x["texto"]).strip() for x in grupos[-2])
        pausa_final = float(grupos[-1][0]["inicio"]) - float(grupos[-2][-1]["fin"])
        if (
            len(ultima_palabra) <= 5
            and len(grupos[-2]) <= MAX_PALABRAS_BLOQUE
            and (len(texto_prev) + 1 + len(ultima_palabra)) <= (MAX_CARACTERES_BLOQUE + 4)
            and pausa_final < PAUSA_CORTE_BLOQUE_SEG
            and not texto_prev.endswith((".", "!", "?", ":", ";"))
        ):
            grupos[-2].extend(grupos[-1])
            grupos.pop()

    limite_escena = max(0.15, duracion_voz + 0.05)
    bloques: list[dict] = []
    for grupo in grupos:
        inicio = max(0.0, float(grupo[0]["inicio"]))
        fin = min(limite_escena, max(inicio + 0.12, float(grupo[-1]["fin"])))
        texto_bloque = " ".join(str(x["texto"]).strip() for x in grupo if str(x["texto"]).strip())
        if texto_bloque and fin > inicio:
            bloques.append(
                {
                    "inicio": round(inicio, 3),
                    "fin": round(fin, 3),
                    "texto": texto_bloque,
                }
            )

    # Suavizar micro-huecos entre bloques seguidos para evitar parpadeos visuales
    for i in range(len(bloques) - 1):
        brecha = bloques[i + 1]["inicio"] - bloques[i]["fin"]
        if 0.0 < brecha <= 0.18:
            bloques[i]["fin"] = round(max(bloques[i]["inicio"] + 0.10, bloques[i + 1]["inicio"] - 0.015), 3)

    if bloques:
        bloques[-1]["fin"] = round(
            min(limite_escena, max(bloques[-1]["inicio"] + 0.15, bloques[-1]["fin"] + 0.04)),
            3,
        )

    return bloques


def formatear_tiempo_srt(segundos: float) -> str:
    total_ms = int(round(max(0.0, segundos) * 1000))
    total_s, ms = divmod(total_ms, 1000)
    minutos, seg = divmod(total_s, 60)
    horas, minutos = divmod(minutos, 60)
    return f"{horas:02d}:{minutos:02d}:{seg:02d},{ms:03d}"


def formatear_tiempo_ass(segundos: float) -> str:
    total_cs = int(round(max(0.0, segundos) * 100))
    total_s, cs = divmod(total_cs, 100)
    minutos, seg = divmod(total_s, 60)
    horas, minutos = divmod(minutos, 60)
    return f"{horas}:{minutos:02d}:{seg:02d}.{cs:02d}"


def escapar_texto_ass(texto: str) -> str:
    limpio = texto.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}")
    return limpio.replace("\n", r"\N")


def renderizar_srt(bloques: list[dict]) -> str:
    lineas: list[str] = []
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


def renderizar_ass(bloques: list[dict]) -> str:
    eventos: list[str] = []
    for b in bloques:
        ini = float(b["inicio"])
        fin = max(ini + 0.05, float(b["fin"]))
        texto = escapar_texto_ass(str(b["texto"]).strip())
        if not texto:
            continue
        eventos.append(
            f"Dialogue: 0,{formatear_tiempo_ass(ini)},{formatear_tiempo_ass(fin)},Shorts,,0,0,0,,{texto}"
        )
    return ASS_CABECERA + "\n".join(eventos) + ("\n" if eventos else "")


async def _sintetizar_escena_edge_async(
    texto: str,
    ruta_salida: Path,
    voz: str,
    rate: str = VELOCIDAD_TTS,
    pitch: str = TONO_TTS,
) -> list[dict]:
    """
    Sintetiza el audio MP3 de una escena con edge-tts (aplicando rate y pitch)
    y captura simultáneamente los eventos WordBoundary mediante SubMaker.
    """
    ultimo_error: Exception | None = None
    kwargs_extra = {"boundary": "WordBoundary"} if _ACEPTA_BOUNDARY else {}

    for intento in range(1, MAX_REINTENTOS_TTS + 1):
        try:
            comunicador = edge_tts.Communicate(
                text=texto,
                voice=voz,
                rate=rate,
                pitch=pitch,
                **kwargs_extra,
            )
            submaker = edge_tts.SubMaker()
            audio_buffer = bytearray()
            eventos_directos: list[dict] = []

            async for chunk in comunicador.stream():
                tipo = chunk.get("type")
                if tipo == "audio":
                    datos = chunk.get("data")
                    if datos:
                        audio_buffer.extend(datos)
                elif tipo in ("WordBoundary", "SentenceBoundary"):
                    if hasattr(submaker, "feed"):
                        submaker.feed(chunk)
                    elif hasattr(submaker, "create_sub"):
                        submaker.create_sub(
                            (chunk["offset"], chunk["duration"]),
                            chunk["text"],
                        )
                    inicio_s = float(chunk["offset"]) / 10_000_000.0
                    dur_s = float(chunk["duration"]) / 10_000_000.0
                    palabra = str(chunk.get("text") or "").strip()
                    if palabra:
                        eventos_directos.append(
                            {
                                "inicio": inicio_s,
                                "fin": inicio_s + max(0.02, dur_s),
                                "texto": palabra,
                            }
                        )

            if not audio_buffer:
                raise RuntimeError(f"El stream de audio para '{ruta_salida.name}' llegó vacío.")

            ruta_salida.write_bytes(bytes(audio_buffer))
            if ruta_salida.is_file() and ruta_salida.stat().st_size > 0:
                if getattr(submaker, "cues", None):
                    return [
                        {
                            "inicio": cue.start.total_seconds(),
                            "fin": max(
                                cue.start.total_seconds() + 0.02,
                                cue.end.total_seconds(),
                            ),
                            "texto": str(cue.content).strip(),
                        }
                        for cue in submaker.cues
                        if str(cue.content).strip()
                    ]
                return eventos_directos

            raise RuntimeError(f"El archivo generado '{ruta_salida.name}' quedó vacío.")
        except Exception as exc:
            ultimo_error = exc
            if intento < MAX_REINTENTOS_TTS:
                await asyncio.sleep(1.2 * intento)

    raise RuntimeError(
        f"No se pudo sintetizar '{ruta_salida.name}' con edge-tts tras {MAX_REINTENTOS_TTS} intentos: {ultimo_error}"
    )


def obtener_duracion_audio(ffprobe_bin: str, ruta_audio: Path) -> float:
    resultado = subprocess.run(
        [
            ffprobe_bin,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(ruta_audio),
        ],
        capture_output=True,
        text=True,
    )
    if resultado.returncode != 0:
        raise RuntimeError(
            f"ffprobe falló al medir '{ruta_audio.name}': {(resultado.stderr or '').strip()}"
        )

    valor = (resultado.stdout or "").strip()
    try:
        duracion = float(valor)
    except ValueError as exc:
        raise RuntimeError(
            f"Duración inválida devuelta por ffprobe para '{ruta_audio.name}': {valor!r}"
        ) from exc

    if duracion <= 0:
        raise RuntimeError(f"Duración no positiva ({duracion}) en '{ruta_audio.name}'.")
    return duracion


def cuantizar_duracion_a_frames_blender(segundos: float) -> tuple[float, int]:
    """Redondea hacia arriba al fotograma exacto de 24 FPS para evitar cualquier desfase."""
    frames_min = max(1, int(round(DURACION_MINIMA_ESCENA_SEG * FPS_BLENDER)))
    frames = max(frames_min, int(math.ceil(segundos * FPS_BLENDER)))
    return round(frames / float(FPS_BLENDER), 6), frames


async def procesar_voces_guion(
    ruta_guion: Path,
    output_dir: Path,
    ffprobe_bin: str,
) -> None:
    if not ruta_guion.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de guion: {ruta_guion}")

    escenas = json.loads(ruta_guion.read_text(encoding="utf-8"))
    if not isinstance(escenas, list) or not escenas:
        raise ValueError(f"'{ruta_guion.name}' debe contener una lista no vacía de escenas.")

    output_dir.mkdir(parents=True, exist_ok=True)

    # Limpiar voces y subtítulos previos para no mezclar ejecuciones distintas
    for patron in ("voz_escena_*.mp3", "voz_escena_*.srt", "subtitulos.srt", "subtitulos.ass"):
        for viejo in output_dir.glob(patron):
            viejo.unlink()

    print(
        f"[TTS] Generando voces y subtítulos con edge-tts para {len(escenas)} escenas "
        f"(narrador={EDGE_TTS_VOICE_NARRADOR} [rate={VELOCIDAD_TTS}, pitch={TONO_TTS}], "
        f"personaje={EDGE_TTS_VOICE_PERSONAJE} [rate={VELOCIDAD_TTS_PERSONAJE}, pitch={TONO_TTS_PERSONAJE}])..."
    )

    duracion_total = 0.0
    frames_totales = 0
    bloques_globales: list[dict] = []

    for idx, escena in enumerate(escenas, start=1):
        if not isinstance(escena, dict):
            continue
        escena.pop("inicio_sfx", None)
        escena.pop("pausa_sfx", None)
        evento = evento_escena(escena)
        dur_sfx = evento.duracion if evento else 0.0

        texto_raw = str(escena.get("texto") or escena.get("narracion") or escena.get("dialogo") or "")
        texto = limpiar_texto_tts(texto_raw)
        tipo_voz = obtener_tipo_voz_escena(escena)
        offset_escena = duracion_total

        if texto:
            nombre_audio = f"voz_escena_{idx}.mp3"
            ruta_audio = output_dir / nombre_audio
            voz_edge, rate_edge, pitch_edge = obtener_config_voz_edge(tipo_voz)
            eventos_palabra = await _sintetizar_escena_edge_async(
                texto=texto,
                ruta_salida=ruta_audio,
                voz=voz_edge,
                rate=rate_edge,
                pitch=pitch_edge,
            )
            voz_usada = f"edge-tts:{voz_edge}"

            dur_voz = obtener_duracion_audio(ffprobe_bin, ruta_audio)
            bloques_escena = construir_bloques_subtitulos_escena(
                texto_escena=texto,
                eventos_palabra=eventos_palabra,
                duracion_voz=dur_voz,
            )
            inicio = inicio_tras_frase(escena, bloques_escena, dur_voz) if evento else 0.0
            pausa = evento.pausa if evento else 0.0
            guardar_marcas(escena, eventos_palabra, inicio, pausa)
            if evento:
                escena["inicio_sfx"] = inicio
                escena["pausa_sfx"] = pausa
            dur_sincronizada, frames = cuantizar_duracion_a_frames_blender(
                max(dur_voz + pausa + PAUSA_EXTRA_ESCENA_SEG, inicio + dur_sfx)
            )
            if pausa:
                for bloque in bloques_escena:
                    if bloque["inicio"] >= inicio:
                        bloque["inicio"] += pausa
                        bloque["fin"] += pausa
                    else:
                        bloque["fin"] = min(bloque["fin"], inicio)

            # Guardar SRT individual de la escena y metadatos de tiempo en guion.json
            ruta_srt_escena = output_dir / f"voz_escena_{idx}.srt"
            ruta_srt_escena.write_text(renderizar_srt(bloques_escena), encoding="utf-8")

            escena["duracion"] = dur_sincronizada
            escena["audio"] = nombre_audio
            escena["voz_usada"] = voz_usada
            escena["subtitulos"] = bloques_escena

            for b in bloques_escena:
                ini_abs = offset_escena + float(b["inicio"])
                fin_abs = min(
                    offset_escena + dur_sincronizada - 0.01,
                    offset_escena + float(b["fin"]),
                )
                if fin_abs > ini_abs:
                    bloques_globales.append(
                        {
                            "inicio": round(ini_abs, 3),
                            "fin": round(fin_abs, 3),
                            "texto": b["texto"],
                        }
                    )

            print(
                f"  [{idx}/{len(escenas)}] {nombre_audio} [{tipo_voz} | {voz_usada}]: "
                f"voz={dur_voz:.2f}s -> escena Blender={dur_sincronizada:.3f}s "
                f"({frames} frames @ {FPS_BLENDER}fps, "
                f"{len(eventos_palabra)} marcas -> {len(bloques_escena)} subtítulos)"
            )
        else:
            dur_base = max(DURACION_MINIMA_ESCENA_SEG, float(escena.get("duracion", 1.8)))
            dur_sincronizada, frames = cuantizar_duracion_a_frames_blender(max(dur_base, dur_sfx))
            escena["duracion"] = dur_sincronizada
            escena["audio"] = None
            escena["subtitulos"] = []
            print(
                f"  [{idx}/{len(escenas)}] (sin locución): "
                f"escena Blender={dur_sincronizada:.3f}s ({frames} frames @ {FPS_BLENDER}fps)"
            )

        duracion_total += dur_sincronizada
        frames_totales += frames

    ruta_srt_global = output_dir / "subtitulos.srt"
    ruta_ass_global = output_dir / "subtitulos.ass"
    ruta_srt_global.write_text(renderizar_srt(bloques_globales), encoding="utf-8")
    ruta_ass_global.write_text(renderizar_ass(bloques_globales), encoding="utf-8")

    ruta_guion.write_text(
        json.dumps(escenas, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"[OK] Duraciones y subtítulos actualizados en '{ruta_guion.name}': "
        f"{len(escenas)} escenas, {duracion_total:.2f}s totales ({frames_totales} frames), "
        f"{len(bloques_globales)} bloques en '{ruta_srt_global.name}' y '{ruta_ass_global.name}'."
    )


def main() -> None:
    dir_proyecto = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Genera narración y diálogo con edge-tts, subtítulos y duraciones en guion.json."
    )
    parser.add_argument(
        "--guion",
        default="guion.json",
        help="Ruta al archivo JSON del guion (por defecto: guion.json).",
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help="Directorio opcional de salida para audios y subtítulos (por defecto: output/).",
    )
    args = parser.parse_args()

    ffprobe_bin = encontrar_binario_multimedia("ffprobe")
    if not ffprobe_bin:
        raise RuntimeError(
            "No se encontró 'ffprobe' en el PATH del sistema. Instala FFmpeg antes de ejecutar este script."
        )

    ruta_guion = Path(args.guion)
    if not ruta_guion.is_absolute():
        ruta_guion = dir_proyecto / ruta_guion

    output_dir = Path(args.output_dir) if args.output_dir else (dir_proyecto / "output")
    if not output_dir.is_absolute():
        output_dir = dir_proyecto / output_dir

    asyncio.run(procesar_voces_guion(ruta_guion, output_dir, ffprobe_bin))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
