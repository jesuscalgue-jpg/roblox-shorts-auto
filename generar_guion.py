import datetime
import json
import math
import os
import random
import re
import sys
import time
from pathlib import Path

import requests
from google import genai
from google.genai import types

BASE_DIR = Path(__file__).resolve().parent
RUTA_HISTORIAL = BASE_DIR / "historial_temas.json"
RUTA_GUION_JSON = BASE_DIR / "guion.json"
RUTA_GUION_TXT = BASE_DIR / "guion.txt"
RUTA_METADATA = BASE_DIR / "metadata.json"

ESCENARIOS_VALIDOS = (
    "pueblo",
    "tienda",
    "dormitorio",
    "colegio",
    "parque",
    "hospital",
    "campo_futbol",
    "gran_calle",
)
CAMARAS_VALIDAS = ("general", "medio", "primer_plano", "espalda")
MOVIMIENTOS_VALIDOS = ("fijo", "zoom_in", "zoom_out")
ACCIONES_PERSONAJE_VALIDAS = ("hablar", "caminar", "saludar", "saltar", "patear")
EMOCIONES_VALIDAS = ("feliz", "sorprendido", "enfadado", "neutral")
ANIMACIONES_PERRO_VALIDAS = ("quieto", "caminar", "mover_cola")

# Límites seguros (x_min, x_max, y_min, y_max) en el suelo (z=0.0) por escenario
LIMITES_SUELO_ESCENARIO = {
    "pueblo": (-1.85, 1.85, -1.20, 1.60),
    "tienda": (-1.65, 1.85, -0.95, 0.75),
    "dormitorio": (-0.70, 1.25, -1.05, 0.35),
    "colegio": (-1.45, 1.45, -0.45, 1.15),
    "parque": (-1.85, 1.85, -1.00, 2.20),
    "hospital": (-1.40, 1.40, -1.05, 0.25),
    "campo_futbol": (-2.60, 2.60, -2.50, 8.60),
    "gran_calle": (-1.65, 1.65, -0.80, 4.80),
}

MIN_ESCENAS = 10
MAX_ESCENAS = 16
MIN_PALABRAS_TOTALES = 105
MAX_PALABRAS_TOTALES = 185

MAX_HISTORIAL_GUARDADO = 250
MAX_HISTORIAL_EN_PROMPT = 60

# Cascada de modelos actuales en google-genai para evitar bloqueos por saturación (503 / 429)
MODELOS_GUION_DEFAULT = (
    "gemini-4-hydrogen",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemini-4-neon",
    "gemma-4-31b-it",
)

TIMEOUT_INTENTO_SEG = int(os.environ.get("GEMINI_TIMEOUT_SEC", "60"))
MAX_TIEMPO_TOTAL_GUION_SEG = 210

CONSULTAS_YOUTUBE = [
    "historias de roblox shorts español",
    "en este pueblo roblox shorts",
    "historia divertida roblox short viral",
    "misterio roblox historia corta shorts",
    "reto roblox historia viral shorts",
]

CONSULTAS_DDG = [
    '"roblox" historia viral shorts español',
    '"en este pueblo" roblox historia shorts',
]

FALLBACK_TENDENCIAS_VIRALES = [
    "En este pueblo de Roblox está prohibido decir la palabra NO, y hoy el profesor me puso a prueba en clase",
    "Adopté al perro más pequeño del parque de Roblox sin saber que escondía la llave de la tienda secreta",
    "En mi colegio de Roblox nadie quería sentarse junto al alumno nuevo hasta que chutó en el campo de fútbol",
    "En esta calle de Roblox todos los vecinos salen a aplaudir a las ocho menos el dueño de la tienda",
    "Desperté en mi dormitorio de Roblox con una gorra dorada que hacía que todos me regalaran cosas",
    "En el partido final del pueblo nuestro portero acabó en el hospital y mi perro entró al campo en el último minuto",
    "En este pueblo de Roblox si mientes te cambian de color la camiseta delante de todos los vecinos",
    "Compré el único objeto misterioso de la tienda por una moneda y todo el colegio vino a buscarme",
    "En este barrio de Roblox nadie puede pisar fuera del paso de cebra cuando suena la campana del parque",
    "Fingí estar enfermo para no ir al examen del colegio, pero en el hospital me encontré a mi profesor",
    "En este pueblo cada jugador tiene asignado un trabajo secreto y a mí me tocó vigilar al perro del alcalde",
    "Nadie creía que pudiera marcar desde medio campo hasta que descubrimos por qué el balón pesaba tanto",
]

FORMATOS_HISTORIA = [
    {
        "nombre": "Regla secreta del pueblo ('En este pueblo...')",
        "descripcion": (
            "Una norma curiosa, absurda o misteriosa que todos los habitantes cumplen en el pueblo o la gran calle, "
            "el protagonista la pone a prueba sin querer y descubre un giro brillante al final."
        ),
        "escenarios_sugeridos": ["dormitorio", "gran_calle", "tienda", "pueblo"],
    },
    {
        "nombre": "Caos y giro épico en el colegio",
        "descripcion": (
            "Un examen sorpresa, reto imposible del profesor o alumno misterioso en el colegio que deriva en una "
            "persecución o prueba en el parque o el campo de fútbol con desenlace inesperado."
        ),
        "escenarios_sugeridos": ["dormitorio", "colegio", "parque", "campo_futbol"],
    },
    {
        "nombre": "Partido decisivo y remontada imposible",
        "descripcion": (
            "Un reto o final de fútbol en el barrio con rival arrogante, lesión cómica con paso relámpago por el "
            "hospital y gol épico en el campo de fútbol celebrado en la gran calle."
        ),
        "escenarios_sugeridos": ["parque", "campo_futbol", "hospital", "gran_calle"],
    },
    {
        "nombre": "El perro que lo cambió todo",
        "descripcion": (
            "Una historia emotiva o muy divertida protagonizada por el jugador y una mascota traviesa/heroica "
            "(perro) que encuentra algo inesperado entre el parque, la tienda y el pueblo."
        ),
        "escenarios_sugeridos": ["dormitorio", "parque", "tienda", "pueblo"],
    },
    {
        "nombre": "Objeto misterioso de la tienda",
        "descripcion": (
            "El protagonista compra o recibe un artículo extraño del tendero con una advertencia muy concreta, "
            "la ignora frente a sus amigos y provoca una reacción en cadena divertidísima."
        ),
        "escenarios_sugeridos": ["tienda", "pueblo", "colegio", "hospital"],
    },
    {
        "nombre": "Misterio vecinal en la gran calle",
        "descripcion": (
            "Algo rarísimo ocurre cada mañana con los vecinos de la gran calle; el protagonista investiga "
            "pista tras pista hasta descubrir una verdad cómica o entrañable."
        ),
        "escenarios_sugeridos": ["gran_calle", "tienda", "parque", "dormitorio"],
    },
]

PALETAS_PERSONAJES_RESPALDO = [
    {
        "mat_piel": "#F4C99E",
        "mat_camiseta": "#E63946",
        "mat_pantalon": "#2B2D42",
        "mat_pelo": "#4A2C11",
        "mat_accesorio": "#2563EB",
    },
    {
        "mat_piel": "#E0AC69",
        "mat_camiseta": "#2563EB",
        "mat_pantalon": "#1E293B",
        "mat_pelo": "#111827",
        "mat_accesorio": "#FACC15",
    },
    {
        "mat_piel": "#F1C27D",
        "mat_camiseta": "#10B981",
        "mat_pantalon": "#334155",
        "mat_pelo": "#7C2D12",
        "mat_accesorio": "#DC2626",
    },
    {
        "mat_piel": "#FFDBAC",
        "mat_camiseta": "#8B5CF6",
        "mat_pantalon": "#0F172A",
        "mat_pelo": "#B45309",
        "mat_accesorio": "#16A34A",
    },
]

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": (
                "Título muy llamativo en español para YouTube Shorts que incluya obligatoriamente "
                "#Shorts (máximo 95 caracteres)."
            ),
        },
        "description": {
            "type": "string",
            "description": "Descripción breve y atractiva en español para YouTube Shorts con 3-5 hashtags.",
        },
        "tags": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Lista de 10 a 15 etiquetas relevantes en español sin el símbolo #.",
        },
        "premisa": {
            "type": "string",
            "description": (
                "Resumen conciso en una sola frase del conflicto central y el giro final, "
                "para registrar en historial_temas.json y no repetir historias."
            ),
        },
        "escenas": {
            "type": "array",
            "description": (
                "Lista ordenada de entre 11 y 15 escenas 3D modulares para Blender. "
                "La suma de 'texto' de todas las escenas debe tener entre 125 y 165 palabras "
                "(para durar entre 35 y 55 segundos en total)."
            ),
            "items": {
                "type": "object",
                "properties": {
                    "texto": {
                        "type": "string",
                        "description": (
                            "Narración o diálogo hablado en español durante esta escena "
                            "(entre 8 y 15 palabras, sin emojis, sin corchetes ni acotaciones)."
                        ),
                    },
                    "escenario": {
                        "type": "string",
                        "enum": list(ESCENARIOS_VALIDOS),
                    },
                    "camara": {
                        "type": "string",
                        "enum": list(CAMARAS_VALIDAS),
                    },
                    "enfoque": {
                        "type": "string",
                        "description": (
                            "Nombre exacto del personaje, mascota o 'pelota_futbol' al que apunta la cámara."
                        ),
                    },
                    "movimiento": {
                        "type": "string",
                        "enum": list(MOVIMIENTOS_VALIDOS),
                    },
                    "personajes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "nombre": {"type": "string"},
                                "posicion": {
                                    "type": "array",
                                    "items": {"type": "number"},
                                    "description": "Coordenadas [x, y, 0.0] sobre el suelo del escenario.",
                                },
                                "rotacion_z": {
                                    "type": "number",
                                    "description": "Rotación en grados Z (0 mira a cámara, 180 de espaldas).",
                                },
                                "accion": {
                                    "type": "string",
                                    "enum": list(ACCIONES_PERSONAJE_VALIDAS),
                                },
                                "emocion": {
                                    "type": "string",
                                    "enum": list(EMOCIONES_VALIDAS),
                                },
                                "pelo": {"type": "boolean"},
                                "usar_gorra": {"type": "boolean"},
                                "materiales": {
                                    "type": "object",
                                    "properties": {
                                        "mat_piel": {"type": "string"},
                                        "mat_camiseta": {"type": "string"},
                                        "mat_pantalon": {"type": "string"},
                                        "mat_pelo": {"type": "string"},
                                        "mat_accesorio": {"type": "string"},
                                    },
                                    "required": [
                                        "mat_piel",
                                        "mat_camiseta",
                                        "mat_pantalon",
                                        "mat_pelo",
                                        "mat_accesorio",
                                    ],
                                },
                            },
                            "required": [
                                "nombre",
                                "posicion",
                                "rotacion_z",
                                "accion",
                                "emocion",
                                "pelo",
                                "usar_gorra",
                                "materiales",
                            ],
                        },
                    },
                    "mascotas": {
                        "type": "array",
                        "description": "Lista opcional de perros (vacía [] si no aparece perro en esta escena).",
                        "items": {
                            "type": "object",
                            "properties": {
                                "nombre": {"type": "string"},
                                "posicion": {
                                    "type": "array",
                                    "items": {"type": "number"},
                                },
                                "rotacion_z": {"type": "number"},
                                "escala": {"type": "number"},
                                "color_pelaje": {"type": "string"},
                                "color_collar": {"type": "string"},
                                "animacion": {
                                    "type": "string",
                                    "enum": list(ANIMACIONES_PERRO_VALIDAS),
                                },
                            },
                            "required": [
                                "nombre",
                                "posicion",
                                "rotacion_z",
                                "escala",
                                "color_pelaje",
                                "color_collar",
                                "animacion",
                            ],
                        },
                    },
                    "usar_pelota_futbol": {
                        "type": "boolean",
                        "description": "True solo si escenario es 'campo_futbol' y queremos animar/colocar el balón.",
                    },
                    "pelota_futbol": {
                        "type": "object",
                        "properties": {
                            "posicion_inicial": {
                                "type": "array",
                                "items": {"type": "number"},
                            },
                            "posicion_final": {
                                "type": "array",
                                "items": {"type": "number"},
                            },
                            "altura_arco": {"type": "number"},
                            "frame_disparo": {"type": "integer"},
                        },
                    },
                    "vecinos": {
                        "type": "array",
                        "description": "Opcional para 'gran_calle': hasta 4 vecinos secundarios en puertas/aceras.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "nombre": {"type": "string"},
                                "accion": {
                                    "type": "string",
                                    "enum": ["saludar", "hablar", "caminar"],
                                },
                                "emocion": {
                                    "type": "string",
                                    "enum": list(EMOCIONES_VALIDAS),
                                },
                            },
                            "required": ["nombre", "accion", "emocion"],
                        },
                    },
                },
                "required": [
                    "texto",
                    "escenario",
                    "camara",
                    "enfoque",
                    "movimiento",
                    "personajes",
                ],
            },
        },
    },
    "required": ["title", "description", "tags", "premisa", "escenas"],
}


def obtener_env_requerida(nombre: str) -> str:
    valor = os.environ.get(nombre, "").strip()
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno obligatoria: {nombre}")
    return valor


def buscar_con_ytdlp(max_resultados: int = 10) -> list[str]:
    try:
        import yt_dlp
    except ImportError:
        print("Aviso: yt-dlp no está instalado; se omitirá la búsqueda directa en YouTube.")
        return []

    hallazgos: list[tuple[int, str]] = []
    vistos: set[str] = set()
    consultas = random.sample(CONSULTAS_YOUTUBE, k=min(2, len(CONSULTAS_YOUTUBE)))

    opciones = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": True,
        "skip_download": True,
        "socket_timeout": 12,
        "ignoreerrors": True,
    }

    for consulta in consultas:
        try:
            with yt_dlp.YoutubeDL(opciones) as ydl:
                info = ydl.extract_info(f"ytsearch8:{consulta}", download=False)
            entradas = (info or {}).get("entries") or []
            for item in entradas:
                if not isinstance(item, dict):
                    continue
                titulo = str(item.get("title") or "").strip()
                if not titulo or len(titulo) < 12:
                    continue
                clave = re.sub(r"\W+", "", titulo.lower())
                if not clave or clave in vistos:
                    continue
                vistos.add(clave)
                vistas = int(item.get("view_count") or 0)
                hallazgos.append((vistas, titulo))
        except Exception as exc:
            print(f"Aviso: búsqueda yt-dlp falló para '{consulta}': {exc}")

    hallazgos.sort(key=lambda par: par[0], reverse=True)
    resultados: list[str] = []
    for vistas, titulo in hallazgos[:max_resultados]:
        if vistas > 0:
            resultados.append(f"{titulo} ({vistas:,} vistas)")
        else:
            resultados.append(titulo)
    return resultados


def buscar_con_duckduckgo(max_resultados: int = 8) -> list[str]:
    ddgs_cls = None
    try:
        from ddgs import DDGS as ddgs_cls  # type: ignore[import-not-found]
    except ImportError:
        try:
            from duckduckgo_search import DDGS as ddgs_cls  # type: ignore[import-not-found]
        except ImportError:
            return []

    resultados: list[str] = []
    vistos: set[str] = set()

    try:
        with ddgs_cls() as buscador:
            for consulta in CONSULTAS_DDG:
                items = buscador.text(consulta, max_results=6) or []
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    titulo = str(item.get("title") or "").strip()
                    fragmento = str(item.get("body") or "").strip()
                    texto = f"{titulo} — {fragmento[:120]}".strip(" —")
                    if len(texto) < 15:
                        continue
                    clave = texto[:60].lower()
                    if clave in vistos:
                        continue
                    vistos.add(clave)
                    resultados.append(texto)
                    if len(resultados) >= max_resultados:
                        return resultados
    except Exception as exc:
        print(f"Aviso: búsqueda DuckDuckGo falló ({exc}); continuando con referencias locales.")

    return resultados


def investigar_historias_virales() -> list[str]:
    print("Investigando referencias de historias virales de Roblox Shorts...")
    tendencias = buscar_con_ytdlp(max_resultados=8)

    if len(tendencias) < 5:
        extras_ddg = buscar_con_duckduckgo(max_resultados=6)
        for item in extras_ddg:
            if item not in tendencias:
                tendencias.append(item)

    muestras_banco = random.sample(
        FALLBACK_TENDENCIAS_VIRALES,
        k=min(6, len(FALLBACK_TENDENCIAS_VIRALES)),
    )
    for item in muestras_banco:
        if item not in tendencias:
            tendencias.append(item)

    print(f"Referencias recopiladas: {len(tendencias)} ejemplos.")
    return tendencias[:14]


def cargar_historial(ruta: Path) -> list[dict]:
    if not ruta.is_file():
        return []
    try:
        contenido = json.loads(ruta.read_text(encoding="utf-8"))
        if isinstance(contenido, list):
            normalizado: list[dict] = []
            for item in contenido:
                if isinstance(item, dict):
                    premisa = str(item.get("premisa") or "").strip()
                    titulo = str(item.get("titulo") or "").strip()
                    if premisa or titulo:
                        normalizado.append(
                            {
                                "fecha": str(item.get("fecha") or ""),
                                "titulo": titulo,
                                "premisa": premisa,
                            }
                        )
                elif isinstance(item, str) and item.strip():
                    normalizado.append({"fecha": "", "titulo": "", "premisa": item.strip()})
            return normalizado
    except Exception as exc:
        print(f"Aviso: no se pudo leer historial_temas.json ({exc}). Se iniciará limpio.")
    return []


def guardar_en_historial(ruta: Path, historial_previo: list[dict], titulo: str, premisa: str) -> None:
    nuevo_registro = {
        "fecha": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "titulo": titulo,
        "premisa": premisa,
    }
    actualizado = [*historial_previo, nuevo_registro][-MAX_HISTORIAL_GUARDADO:]
    ruta.write_text(
        json.dumps(actualizado, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def limpiar_texto_hablado(texto: str) -> str:
    texto = re.sub(r"\[[^\]]*\]", "", texto)
    texto = re.sub(r"\([^)]*\)", "", texto)
    texto = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf\ufe0f]", "", texto)
    texto = texto.replace("*", "").replace('"', "").replace("“", "").replace("”", "")
    lineas = [" ".join(linea.split()) for linea in texto.splitlines()]
    lineas = [linea for linea in lineas if linea]
    return " ".join(lineas).strip()


def normalizar_hex(valor: object, respaldo: str) -> str:
    if isinstance(valor, str):
        limpio = valor.strip()
        if re.fullmatch(r"#[0-9a-fA-F]{6}", limpio):
            return limpio.upper()
        if re.fullmatch(r"[0-9a-fA-F]{6}", limpio):
            return f"#{limpio.upper()}"
    return respaldo


def normalizar_posicion_suelo(pos_raw: object, escenario: str, respaldo_x: float = 0.0) -> list[float]:
    xmin, xmax, ymin, ymax = LIMITES_SUELO_ESCENARIO.get(
        escenario,
        LIMITES_SUELO_ESCENARIO["pueblo"],
    )
    x, y = respaldo_x, 0.0
    if isinstance(pos_raw, (list, tuple)) and len(pos_raw) >= 2:
        try:
            x = float(pos_raw[0])
            y = float(pos_raw[1])
        except (TypeError, ValueError):
            x, y = respaldo_x, 0.0

    x = round(max(xmin, min(xmax, x)), 2)
    y = round(max(ymin, min(ymax, y)), 2)
    return [x, y, 0.0]


def separar_posiciones_cercanas(actores: list[dict], escenario: str, dist_min: float = 0.62) -> None:
    """Evita que dos personajes se solapen en la misma coordenada exacta."""
    xmin, xmax, ymin, ymax = LIMITES_SUELO_ESCENARIO.get(
        escenario,
        LIMITES_SUELO_ESCENARIO["pueblo"],
    )
    for i in range(1, len(actores)):
        pos_i = actores[i]["posicion"]
        for j in range(i):
            pos_j = actores[j]["posicion"]
            dx = pos_i[0] - pos_j[0]
            dy = pos_i[1] - pos_j[1]
            dist = math.hypot(dx, dy)
            if dist < dist_min:
                salto = dist_min if (i % 2 == 1) else -dist_min
                nuevo_x = pos_j[0] + salto
                if nuevo_x > xmax or nuevo_x < xmin:
                    nuevo_x = pos_j[0] - salto
                pos_i[0] = round(max(xmin, min(xmax, nuevo_x)), 2)


def sanitizar_y_validar_escenas(escenas_raw: list[dict]) -> tuple[list[dict], str]:
    if not isinstance(escenas_raw, list) or len(escenas_raw) < 8:
        raise RuntimeError(
            f"La IA devolvió muy pocas escenas ({len(escenas_raw) if isinstance(escenas_raw, list) else 0}); "
            f"se requieren al menos {MIN_ESCENAS}."
        )

    escenas_recortadas = escenas_raw[:MAX_ESCENAS]
    registro_apariencia: dict[str, dict] = {}
    registro_mascotas: dict[str, dict] = {}
    escenas_limpias: list[dict] = []
    fragmentos_guion: list[str] = []

    for idx_esc, raw in enumerate(escenas_recortadas, start=1):
        if not isinstance(raw, dict):
            continue

        texto = limpiar_texto_hablado(str(raw.get("texto") or ""))
        if not texto:
            continue

        escenario = str(raw.get("escenario") or "pueblo").strip().lower()
        if escenario not in ESCENARIOS_VALIDOS:
            escenario = "pueblo"

        camara = str(raw.get("camara") or "medio").strip().lower()
        if camara not in CAMARAS_VALIDAS:
            camara = "medio"

        movimiento = str(raw.get("movimiento") or "fijo").strip().lower()
        if movimiento not in MOVIMIENTOS_VALIDOS:
            movimiento = "fijo"

        # Sanitizar personajes principales
        personajes_in = raw.get("personajes")
        if not isinstance(personajes_in, list) or not personajes_in:
            personajes_in = [{"nombre": "protagonista", "accion": "hablar", "emocion": "sorprendido"}]

        personajes_out: list[dict] = []
        nombres_validos_enfoque: set[str] = set()

        for idx_p, p_raw in enumerate(personajes_in[:3]):
            if not isinstance(p_raw, dict):
                continue
            nombre_p = re.sub(r"\s+", "_", str(p_raw.get("nombre") or f"personaje_{idx_p + 1}").strip().lower())
            if not nombre_p:
                nombre_p = f"personaje_{idx_p + 1}"

            paleta_base = PALETAS_PERSONAJES_RESPALDO[len(registro_apariencia) % len(PALETAS_PERSONAJES_RESPALDO)]

            if nombre_p not in registro_apariencia:
                mats_in = p_raw.get("materiales") if isinstance(p_raw.get("materiales"), dict) else {}
                usar_gorra = bool(p_raw.get("usar_gorra") or p_raw.get("accesorio"))
                pelo_val = bool(p_raw.get("pelo", not usar_gorra))
                if usar_gorra:
                    pelo_val = False
                registro_apariencia[nombre_p] = {
                    "pelo": pelo_val,
                    "accesorio": "gorra" if usar_gorra else None,
                    "materiales": {
                        "mat_piel": normalizar_hex(mats_in.get("mat_piel"), paleta_base["mat_piel"]),
                        "mat_camiseta": normalizar_hex(mats_in.get("mat_camiseta"), paleta_base["mat_camiseta"]),
                        "mat_pantalon": normalizar_hex(mats_in.get("mat_pantalon"), paleta_base["mat_pantalon"]),
                        "mat_pelo": normalizar_hex(mats_in.get("mat_pelo"), paleta_base["mat_pelo"]),
                        "mat_accesorio": normalizar_hex(mats_in.get("mat_accesorio"), paleta_base["mat_accesorio"]),
                    },
                }

            apariencia = registro_apariencia[nombre_p]
            accion = str(p_raw.get("accion") or "hablar").strip().lower()
            if accion not in ACCIONES_PERSONAJE_VALIDAS:
                accion = "hablar"

            emocion = str(p_raw.get("emocion") or "neutral").strip().lower()
            if emocion not in EMOCIONES_VALIDAS:
                emocion = "neutral"

            offset_x_defecto = -0.55 if idx_p == 0 else (0.65 if idx_p == 1 else 0.0)
            posicion = normalizar_posicion_suelo(p_raw.get("posicion"), escenario, respaldo_x=offset_x_defecto)

            try:
                rot_z = round(float(p_raw.get("rotacion_z", 0.0)), 1)
            except (TypeError, ValueError):
                rot_z = 0.0

            mat_salida = {
                "mat_piel": apariencia["materiales"]["mat_piel"],
                "mat_camiseta": apariencia["materiales"]["mat_camiseta"],
                "mat_pantalon": apariencia["materiales"]["mat_pantalon"],
            }
            if apariencia["pelo"]:
                mat_salida["mat_pelo"] = apariencia["materiales"]["mat_pelo"]
            if apariencia["accesorio"]:
                mat_salida["mat_accesorio"] = apariencia["materiales"]["mat_accesorio"]

            personajes_out.append(
                {
                    "nombre": nombre_p,
                    "posicion": posicion,
                    "rotacion_z": rot_z,
                    "accion": accion,
                    "emocion": emocion,
                    "pelo": apariencia["pelo"],
                    "accesorio": apariencia["accesorio"],
                    "materiales": mat_salida,
                }
            )
            nombres_validos_enfoque.add(nombre_p)

        separar_posiciones_cercanas(personajes_out, escenario)

        # Sanitizar mascotas opcionales (perro)
        mascotas_out: list[dict] = []
        mascotas_in = raw.get("mascotas")
        if isinstance(mascotas_in, list):
            for idx_m, m_raw in enumerate(mascotas_in[:2]):
                if not isinstance(m_raw, dict):
                    continue
                nom_m = re.sub(r"\s+", "_", str(m_raw.get("nombre") or "toby").strip().lower()) or "toby"
                if nom_m not in registro_mascotas:
                    try:
                        esc_m = round(max(0.80, min(1.20, float(m_raw.get("escala", 1.0)))), 2)
                    except (TypeError, ValueError):
                        esc_m = 1.0
                    registro_mascotas[nom_m] = {
                        "escala": esc_m,
                        "color_pelaje": normalizar_hex(m_raw.get("color_pelaje"), "#D48C46"),
                        "color_collar": normalizar_hex(m_raw.get("color_collar"), "#2563EB"),
                    }

                ap_m = registro_mascotas[nom_m]
                anim_m = str(m_raw.get("animacion") or "mover_cola").strip().lower()
                if anim_m not in ANIMACIONES_PERRO_VALIDAS:
                    anim_m = "mover_cola"

                pos_m = normalizar_posicion_suelo(m_raw.get("posicion"), escenario, respaldo_x=0.45)
                try:
                    rot_m = round(float(m_raw.get("rotacion_z", 12.0)), 1)
                except (TypeError, ValueError):
                    rot_m = 12.0

                mascotas_out.append(
                    {
                        "nombre": nom_m,
                        "posicion": pos_m,
                        "rotacion_z": rot_m,
                        "escala": ap_m["escala"],
                        "color_pelaje": ap_m["color_pelaje"],
                        "color_collar": ap_m["color_collar"],
                        "animacion": anim_m,
                    }
                )
                nombres_validos_enfoque.add(nom_m)
                nombres_validos_enfoque.add("perro")

        # Estimación preliminar de duración (generar_voces.py la ajustará al milisegundo real del TTS)
        palabras_escena = max(1, len(texto.split()))
        duracion_estimada = round(max(1.8, palabras_escena / 3.2 + 0.15), 2)

        escena_obj: dict = {
            "id": f"escena_{len(escenas_limpias) + 1}",
            "texto": texto,
            "escenario": escenario,
            "camara": camara,
            "enfoque": "",
            "movimiento": movimiento,
            "duracion": duracion_estimada,
            "personajes": personajes_out,
        }

        if mascotas_out:
            escena_obj["mascotas"] = mascotas_out

        # Pelota de fútbol opcional exclusivamente en campo_futbol
        if escenario == "campo_futbol":
            nombres_validos_enfoque.add("pelota_futbol")
            pelota_in = raw.get("pelota_futbol")
            if raw.get("usar_pelota_futbol") and isinstance(pelota_in, dict):
                p_ini = pelota_in.get("posicion_inicial")
                p_fin = pelota_in.get("posicion_final")
                cfg_pelota: dict = {}
                if isinstance(p_ini, (list, tuple)) and len(p_ini) >= 3:
                    cfg_pelota["posicion_inicial"] = [
                        round(max(-3.5, min(3.5, float(p_ini[0]))), 2),
                        round(max(-5.5, min(9.5, float(p_ini[1]))), 2),
                        round(max(0.17, min(2.5, float(p_ini[2]))), 2),
                    ]
                else:
                    cfg_pelota["posicion_inicial"] = [0.0, 0.35, 0.17]

                if isinstance(p_fin, (list, tuple)) and len(p_fin) >= 3:
                    cfg_pelota["posicion_final"] = [
                        round(max(-3.5, min(3.5, float(p_fin[0]))), 2),
                        round(max(-5.5, min(9.6, float(p_fin[1]))), 2),
                        round(max(0.17, min(2.2, float(p_fin[2]))), 2),
                    ]
                    try:
                        cfg_pelota["altura_arco"] = round(
                            max(0.0, min(2.5, float(pelota_in.get("altura_arco", 1.1)))),
                            2,
                        )
                    except (TypeError, ValueError):
                        cfg_pelota["altura_arco"] = 1.1
                    try:
                        cfg_pelota["frame_disparo"] = max(1, min(30, int(pelota_in.get("frame_disparo", 10))))
                    except (TypeError, ValueError):
                        cfg_pelota["frame_disparo"] = 10

                escena_obj["pelota_futbol"] = cfg_pelota

        # Vecinos secundarios opcionales en gran_calle
        if escenario == "gran_calle" and isinstance(raw.get("vecinos"), list) and raw["vecinos"]:
            vecinos_limpios = []
            for idx_v, v_raw in enumerate(raw["vecinos"][:4]):
                if not isinstance(v_raw, dict):
                    continue
                acc_v = str(v_raw.get("accion") or "saludar").strip().lower()
                if acc_v not in ("saludar", "hablar", "caminar"):
                    acc_v = "saludar"
                emo_v = str(v_raw.get("emocion") or "feliz").strip().lower()
                if emo_v not in EMOCIONES_VALIDAS:
                    emo_v = "feliz"
                vecinos_limpios.append(
                    {
                        "nombre": re.sub(r"\s+", "_", str(v_raw.get("nombre") or f"vecino_{idx_v + 1}").strip().lower()),
                        "accion": acc_v,
                        "emocion": emo_v,
                    }
                )
            if vecinos_limpios:
                escena_obj["vecinos"] = vecinos_limpios

        enfoque_raw = re.sub(r"\s+", "_", str(raw.get("enfoque") or "").strip().lower())
        if enfoque_raw in nombres_validos_enfoque:
            escena_obj["enfoque"] = enfoque_raw
        else:
            escena_obj["enfoque"] = personajes_out[0]["nombre"]

        escenas_limpias.append(escena_obj)
        fragmentos_guion.append(texto)

    if len(escenas_limpias) < 8:
        raise RuntimeError(f"Quedaron solo {len(escenas_limpias)} escenas válidas tras sanitizar.")

    guion_completo = " ".join(fragmentos_guion).strip()
    total_palabras = len(guion_completo.split())
    if total_palabras < MIN_PALABRAS_TOTALES or total_palabras > MAX_PALABRAS_TOTALES:
        raise RuntimeError(
            f"El guion tiene {total_palabras} palabras (rango objetivo para 35-55s: "
            f"{MIN_PALABRAS_TOTALES}-{MAX_PALABRAS_TOTALES} palabras)."
        )

    return escenas_limpias, guion_completo


def obtener_modelos_cascada() -> list[str]:
    env_lista = os.environ.get("GEMINI_MODELS", "").strip()
    if env_lista:
        personalizados = [m.strip() for m in env_lista.split(",") if m.strip()]
        if personalizados:
            return personalizados

    modelo_preferido = os.environ.get("GEMINI_MODEL", "").strip()
    cascada: list[str] = []
    if modelo_preferido:
        cascada.append(modelo_preferido)
    for modelo in MODELOS_GUION_DEFAULT:
        if modelo not in cascada:
            cascada.append(modelo)
    return cascada


def es_error_saturacion_o_cuota(exc: Exception) -> bool:
    texto = str(exc).lower()
    patrones = (
        "503",
        "429",
        "service_unavailable",
        "unavailable",
        "high demand",
        "resource_exhausted",
        "overloaded",
        "rate limit",
        "too many requests",
        "timed out",
        "timeout",
        "deadline_exceeded",
        "502",
        "504",
    )
    return any(p in texto for p in patrones)


def extraer_json_respuesta(texto_crudo: str) -> dict:
    limpio = texto_crudo.strip()
    if limpio.startswith("```"):
        limpio = re.sub(r"^```(?:json)?\s*", "", limpio, flags=re.IGNORECASE)
        limpio = re.sub(r"\s*```$", "", limpio)
    try:
        return json.loads(limpio)
    except json.JSONDecodeError:
        inicio = limpio.find("{")
        fin = limpio.rfind("}")
        if inicio != -1 and fin > inicio:
            return json.loads(limpio[inicio : fin + 1])
        raise


def generar_contenido(api_key: str, tendencias: list[str], historial: list[dict]) -> dict:
    formato_hoy = random.choice(FORMATOS_HISTORIA)
    incluir_mascota_sugerencia = random.random() < 0.55
    modelos_cascada = obtener_modelos_cascada()

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=TIMEOUT_INTENTO_SEG * 1000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )

    bloque_tendencias = "\n".join(f"- {item}" for item in tendencias)
    recientes = historial[-MAX_HISTORIAL_EN_PROMPT:]
    if recientes:
        bloque_historial = "\n".join(
            f"- {item.get('titulo', '')}: {item.get('premisa', '')}".strip(" :")
            for item in recientes
        )
    else:
        bloque_historial = "(Aún no hay temas previos registrados)"

    nota_mascota = (
        "En la historia de hoy SÍ aparece una mascota perro (en la lista opcional `mascotas`) en al menos 2-4 escenas."
        if incluir_mascota_sugerencia
        else "La lista `mascotas` es opcional: úsala solo si encaja de forma natural en la trama (o déjala vacía `[]`)."
    )

    system_instruction = (
        "Eres un guionista y director de animación 3D en Blender experto en YouTube Shorts virales "
        "de historias de Roblox en español. Creas historias adictivas, variadas, con giros memorables "
        "y una puesta en escena cinematográfica usando exactamente los escenarios, cámaras y acciones "
        "del motor modular 3D."
    )

    prompt = f"""Crea un paquete completo 100% original para un YouTube Short 3D de Roblox renderizado en Blender.

REFERENCIAS VIRALES DE INSPIRACIÓN (analiza el gancho y el ritmo, PROHIBIDO copiar ninguna literal):
{bloque_tendencias}

HISTORIAL DE HISTORIAS YA PUBLICADAS (PROHIBIDO repetir estas premisas, reglas, conflictos o giros):
{bloque_historial}

ENFOQUE CREATIVO PARA HOY (asegura máxima variedad entre vídeos):
- Tipo de historia sugerido: {formato_hoy['nombre']} — {formato_hoy['descripcion']}
- Combinación de escenarios sugerida (puedes adaptarla usando entre 3 y 6 escenarios distintos): {', '.join(formato_hoy['escenarios_sugeridos'])}
- Mascota: {nota_mascota}

REGLAS TÉCNICAS ESTRICTAS DEL MOTOR 3D (`guion.json` para `render_blender.py`):
1. DURACIÓN OBJETIVO (35 a 55 segundos):
   - Genera entre **12 y 15 escenas** dinámicas.
   - La suma del campo `texto` de todas las escenas DEBE tener **entre 130 y 158 palabras en total** (8 a 13 palabras por escena). Con `edge-tts` a ritmo ágil (+18%), esto produce exactamente un Short de ~38 a 50 segundos.
   - `texto` contiene ÚNICAMENTE lo que dice la voz en off / diálogo en español natural: sin emojis, sin nombres con dos puntos ("Juan:"), sin corchetes ni acotaciones.

2. ESCENARIOS PERMITIDOS (usa ÚNICAMENTE estos 8 identificadores exactos):
   - `pueblo` (plaza exterior soleada con casas coloridas: x en [-1.6, 1.6], y en [-0.9, 1.2], z=0.0)
   - `tienda` (interior con estanterías y mostrador: cliente en [-0.8, -0.2, 0.0], tendero tras mostrador en [1.5, 0.5, 0.0])
   - `dormitorio` (habitación acogedora con cama y alfombra central: x en [-0.5, 0.9], y en [-0.8, 0.2], z=0.0)
   - `colegio` (aula con pupitres y pizarra: personajes frente a clase en x en [-1.1, 1.1], y en [0.2, 0.9], z=0.0)
   - `parque` (camino de piedra, bancos y árboles: x en [-1.4, 1.4], y en [-0.6, 1.4], z=0.0)
   - `hospital` (sala clínica con camilla y monitor: x en [-1.0, 0.9], y en [-0.6, 0.1], z=0.0)
   - `campo_futbol` (estadio con portería norte en y=9.2: chutador en [0.0, -0.4, 0.0] con rotacion_z=180.0 mirando a portería; portero en [-0.3, 8.35, 0.0] con rotacion_z=0.0)
   - `gran_calle` (avenida amplia con casas y paso de cebra: personajes en x en [-1.2, 1.2], y en [0.0, 3.2], z=0.0; admite lista opcional `vecinos` con hasta 4 vecinos en aceras/puertas)

3. CÁMARAS, ENFOQUE Y MOVIMIENTO (alterna planos constantemente para máximo dinamismo):
   - `camara`: SOLO `general`, `medio`, `primer_plano` o `espalda`. No repitas la misma cámara más de 2 escenas seguidas; usa `primer_plano` para reacciones intensas, `general` para presentar un nuevo escenario o acción amplia, `medio` para interacción y `espalda` para tensión/revelaciones.
   - `movimiento`: SOLO `fijo`, `zoom_in` o `zoom_out`.
   - `enfoque`: el `nombre` exacto del personaje (ej. `"protagonista"`), de la mascota (ej. `"toby"`), o `"pelota_futbol"` (solo en `campo_futbol`).

4. PERSONAJES, EMOCIONES Y CONSISTENCIA VISUAL:
   - Mantén exactamente el mismo `nombre` (en minúsculas sin espacios, ej. `protagonista`, `amigo`, `profesor`, `doctora`, `tendero`, `portero`) y los mismos colores HEX (`#RRGGBB`) de `materiales` (`mat_piel`, `mat_camiseta`, `mat_pantalon`, `mat_pelo`, `mat_accesorio`), `pelo` y `usar_gorra` para cada personaje a lo largo de todo el vídeo.
   - `rotacion_z`: `0.0` mira hacia la cámara; valores entre `-25` y `25` giran ligeramente hacia otro personaje; `180.0` mira hacia el fondo (`+Y`, ideal al chutar a portería en `campo_futbol`).
   - `accion`: SOLO `hablar`, `caminar`, `saludar`, `saltar` o `patear` (`patear` ideal al chutar en `campo_futbol`).
   - `emocion`: SOLO `feliz`, `sorprendido`, `enfadado` o `neutral`.

5. ELEMENTOS OPCIONALES:
   - `mascotas`: lista opcional de perros (`[]` si no hay perro en la escena). Si aparece, usa `animacion` en `quieto`, `caminar` o `mover_cola`, `escala` ~1.0 y colores HEX vivos.
   - `usar_pelota_futbol` + `pelota_futbol`: SOLO cuando `escenario` sea `campo_futbol` (ej. disparo a gol con `posicion_inicial: [0.0, 0.35, 0.17]`, `posicion_final: [0.35, 8.85, 0.78]`, `altura_arco: 1.25`, `frame_disparo: 10`). En otros escenarios pon `usar_pelota_futbol: false`.

6. METADATA YOUTUBE SHORTS:
   - `title`: título muy intrigante en español con `#Shorts` (máx. 95 caracteres).
   - `description`: 1-2 frases atractivas en español + 4 hashtags (`#Roblox #Shorts #HistoriasDeRoblox #Animacion3D`).
   - `tags`: entre 10 y 15 etiquetas en español sin `#`.
   - `premisa`: 1 frase resumiendo conflicto + giro final."""

    print(
        f"Modelos configurados en cascada: {modelos_cascada} "
        f"(formato de hoy: '{formato_hoy['nombre']}', timeout {TIMEOUT_INTENTO_SEG}s/modelo)."
    )

    errores_por_modelo: list[str] = []
    inicio_global = time.monotonic()

    for idx, modelo in enumerate(modelos_cascada, start=1):
        transcurrido_global = time.monotonic() - inicio_global
        if transcurrido_global >= MAX_TIEMPO_TOTAL_GUION_SEG:
            print(
                f"Alcanzado presupuesto máximo de tiempo ({MAX_TIEMPO_TOTAL_GUION_SEG}s); "
                "abortando intentos restantes."
            )
            break

        inicio_intento = time.monotonic()
        try:
            print(f"[{idx}/{len(modelos_cascada)}] Solicitando guion 3D al modelo '{modelo}'...")
            interaction = client.interactions.create(
                model=modelo,
                system_instruction=system_instruction,
                input=prompt,
                response_format={
                    "type": "text",
                    "mime_type": "application/json",
                    "schema": RESPONSE_SCHEMA,
                },
                timeout=TIMEOUT_INTENTO_SEG,
            )

            if not interaction.output_text:
                raise RuntimeError(f"'{modelo}' no devolvió texto en la respuesta.")

            datos = extraer_json_respuesta(interaction.output_text)
            escenas, guion_texto = sanitizar_y_validar_escenas(datos.get("escenas", []))

            titulo = str(datos.get("title", "")).strip()
            if not titulo:
                raise RuntimeError("El título generado está vacío.")
            if "#shorts" not in titulo.lower():
                titulo = f"{titulo} #Shorts".strip()
            if len(titulo) > 100:
                titulo = titulo[:92].rstrip() + " #Shorts"

            descripcion = str(datos.get("description", "")).strip()
            tags = [str(t).strip().lstrip("#") for t in datos.get("tags", []) if str(t).strip()]
            premisa = str(datos.get("premisa", "")).strip() or titulo

            dur_modelo = time.monotonic() - inicio_intento
            palabras_guion = len(guion_texto.split())
            escenarios_usados = sorted({e["escenario"] for e in escenas})
            print(
                f"Guion 3D generado con '{modelo}' en {dur_modelo:.1f}s: "
                f"{len(escenas)} escenas, {palabras_guion} palabras, "
                f"escenarios={escenarios_usados}."
            )

            return {
                "escenas": escenas,
                "guion_texto": guion_texto,
                "premisa": premisa,
                "metadata": {
                    "title": titulo,
                    "description": descripcion,
                    "tags": tags,
                },
            }
        except Exception as exc:
            dur_modelo = time.monotonic() - inicio_intento
            detalle = str(exc).replace("\n", " ")[:240]
            errores_por_modelo.append(f"{modelo}: {detalle}")

            if es_error_saturacion_o_cuota(exc):
                print(
                    f"  Aviso: '{modelo}' saturado o sin cuota tras {dur_modelo:.1f}s ({detalle}). "
                    "Saltando inmediatamente al siguiente modelo..."
                )
            else:
                print(
                    f"  Aviso: fallo o validación en '{modelo}' tras {dur_modelo:.1f}s ({detalle}). "
                    "Probando siguiente modelo..."
                )

    resumen_errores = " | ".join(errores_por_modelo)
    raise RuntimeError(
        f"No se pudo generar guion.json tras probar la cascada de modelos ({modelos_cascada}): {resumen_errores}"
    )


def guardar_archivos(contenido: dict, historial_previo: list[dict]) -> None:
    RUTA_GUION_JSON.write_text(
        json.dumps(contenido["escenas"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    RUTA_GUION_TXT.write_text(contenido["guion_texto"] + "\n", encoding="utf-8")
    RUTA_METADATA.write_text(
        json.dumps(contenido["metadata"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    guardar_en_historial(
        RUTA_HISTORIAL,
        historial_previo,
        contenido["metadata"]["title"],
        contenido["premisa"],
    )


def sanitizar_mensaje_sensible(texto: object, *valores_ocultos: str) -> str:
    """Oculta tokens de Telegram, chat_id y claves API en cualquier log o excepción."""
    mensaje = str(texto)
    mensaje = re.sub(r"bot\d+:[A-Za-z0-9_-]+", "bot[REDACTED]", mensaje)
    mensaje = re.sub(r"AIza[0-9A-Za-z\-_]{20,}", "[REDACTED_API_KEY]", mensaje)
    for secreto in valores_ocultos:
        limpio = (secreto or "").strip()
        if limpio:
            mensaje = mensaje.replace(limpio, "[REDACTED]")
    return mensaje


def notificar_guion_telegram_opcional(contenido: dict) -> None:
    activar = os.environ.get("NOTIFY_SCRIPT_TELEGRAM", "").strip().lower() in {"1", "true", "yes"}
    if not activar:
        return

    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not token or not chat_id:
        return

    escenarios_txt = ", ".join(sorted({e["escenario"] for e in contenido["escenas"]}))
    mensaje = (
        f"📝 NUEVO GUION 3D BLENDER GENERADO\n"
        f"📌 Título: {contenido['metadata']['title']}\n"
        f"🎬 Escenas 3D: {len(contenido['escenas'])} ({escenarios_txt})\n\n"
        f"🎙️ Guion:\n{contenido['guion_texto']}"
    )
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    try:
        respuesta = requests.post(
            url,
            json={
                "chat_id": chat_id,
                "text": mensaje[:4096],
                "disable_web_page_preview": True,
            },
            timeout=30,
        )
    except requests.RequestException as exc:
        print(f"Aviso: fallo de red en notificación opcional a Telegram ({type(exc).__name__}).")
        return

    if not respuesta.ok:
        print(f"Aviso: fallo notificación opcional a Telegram (HTTP {respuesta.status_code}).")


def main() -> None:
    gemini_api_key = obtener_env_requerida("GEMINI_API_KEY")

    tendencias = investigar_historias_virales()
    historial = cargar_historial(RUTA_HISTORIAL)
    print(f"Premisas previas en historial_temas.json: {len(historial)}.")

    print("Generando historia 3D variada (35-55s), guion.json para Blender y metadata...")
    contenido = generar_contenido(gemini_api_key, tendencias, historial)

    print("Guardando guion.json, guion.txt, metadata.json e historial_temas.json...")
    guardar_archivos(contenido, historial)

    notificar_guion_telegram_opcional(contenido)
    print("Generación de guion 3D completada correctamente.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        err_seguro = sanitizar_mensaje_sensible(
            exc,
            os.environ.get("GEMINI_API_KEY", ""),
            os.environ.get("TELEGRAM_BOT_TOKEN", ""),
            os.environ.get("TELEGRAM_CHAT_ID", ""),
        )
        print(f"Error: {err_seguro}", file=sys.stderr)
        sys.exit(1)
