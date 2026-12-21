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

from assets.escenarios.metadatos import (
    CAMARAS_DISPONIBLES_POR_ESCENARIO,
    ESCENARIOS_CANONICOS,
    LIMITES_SUELO_POR_ESCENARIO,
    WAYPOINTS_POR_ESCENARIO,
    resolver_nombre_escenario,
    resolver_waypoint_escenario,
)
from assets.props import (
    ACCESORIOS_VALIDOS,
    PROPS_MANO_VALIDOS,
    PROPS_VALIDOS,
    normalizar_nombre_accesorio,
    normalizar_nombre_prop,
)

BASE_DIR = Path(__file__).resolve().parent
RUTA_HISTORIAL = BASE_DIR / "historial_temas.json"
RUTA_GUION_JSON = BASE_DIR / "guion.json"
RUTA_GUION_TXT = BASE_DIR / "guion.txt"
RUTA_METADATA = BASE_DIR / "metadata.json"

ESCENARIOS_VALIDOS = ESCENARIOS_CANONICOS
MOVIMIENTOS_VALIDOS = (
    "fijo",
    "zoom_in",
    "zoom_out",
    "follow",
    "zoom_dramatico",
    "paneo_rapido",
    "shake",
    "paneo_izq",
    "paneo_der",
)
ACCIONES_PERSONAJE_VALIDAS = (
    "hablar",
    "gesticular",
    "senalar",
    "senalar_lado",
    "asustarse",
    "celebrar",
    "pensar",
    "cruzar_brazos",
    "mirar_lados",
    "idle",
    "caminar",
    "saludar",
    "saltar",
    "patear",
    "caminar_a",
    "correr_a",
    "girar_hacia",
    "perseguir",
)
EMOCIONES_VALIDAS = ("feliz", "sorprendido", "enfadado", "neutral")
ANIMACIONES_PERRO_VALIDAS = ("quieto", "caminar", "mover_cola")

# Límites seguros (x_min, x_max, y_min, y_max) en el suelo (z=0.0) por escenario
LIMITES_SUELO_ESCENARIO = LIMITES_SUELO_POR_ESCENARIO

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
    "Entré al banco de Roblox con una llave oxidada y la puerta de la bóveda gigante se abrió delante de todos",
    "Me encerraron por error en la prisión de Roblox y mi perro apareció en el patio con la tarjeta secreta",
    "El dueño de la mansión de Roblox prometió regalar su corona a quien aguantara sin tocar la caja misteriosa",
    "Pedí un deseo en la fuente central del parque de Roblox y apareció un maletín lleno de diamantes en la playa",
    "Adopté al perro más pequeño del parque de Roblox sin saber que escondía la llave de la tienda secreta",
    "En mi colegio de Roblox nadie quería sentarse junto al alumno nuevo hasta que chutó en el campo de fútbol",
    "Trabajé un día en el chiringuito de la playa de Roblox y un cliente misterioso pagó una hamburguesa con un trofeo",
    "Desperté en mi dormitorio de Roblox con unas gafas especiales que revelaban quién decía mentiras en la calle",
    "En el partido final del pueblo nuestro portero acabó en el hospital y mi perro entró al campo en el último minuto",
    "Compré la última caja misteriosa de la tienda por una moneda y todo el banco vino corriendo a buscarme",
    "Fingí estar enfermo para no ir al examen del colegio, pero en el hospital me encontré a mi profesor",
]

FORMATOS_HISTORIA = [
    {
        "nombre": "Golpe cómico o misterio en el Gran Banco",
        "descripcion": (
            "Un malentendido divertidísimo, depósito imposible o bóveda secreta en el banco que involucra "
            "diamantes, dinero o una llave misteriosa, persecución por la gran calle y giro inesperado."
        ),
        "escenarios_sugeridos": ["banco", "gran_calle", "mansion", "parque"],
    },
    {
        "nombre": "Fuga ingeniosa o reto en la Prisión",
        "descripcion": (
            "El protagonista acaba por un error absurdo en la prisión de Roblox, idea un plan brillante "
            "entre las celdas, el comedor y el patio con una linterna o pizza, y demuestra su inocencia con giro épico."
        ),
        "escenarios_sugeridos": ["prision", "banco", "gran_calle", "pueblo"],
    },
    {
        "nombre": "Reto millonario en la Mansión de doble altura",
        "descripcion": (
            "Un anfitrión con corona invita a varios jugadores a su mansión para superar una prueba de honestidad "
            "con una caja misteriosa, un trofeo o un regalo antes de revelar quién gana de verdad."
        ),
        "escenarios_sugeridos": ["mansion", "parque", "tienda", "playa"],
    },
    {
        "nombre": "Aventura de verano en la Playa y el Chiringuito",
        "descripcion": (
            "Algo increíble aparece en la orilla del mar o en el chiringuito de la playa (un diamante, cartel o cofre), "
            "desatando una carrera divertida entre sombrillas, parque y pueblo."
        ),
        "escenarios_sugeridos": ["playa", "parque", "tienda", "mansion"],
    },
    {
        "nombre": "Regla secreta del pueblo ('En este pueblo...')",
        "descripcion": (
            "Una norma curiosa, absurda o misteriosa que todos los habitantes cumplen en el pueblo, el parque o la gran calle; "
            "el protagonista la pone a prueba sin querer y descubre un giro brillante al final."
        ),
        "escenarios_sugeridos": ["dormitorio", "gran_calle", "parque", "banco"],
    },
    {
        "nombre": "Caos y giro épico en el colegio",
        "descripcion": (
            "Un examen sorpresa, reto imposible del profesor o alumno misterioso con mochila/portátil en el colegio "
            "que deriva en una persecución por el parque o prueba decisiva en el campo de fútbol."
        ),
        "escenarios_sugeridos": ["dormitorio", "colegio", "parque", "campo_futbol"],
    },
    {
        "nombre": "Partido decisivo y remontada imposible",
        "descripcion": (
            "Un reto o final de fútbol con trofeo en juego, rival arrogante, paso relámpago por el hospital "
            "y gol épico en el campo de fútbol celebrado en la playa o la mansión."
        ),
        "escenarios_sugeridos": ["parque", "campo_futbol", "hospital", "playa"],
    },
    {
        "nombre": "El perro y el objeto misterioso",
        "descripcion": (
            "Una historia emotiva o muy cómica donde el jugador y su perro encuentran una llave, caja misteriosa "
            "o diamante junto a la fuente central del parque y recorren la tienda y la mansión."
        ),
        "escenarios_sugeridos": ["dormitorio", "parque", "tienda", "mansion"],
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
                            "Narración rápida en tercera persona (8 a 14 palabras) o frase corta, graciosa "
                            "o dramática dicha directamente por un personaje (3 a 10 palabras), en español "
                            "natural, sin emojis, sin corchetes, sin comillas ni prefijos tipo 'Juan:'."
                        ),
                    },
                    "tipo_voz": {
                        "type": "string",
                        "enum": ["narrador", "personaje"],
                        "description": (
                            "'narrador' para narración rápida en tercera persona (voz Puck) o 'personaje' "
                            "para una frase corta hablada/gritada por un personaje (voz Fenrir)."
                        ),
                    },
                    "hablante": {
                        "type": "string",
                        "description": (
                            "Opcional: nombre exacto del personaje que habla cuando tipo_voz es 'personaje'."
                        ),
                    },
                    "escenario": {
                        "type": "string",
                        "description": "Identificador de uno de los 12 escenarios disponibles.",
                    },
                    "camara": {
                        "type": "string",
                        "description": "Punto de vista precalculado del escenario o preset de cámara.",
                    },
                    "enfoque": {
                        "type": "string",
                        "description": (
                            "Nombre exacto del personaje, mascota, prop o 'pelota_futbol' al que apunta la cámara."
                        ),
                    },
                    "movimiento": {
                        "type": "string",
                        "description": (
                            "Modo dinámico de cámara: fijo, zoom_in, zoom_out, follow, zoom_dramatico, paneo_rapido o shake."
                        ),
                    },
                    "planos_camara": {
                        "type": "array",
                        "description": (
                            "Opcional (úsalo en 3-5 escenas clave): lista de 2 o 3 puntos de vista para alternar "
                            "cámaras dentro de la misma escena con 't' en [0.0..0.75] y transicion 'corte' o 'suave'."
                        ),
                        "items": {
                            "type": "object",
                            "properties": {
                                "camara": {"type": "string"},
                                "t": {
                                    "type": "number",
                                    "description": "Fracción de inicio del plano dentro de la escena (0.0 a 0.75).",
                                },
                                "transicion": {
                                    "type": "string",
                                    "enum": ["corte", "suave"],
                                },
                                "enfoque": {"type": "string"},
                                "movimiento": {"type": "string"},
                            },
                            "required": ["camara", "t", "transicion"],
                        },
                    },
                    "personajes": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "nombre": {"type": "string"},
                                "waypoint": {
                                    "type": "string",
                                    "description": "Nombre de waypoint inicial válido del escenario (ej. 'entrada', 'centro', 'mostrador').",
                                },
                                "posicion": {
                                    "type": "array",
                                    "items": {"type": "number"},
                                    "description": "Coordenadas [x, y, 0.0] opcionales si no se usa waypoint.",
                                },
                                "rotacion_z": {
                                    "type": "number",
                                    "description": "Rotación en grados Z (0 mira a cámara, 180 hacia el fondo).",
                                },
                                "accion": {
                                    "type": "string",
                                    "description": (
                                        "hablar, gesticular, senalar, senalar_lado, asustarse, celebrar, pensar, "
                                        "cruzar_brazos, mirar_lados, idle, saludar, saltar, patear, caminar, "
                                        "caminar_a, correr_a, girar_hacia o perseguir."
                                    ),
                                },
                                "destino": {
                                    "type": "string",
                                    "description": (
                                        "Para caminar_a, correr_a, girar_hacia, saltar o perseguir: waypoint destino "
                                        "o nombre de otro personaje/mascota."
                                    ),
                                },
                                "emocion": {
                                    "type": "string",
                                    "enum": list(EMOCIONES_VALIDAS),
                                },
                                "pelo": {"type": "boolean"},
                                "accesorio": {
                                    "type": "string",
                                    "description": "ninguno, gorra, gafas, corona o auriculares.",
                                },
                                "prop_mano": {
                                    "type": "string",
                                    "description": "Opcional: ninguno o uno de los 17 props (ej. dinero, diamante, linterna, mochila, movil).",
                                },
                                "texto_cartel": {
                                    "type": "string",
                                    "description": "Texto corto (máx 14 caracteres) solo si prop_mano es 'cartel_texto'.",
                                },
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
                                "rotacion_z",
                                "accion",
                                "emocion",
                                "pelo",
                                "materiales",
                            ],
                        },
                    },
                    "props_escena": {
                        "type": "array",
                        "description": "Lista opcional (0 a 2 objetos) colocados en waypoints del escenario para dar ambiente.",
                        "items": {
                            "type": "object",
                            "properties": {
                                "tipo": {"type": "string"},
                                "waypoint": {"type": "string"},
                                "rotacion_z": {"type": "number"},
                                "texto": {"type": "string"},
                            },
                            "required": ["tipo", "waypoint"],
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
                    "tipo_voz",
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


def normalizar_camara_escenario(camara_raw: object, escenario: str) -> str:
    """Valida el punto de vista de cámara frente al escenario; si no existe, aplica fallback seguro."""
    validas = CAMARAS_DISPONIBLES_POR_ESCENARIO.get(
        escenario,
        CAMARAS_DISPONIBLES_POR_ESCENARIO["pueblo"],
    )
    clave = re.sub(r"\s+", "_", str(camara_raw or "plano_general").strip().lower())
    if clave in validas:
        return clave

    alias_cam = {
        "abierto": "plano_general",
        "panoramica": "plano_general",
        "cenital": "esquina_alta",
        "angulo_alto": "esquina_alta",
        "alta": "esquina_alta",
        "angulo_bajo": "lateral_bajo",
        "bajo": "lateral_bajo",
        "lateral": "lateral_bajo",
        "inverso": "contraplano",
        "reverso": "contraplano",
        "puerta": "entrada",
        "plano_medio": "medio",
        "conversacion": "medio",
        "close_up": "primer_plano",
        "cara": "primer_plano",
        "contrapicado": "espalda",
        "tension": "espalda",
        "mostrador": "frontal_mostrador",
    }
    mapeada = alias_cam.get(clave, clave)
    if mapeada in validas:
        return mapeada

    # Si pidió frontal_mostrador o un ángulo específico de otro escenario, usar el ángulo emblemático local
    for candidato in ("frontal_mostrador", "fuente", "chiringuito", "cama", "camilla", "salon_sofa", "pizarra", "porteria", "acera", "paso_cebra", "plano_general"):
        if candidato in validas:
            return candidato
    return "medio"


def normalizar_movimiento_camara(mov_raw: object) -> str:
    clave = re.sub(r"\s+", "_", str(mov_raw or "fijo").strip().lower())
    alias_mov = {
        "seguimiento": "follow",
        "seguir": "follow",
        "seguimiento_suave": "follow",
        "zoom_rapido": "zoom_dramatico",
        "punch_in": "zoom_dramatico",
        "whip_pan": "paneo_rapido",
        "barrido": "paneo_rapido",
        "temblor": "shake",
        "impacto": "shake",
        "estatico": "fijo",
    }
    norm = alias_mov.get(clave, clave)
    return norm if norm in MOVIMIENTOS_VALIDOS else "fijo"


def normalizar_accion_personaje(acc_raw: object) -> str:
    clave = re.sub(r"\s+", "_", str(acc_raw or "hablar").strip().lower())
    alias_acc = {
        "correr": "correr_a",
        "ir_a": "caminar_a",
        "andar_a": "caminar_a",
        "girar": "girar_hacia",
        "mirar_a": "girar_hacia",
        "mirar_hacia": "girar_hacia",
        "huir": "correr_a",
        "chutar": "patear",
        "sorprenderse": "asustarse",
        "susto": "asustarse",
        "espantarse": "asustarse",
        "alegrarse": "celebrar",
        "festejar": "celebrar",
        "dudar": "pensar",
        "reflexionar": "pensar",
        "enfadarse": "cruzar_brazos",
        "serio": "cruzar_brazos",
        "brazos_cruzados": "cruzar_brazos",
        "buscar": "mirar_lados",
        "sospechar": "mirar_lados",
        "mirar_alrededor": "mirar_lados",
        "apuntar": "senalar",
        "señalar": "senalar",
        "apuntar_lado": "senalar_lado",
        "señalar_lado": "senalar_lado",
        "quieto": "idle",
        "esperar": "idle",
        "respirar": "idle",
    }
    norm = alias_acc.get(clave, clave)
    return norm if norm in ACCIONES_PERSONAJE_VALIDAS else "hablar"


def normalizar_posicion_suelo(pos_raw: object, escenario: str, respaldo_x: float = 0.0) -> list[float]:
    if isinstance(pos_raw, str) and pos_raw.strip():
        return resolver_waypoint_escenario(escenario, pos_raw)
    if isinstance(pos_raw, (list, tuple)) and len(pos_raw) >= 2:
        return resolver_waypoint_escenario(escenario, pos_raw)
    return resolver_waypoint_escenario(escenario, [respaldo_x, 0.0, 0.0])


def separar_posiciones_cercanas(actores: list[dict], escenario: str, dist_min: float = 0.65) -> None:
    """Evita que dos personajes arranquen solapados en el mismo punto exacto."""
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

        # Fallback seguro a 'pueblo' si propone un escenario inexistente
        escenario = resolver_nombre_escenario(raw.get("escenario"), respaldo="pueblo")
        waypoints_esc = WAYPOINTS_POR_ESCENARIO.get(escenario, WAYPOINTS_POR_ESCENARIO["pueblo"])

        camara = normalizar_camara_escenario(raw.get("camara"), escenario)
        movimiento = normalizar_movimiento_camara(raw.get("movimiento"))

        # Sanitizar personajes principales
        personajes_in = raw.get("personajes")
        if not isinstance(personajes_in, list) or not personajes_in:
            personajes_in = [{"nombre": "protagonista", "accion": "hablar", "emocion": "sorprendido"}]

        personajes_out: list[dict] = []
        destinos_pendientes: list[tuple[dict, object]] = []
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
                acc_norm = normalizar_nombre_accesorio(p_raw.get("accesorio"))
                if acc_norm is None and p_raw.get("usar_gorra"):
                    acc_norm = "gorra"
                pelo_val = bool(p_raw.get("pelo", acc_norm != "gorra"))
                if acc_norm == "gorra":
                    pelo_val = False
                registro_apariencia[nombre_p] = {
                    "pelo": pelo_val,
                    "accesorio": acc_norm,
                    "materiales": {
                        "mat_piel": normalizar_hex(mats_in.get("mat_piel"), paleta_base["mat_piel"]),
                        "mat_camiseta": normalizar_hex(mats_in.get("mat_camiseta"), paleta_base["mat_camiseta"]),
                        "mat_pantalon": normalizar_hex(mats_in.get("mat_pantalon"), paleta_base["mat_pantalon"]),
                        "mat_pelo": normalizar_hex(mats_in.get("mat_pelo"), paleta_base["mat_pelo"]),
                        "mat_accesorio": normalizar_hex(mats_in.get("mat_accesorio"), paleta_base["mat_accesorio"]),
                    },
                }

            apariencia = registro_apariencia[nombre_p]
            accion = normalizar_accion_personaje(p_raw.get("accion"))

            emocion = str(p_raw.get("emocion") or "neutral").strip().lower()
            if emocion not in EMOCIONES_VALIDAS:
                emocion = "neutral"

            offset_x_defecto = -0.60 if idx_p == 0 else (0.65 if idx_p == 1 else 0.0)
            wp_in = p_raw.get("waypoint")
            if isinstance(wp_in, str) and wp_in.strip().lower() not in ("", "ninguno", "none", "null"):
                posicion = resolver_waypoint_escenario(escenario, wp_in, respaldo_clave="centro")
            elif p_raw.get("posicion") is not None:
                posicion = normalizar_posicion_suelo(p_raw.get("posicion"), escenario, respaldo_x=offset_x_defecto)
            else:
                wp_def = "centro" if idx_p == 0 else ("derecha" if "derecha" in waypoints_esc else "centro")
                posicion = resolver_waypoint_escenario(escenario, wp_def)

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

            p_dict: dict = {
                "nombre": nombre_p,
                "posicion": posicion,
                "rotacion_z": rot_z,
                "accion": accion,
                "emocion": emocion,
                "pelo": apariencia["pelo"],
                "accesorio": apariencia["accesorio"],
                "materiales": mat_salida,
            }

            # Prop opcional en mano o mochila (fallback seguro a None si no existe)
            prop_mano_norm = normalizar_nombre_prop(p_raw.get("prop_mano"))
            if prop_mano_norm in PROPS_MANO_VALIDOS:
                p_dict["prop_mano"] = prop_mano_norm
                if prop_mano_norm == "cartel_texto":
                    txt_c = limpiar_texto_hablado(str(p_raw.get("texto_cartel") or "VIP"))[:14]
                    if txt_c:
                        p_dict["texto_cartel"] = txt_c

            destinos_pendientes.append((p_dict, p_raw.get("destino")))
            personajes_out.append(p_dict)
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

        # Sanitizar props de ambiente en el escenario (fallback seguro ignorando nombres inexistentes)
        props_esc_out: list[dict] = []
        props_esc_in = raw.get("props_escena")
        if isinstance(props_esc_in, list):
            for pr_raw in props_esc_in[:3]:
                if not isinstance(pr_raw, dict):
                    continue
                tipo_pr = normalizar_nombre_prop(pr_raw.get("tipo"))
                if tipo_pr is None:
                    continue
                pos_pr = resolver_waypoint_escenario(
                    escenario,
                    pr_raw.get("waypoint") or pr_raw.get("posicion") or "derecha",
                    respaldo_clave="derecha",
                )
                item_pr: dict = {
                    "tipo": tipo_pr,
                    "posicion": pos_pr,
                }
                try:
                    item_pr["rotacion_z"] = round(float(pr_raw.get("rotacion_z", 0.0)), 1)
                except (TypeError, ValueError):
                    item_pr["rotacion_z"] = 0.0
                if tipo_pr == "cartel_texto" and pr_raw.get("texto"):
                    item_pr["texto"] = limpiar_texto_hablado(str(pr_raw["texto"]))[:14]
                props_esc_out.append(item_pr)
                nombres_validos_enfoque.add(tipo_pr)

        if escenario == "campo_futbol":
            nombres_validos_enfoque.add("pelota_futbol")

        # Resolver y validar 'destino' de locomoción para cada personaje con fallback seguro
        for p_dict, dest_raw in destinos_pendientes:
            acc_p = p_dict["accion"]
            dest_str = re.sub(r"\s+", "_", str(dest_raw or "").strip().lower())
            if dest_str in ("", "ninguno", "none", "null"):
                dest_str = ""

            if acc_p in ("caminar_a", "correr_a", "girar_hacia", "perseguir") or (acc_p == "saltar" and dest_str):
                if dest_str == "camara" or dest_str in nombres_validos_enfoque:
                    if dest_str != p_dict["nombre"]:
                        p_dict["destino"] = dest_str
                elif dest_str in waypoints_esc:
                    p_dict["destino"] = dest_str
                else:
                    # Fallback seguro: elegir un waypoint válido del escenario distinto al punto actual
                    pos_act = p_dict["posicion"]
                    candidatos_wp = [
                        k for k, c in waypoints_esc.items()
                        if math.hypot(c[0] - pos_act[0], c[1] - pos_act[1]) > 0.95
                    ]
                    if acc_p == "perseguir":
                        otros = [n for n in nombres_validos_enfoque if n != p_dict["nombre"]]
                        p_dict["destino"] = otros[0] if otros else (candidatos_wp[0] if candidatos_wp else "fondo")
                    elif acc_p == "girar_hacia":
                        otros = [n for n in nombres_validos_enfoque if n != p_dict["nombre"]]
                        p_dict["destino"] = otros[0] if otros else "camara"
                    else:
                        p_dict["destino"] = candidatos_wp[0] if candidatos_wp else "fondo"

        # Sanitizar tipo de voz y hablante (intercalado narrador / personaje)
        tipo_voz_raw = str(raw.get("tipo_voz") or "narrador").strip().lower()
        tipo_voz = "personaje" if tipo_voz_raw in ("personaje", "dialogo", "diálogo", "character") else "narrador"
        hablante_raw = re.sub(r"\s+", "_", str(raw.get("hablante") or "").strip().lower())
        hablante = ""
        if tipo_voz == "personaje":
            if hablante_raw in nombres_validos_enfoque:
                hablante = hablante_raw
            elif hablante_raw and hablante_raw not in ("narrador", "none", "null"):
                hablante = hablante_raw
            elif personajes_out:
                hablante = personajes_out[0]["nombre"]

        # Estimación preliminar de duración (generar_voces.py la ajustará al milisegundo real del TTS)
        palabras_escena = max(1, len(texto.split()))
        duracion_estimada = round(max(1.8, palabras_escena / 3.2 + 0.15), 2)

        enfoque_raw = re.sub(r"\s+", "_", str(raw.get("enfoque") or "").strip().lower())
        enfoque_final = enfoque_raw if enfoque_raw in nombres_validos_enfoque else (hablante or personajes_out[0]["nombre"])

        escena_obj: dict = {
            "id": f"escena_{len(escenas_limpias) + 1}",
            "texto": texto,
            "tipo_voz": tipo_voz,
            "escenario": escenario,
            "camara": camara,
            "enfoque": enfoque_final,
            "movimiento": movimiento,
            "duracion": duracion_estimada,
            "personajes": personajes_out,
        }
        if hablante:
            escena_obj["hablante"] = hablante

        # Sanitizar secuencia multicámara opcional ('planos_camara')
        planos_in = raw.get("planos_camara")
        if isinstance(planos_in, list) and len(planos_in) >= 2:
            planos_out: list[dict] = []
            for idx_pl, pl_raw in enumerate(planos_in[:3]):
                if not isinstance(pl_raw, dict):
                    continue
                cam_pl = normalizar_camara_escenario(pl_raw.get("camara"), escenario)
                trans_pl = str(pl_raw.get("transicion") or "corte").strip().lower()
                if trans_pl not in ("corte", "suave"):
                    trans_pl = "corte"
                try:
                    t_pl = float(pl_raw.get("t", idx_pl / float(len(planos_in[:3]))))
                except (TypeError, ValueError):
                    t_pl = idx_pl / float(len(planos_in[:3]))
                t_pl = round(0.0 if idx_pl == 0 else max(0.20, min(0.78, t_pl)), 2)

                enf_pl_raw = re.sub(r"\s+", "_", str(pl_raw.get("enfoque") or "").strip().lower())
                enf_pl = enf_pl_raw if enf_pl_raw in nombres_validos_enfoque else enfoque_final
                mov_pl = normalizar_movimiento_camara(pl_raw.get("movimiento") or movimiento)

                planos_out.append(
                    {
                        "camara": cam_pl,
                        "t": t_pl,
                        "transicion": "corte" if idx_pl == 0 else trans_pl,
                        "enfoque": enf_pl,
                        "movimiento": mov_pl,
                    }
                )
            if len(planos_out) >= 2:
                escena_obj["planos_camara"] = planos_out
                escena_obj["camara"] = planos_out[0]["camara"]

        if props_esc_out:
            escena_obj["props_escena"] = props_esc_out

        if mascotas_out:
            escena_obj["mascotas"] = mascotas_out

        # Pelota de fútbol opcional exclusivamente en campo_futbol
        if escenario == "campo_futbol":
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
    modelo_fallback = os.environ.get("GEMINI_FALLBACK_MODEL", "").strip()
    cascada: list[str] = []
    if modelo_preferido:
        cascada.append(modelo_preferido)
    if modelo_fallback and modelo_fallback not in cascada:
        cascada.append(modelo_fallback)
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
        "quota",
        "daily limit",
        "limit exceeded",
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

    guia_escenarios = "\n".join(
        f"   - `{esc}` -> waypoints: {', '.join(WAYPOINTS_POR_ESCENARIO[esc].keys())} | "
        f"cámaras: {', '.join(CAMARAS_DISPONIBLES_POR_ESCENARIO[esc])}"
        for esc in ESCENARIOS_VALIDOS
    )

    prompt = f"""Crea un paquete completo 100% original para un YouTube Short 3D de Roblox renderizado en Blender.

REFERENCIAS VIRALES DE INSPIRACIÓN (analiza el gancho y el ritmo, PROHIBIDO copiar ninguna literal):
{bloque_tendencias}

HISTORIAL DE HISTORIAS YA PUBLICADAS (PROHIBIDO repetir estas premisas, reglas, conflictos o giros):
{bloque_historial}

ENFOQUE CREATIVO PARA HOY (asegura máxima variedad entre vídeos):
- Tipo de historia sugerido: {formato_hoy['nombre']} — {formato_hoy['descripcion']}
- Combinación de escenarios sugerida (usa entre 3 y 6 escenarios distintos): {', '.join(formato_hoy['escenarios_sugeridos'])}
- Mascota: {nota_mascota}

REGLAS TÉCNICAS ESTRICTAS DEL MOTOR 3D (`guion.json` para `render_blender.py`):
1. DURACIÓN OBJETIVO (35 a 55 segundos) Y RITMO NARRADOR + DIÁLOGOS:
   - Genera entre **12 y 15 escenas** dinámicas.
   - **INTERCALA** narración rápida en tercera persona (`tipo_voz: "narrador"`) con **3 a 5 frases cortas, graciosas o dramáticas dichas directamente por los personajes** (`tipo_voz: "personaje"` + `hablante: "<nombre_del_personaje>"`).
   - Ejemplo de ritmo ideal:
     * Escena A (`tipo_voz: "narrador"`): "Un ladrón entra corriendo al banco..."
     * Escena B (`tipo_voz: "personaje"`, `hablante: "ladron"`): "¡Todo el dinero para mí!"
   - La suma del campo `texto` de todas las escenas DEBE tener **entre 120 y 158 palabras en total** (8 a 14 palabras en escenas de narrador; 3 a 10 palabras en escenas de personaje). Con Gemini TTS ágil (o respaldo `edge-tts`), esto produce un Short de ~38 a 50 segundos.
   - `texto` contiene ÚNICAMENTE lo que se dice en español natural: sin emojis, sin nombres con dos puntos ("Juan:"), sin comillas, sin corchetes ni acotaciones.
   - En las escenas de `tipo_voz: "personaje"`, usa `enfoque` en el personaje que habla (preferiblemente `primer_plano` o `medio` con emoción expresiva y `accion` como `hablar`, `gesticular`, `asustarse`, `celebrar` o `senalar`).

2. LOS 12 ESCENARIOS PERMITIDOS, SUS WAYPOINTS TRANSITABLES Y SUS ÁNGULOS DE CÁMARA:
{guia_escenarios}

3. CÁMARAS MÚLTIPLES Y MODOS DINÁMICOS (máximo dinamismo visual):
   - `camara`: alterna activamente entre planos generales (`plano_general`, `esquina_alta` para lucir el escenario y el pueblo en 9:16), planos medios (`medio`, `entrada`, `contraplano`, `frontal_mostrador`, `boveda`, `fuente`, `pasillo_celdas`, `comedor`, `patio`, `chiringuito`, `orilla_mar`, `escalera`, `galeria_alta`, etc.) y primeros planos/tensión (`primer_plano`, `espalda`, `lateral_bajo`). Evita repetir el mismo tipo de plano en escenas consecutivas.
   - `planos_camara`: en **3 a 5 escenas clave** (persecuciones, entradas o giros dramáticos), incluye una lista de 2 o 3 planos (`t: 0.0` y `t: 0.45`..`0.65`) con `transicion: "corte"` o `"suave"` para alternar ángulos dentro de la misma escena.
   - `movimiento`: varía entre `zoom_in`, `zoom_out`, `paneo_izq`, `paneo_der`, `follow` (seguimiento suave cuando un personaje camina o corre), `zoom_dramatico` (punch-in rápido en revelaciones), `paneo_rapido`, `shake` (impacto/tensión) y solo ocasionalmente `fijo`.
   - `enfoque`: el `nombre` exacto del personaje, mascota, prop o `"pelota_futbol"`.

4. LOCOMOCIÓN REAL POR WAYPOINTS, ACCESORIOS Y PROPS 3D:
   - Sitúa a cada personaje indicando un `waypoint` válido del escenario (ej. `"entrada"`, `"centro"`, `"mostrador"`, `"boveda"`, `"celdas"`, `"chiringuito"`, `"escalera"`) o `posicion: [x, y, 0.0]`.
   - `accion`: da mucha vida y variedad a los personajes según lo que ocurre en cada frase (**EVITA repetir la misma pose en escenas consecutivas** para el mismo personaje):
     * Gestos y actuaciones expresivas:
       - `hablar`: hablar con gestos naturales de manos y cabeza.
       - `gesticular`: explicar o discutir con energía (movimientos amplios de brazos y cabeza).
       - `senalar`: señalar hacia delante (acusar, mostrar algo o dar indicaciones).
       - `senalar_lado`: señalar hacia un lateral (mostrar una puerta, pista u otro personaje).
       - `asustarse`: respingo, paso atrás y brazos arriba defensivos (sustos, sorpresas o peligro).
       - `celebrar`: pequeños saltos alegres con brazos arriba en V (victoria, humor o buena noticia).
       - `pensar`: mano a la barbilla/cabeza con inclinación de duda (misterio, plan o reflexión).
       - `cruzar_brazos`: brazos cruzados con postura firme (enfado, sospecha o actitud seria).
       - `mirar_lados`: girar cabeza y torso buscando o desconfiando.
       - `saludar`: saludar agitando la mano (presentaciones o despedidas).
       - `idle`: respiración y balanceo suave para personajes secundarios que escuchan o esperan sin quedarse rígidos.
       - `saltar` / `patear`: salto vertical/con destino o disparo al balón en `campo_futbol`.
     * **Desplazamientos reales** indicando `destino`:
       - `caminar_a` + `destino` (waypoint del escenario, ej. `"mostrador"`, `"fuente"`, `"escalera"`).
       - `correr_a` + `destino` (carrera rápida a 24 FPS hacia un waypoint, ideal con cámara `follow`).
       - `girar_hacia` + `destino` (nombre de otro personaje, `"camara"` o un waypoint).
       - `perseguir` + `destino` (nombre de otro personaje o mascota en movimiento).
   - `accesorio`: mantén consistente para cada personaje uno de: `"ninguno"`, `"gorra"`, `"gafas"`, `"corona"` o `"auriculares"`.
   - `prop_mano` (opcional, para llevar objetos en la mano o mochila a la espalda) y `props_escena` (0 a 2 objetos colocados en waypoints del escenario): usa SOLO estos 17 props válidos: `{', '.join(PROPS_VALIDOS)}` (si usas `cartel_texto`, añade `texto_cartel` o `texto` corto como `"¡AYUDA!"` o `"VIP"`).
   - Mantén el mismo `nombre` en minúsculas sin espacios y los mismos colores HEX (`#RRGGBB`) de `materiales` para cada personaje durante todo el vídeo.
   - `emocion`: SOLO `feliz`, `sorprendido`, `enfadado` o `neutral`.

5. ELEMENTOS OPCIONALES:
   - `mascotas`: perros opcionales (`[]` si no hay) con `animacion` en `quieto`, `caminar` o `mover_cola`.
   - `usar_pelota_futbol` + `pelota_futbol`: SOLO en `campo_futbol`. En otros escenarios pon `usar_pelota_futbol: false`.
   - `vecinos`: opcional en `gran_calle` (hasta 4 vecinos).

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
