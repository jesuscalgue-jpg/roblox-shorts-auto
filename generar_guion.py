import datetime
import json
import math
import os
import random
import re
import sys
import time
import traceback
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

MIN_ESCENAS = 18
MAX_ESCENAS = 30
OBJETIVO_MIN_ESCENAS = 22
OBJETIVO_MAX_ESCENAS = 28
MIN_PALABRAS_TOTALES = 205
MAX_PALABRAS_TOTALES = 300

ESCENARIOS_CON_MULTITUD = (
    "pueblo",
    "gran_calle",
    "parque",
    "playa",
    "campo_futbol",
)

MAX_HISTORIAL_GUARDADO = 250
MAX_HISTORIAL_EN_PROMPT = 60

# Cascada de modelos actuales en google-genai para evitar bloqueos por saturación (503 / 429)
MODELOS_GUION_DEFAULT = (
    "gemini-4-hydrogen",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
    "gemma-4-31b-it",
)

TIMEOUT_INTENTO_SEG = int(os.environ.get("GEMINI_TIMEOUT_SEC", "150"))
ESPERA_REINTENTO_503_SEG = 25
MAX_TIEMPO_TOTAL_GUION_SEG = 600

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL_FALLBACK = "openai/gpt-oss-120b"
GROQ_MODELS_FALLBACK = (
    GROQ_MODEL_FALLBACK,
    "openai/gpt-oss-20b",
)
GROQ_TIMEOUT_SEG = 120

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
    "En este pueblo está prohibido decir la palabra NO, y hoy el profesor nos puso una trampa en clase",
    "En este pueblo nadie puede mirar hacia arriba nunca, hasta que cayó una llave dorada frente al banco",
    "En este pueblo está prohibido correr, pero mi perro se escapó con el maletín del alcalde por la calle",
    "En este pueblo quien toque el suelo rojo va directo a prisión, y hoy pintaron toda la plaza",
    "En este pueblo nadie puede reírse en público, y contrataron al payaso más absurdo en el parque",
    "En este pueblo todos deben caminar hacia atrás los martes, hasta que sonó la alarma de la bóveda",
    "En este pueblo está prohibido cerrar las puertas con llave, y alguien dejó una caja brillante en mi cuarto",
    "En este pueblo nadie puede hablar más de tres segundos seguidos, salvo quien tenga la corona dorada",
    "En este pueblo es ilegal perder un partido de fútbol, y nuestro portero se durmió en el último minuto",
    "En este pueblo todo cuesta exactamente una moneda, hasta que un desconocido compró la mansión entera",
    "En este pueblo está prohibido llevar mochilas azules, y justo hoy me tocó vigilar la entrada del colegio",
    "En este pueblo nadie puede pisar la arena de la playa después de las cinco, pero vimos un cofre abierto",
]

FORMATOS_HISTORIA = [
    {
        "nombre": "Regla absurda y caos en el Gran Banco",
        "descripcion": (
            "En este pueblo existe una norma ridícula que complica ir al banco; alguien la rompe frente a todos, "
            "se desata una persecución multitudinaria por la gran calle y un giro final resignifica la norma."
        ),
        "escenarios_sugeridos": ["pueblo", "banco", "gran_calle", "mansion", "parque"],
    },
    {
        "nombre": "Prohibición imposible y juicio en la Prisión",
        "descripcion": (
            "En este pueblo cualquier despiste con una regla absurda te manda a la prisión; el protagonista "
            "la incumple sin querer, media calle acaba implicada y el giro final revela por qué existía la ley."
        ),
        "escenarios_sugeridos": ["gran_calle", "pueblo", "prision", "banco", "parque"],
    },
    {
        "nombre": "Ley del Alcalde en la Mansión",
        "descripcion": (
            "En este pueblo el anfitrión con corona impone una prohibición extraña a todos los vecinos; "
            "cuando alguien la rompe en plena plaza, terminan en la mansión descubriendo el secreto real."
        ),
        "escenarios_sugeridos": ["pueblo", "parque", "tienda", "mansion", "gran_calle"],
    },
    {
        "nombre": "Fenómeno raro en la Playa y el Chiringuito",
        "descripcion": (
            "En este pueblo ocurre un fenómeno o prohibición rarísima cada día en la playa y el parque; "
            "un cabezota desafía la regla frente a todos los bañistas y destapa un giro cómico inesperado."
        ),
        "escenarios_sugeridos": ["playa", "pueblo", "parque", "tienda", "gran_calle"],
    },
    {
        "nombre": "Norma cotidiana extrema en la Gran Calle y la Plaza",
        "descripcion": (
            "En este pueblo todos los vecinos cumplen a rajatabla una regla física o verbal disparatada; "
            "un pequeño accidente en cadena provoca el pánico general hasta un plot twist brillante."
        ),
        "escenarios_sugeridos": ["pueblo", "gran_calle", "parque", "tienda", "banco"],
    },
    {
        "nombre": "Prohibición escolar que invade todo el pueblo",
        "descripcion": (
            "En este pueblo una regla absurda empieza afectando a vecinos y alumnos del colegio, "
            "escala hasta el parque y el campo de fútbol con multitudes mirando y cierra con giro épico."
        ),
        "escenarios_sugeridos": ["pueblo", "colegio", "parque", "campo_futbol", "gran_calle"],
    },
    {
        "nombre": "Regla imposible en pleno Partido del Pueblo",
        "descripcion": (
            "En este pueblo hay una condición ridícula que nadie puede romper ni siquiera jugando al fútbol; "
            "cuando ocurre en plena final con gradas y vecinos, pasa por el hospital y acaba con giro cómico."
        ),
        "escenarios_sugeridos": ["pueblo", "campo_futbol", "hospital", "parque", "playa"],
    },
    {
        "nombre": "El perro que rompió la ley sagrada del pueblo",
        "descripcion": (
            "En este pueblo todos obedecen una prohibición rarísima, pero un perro travieso hace justo lo prohibido "
            "en la fuente del parque, arrastrando a vecinos, guardias y tienda hacia un giro inolvidable."
        ),
        "escenarios_sugeridos": ["parque", "pueblo", "gran_calle", "tienda", "mansion"],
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
    {
        "mat_piel": "#D2996C",
        "mat_camiseta": "#F97316",
        "mat_pantalon": "#1E3A8A",
        "mat_pelo": "#292524",
        "mat_accesorio": "#EC4899",
    },
    {
        "mat_piel": "#F4C99E",
        "mat_camiseta": "#EAB308",
        "mat_pantalon": "#1F2937",
        "mat_pelo": "#5C3A21",
        "mat_accesorio": "#0EA5E9",
    },
]

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {
            "type": "string",
            "description": (
                "Título corto, muy llamativo y COMPLETO en español (máximo 5 a 7 palabras, "
                "sin frases cortadas ni puntos suspensivos truncados, SIN #Shorts en el título)."
            ),
        },
        "description": {
            "type": "string",
            "description": (
                "Descripción breve y atractiva en español para YouTube Shorts que incluya #Shorts y 3-4 hashtags más."
            ),
        },
        "tags": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Lista de 10 a 15 etiquetas relevantes en español sin el símbolo #.",
        },
        "premisa": {
            "type": "string",
            "description": (
                "Resumen conciso en una sola frase de la regla del pueblo, el conflicto y el giro final, "
                "para registrar en historial_temas.json y no repetir historias."
            ),
        },
        "escenas": {
            "type": "array",
            "description": (
                "Lista ordenada de entre 22 y 28 escenas 3D modulares divididas en 4 actos sin relleno. "
                "La suma de 'texto' de todas las escenas debe tener entre 225 y 290 palabras (máximo 300 palabras) "
                "para durar entre 1:40 y 1:55 (siempre por debajo de 2:00)."
            ),
            "items": {
                "type": "object",
                "properties": {
                    "texto": {
                        "type": "string",
                        "description": (
                            "Narración ágil en tercera persona (8 a 14 palabras) o frase corta, graciosa, exagerada "
                            "o dramática dicha directamente por un personaje (3 a 10 palabras), en español natural, "
                            "PROHIBIDO mencionar la palabra 'Roblox', sin emojis, sin corchetes, sin comillas ni prefijos tipo 'Juan:'. "
                            "La escena 1 debe empezar literalmente con 'En este pueblo'."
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
                            "Opcional (úsalo en 5-8 escenas clave): lista de 2 o 3 puntos de vista para alternar "
                            "planos abiertos de multitud y planos cercanos dentro de la misma escena con 't' en [0.0..0.75] "
                            "y transicion 'corte' o 'suave'."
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
                        "description": (
                            "Lista de personajes principales activos en la escena: usa de 2 a 4 personajes en la mayoría "
                            "de escenas para que el pueblo se sienta vivo y acompañado."
                        ),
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
                    "cantidad_vecinos": {
                        "type": "integer",
                        "description": (
                            "Opcional (recomendado 3 a 6 en exteriores como pueblo, gran_calle, parque, playa o campo_futbol): "
                            "número de habitantes secundarios de fondo para dar vida y multitud al escenario."
                        ),
                    },
                    "vecinos": {
                        "type": "array",
                        "description": (
                            "Lista opcional de 3 a 6 vecinos/habitantes secundarios en pantalla (especialmente en exteriores: "
                            "pueblo, gran_calle, parque, playa, campo_futbol) para mostrar multitudes y reacciones colectivas."
                        ),
                        "items": {
                            "type": "object",
                            "properties": {
                                "nombre": {"type": "string"},
                                "accion": {
                                    "type": "string",
                                    "description": (
                                        "Acción del vecino secundario (ej. saludar, hablar, caminar, mirar_lados, "
                                        "asustarse, celebrar, gesticular, senalar, cruzar_brazos, idle)."
                                    ),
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
    # Prohibición estricta: nunca mencionar "Roblox" en el texto narrado ni en el gancho
    texto = re.sub(r"\s+de\s+roblox\b", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\s+en\s+roblox\b", "", texto, flags=re.IGNORECASE)
    texto = re.sub(r"\broblox\b", "", texto, flags=re.IGNORECASE)
    lineas = [" ".join(linea.split()) for linea in texto.splitlines()]
    lineas = [linea for linea in lineas if linea]
    limpio = " ".join(lineas).strip()
    limpio = re.sub(r"\s+([,.;:!?])", r"\1", limpio)
    return " ".join(limpio.split()).strip()


def asegurar_gancho_en_este_pueblo(texto_escena_1: str) -> str:
    """Garantiza que la escena 1 arranque siempre literalmente con 'En este pueblo' (sin 'de Roblox')."""
    limpio = limpiar_texto_hablado(texto_escena_1)
    limpio = re.sub(r"^[¡!¿?\s\-—]+", "", limpio).strip()
    m = re.match(r"^en\s+este\s+pueblo\b[,:\s]*(.*)$", limpio, flags=re.IGNORECASE)
    if m:
        resto = m.group(1).strip()
        resto = re.sub(r"^de\s+roblox\b[,:\s]*", "", resto, flags=re.IGNORECASE).strip()
        return f"En este pueblo {resto}".strip() if resto else "En este pueblo nadie puede romper la regla secreta."
    if not limpio:
        return "En este pueblo nadie puede romper la regla secreta."
    primera_minus = limpio[0].lower() + limpio[1:] if len(limpio) > 1 else limpio.lower()
    return f"En este pueblo {primera_minus}"


def limpiar_titulo_short(titulo_raw: str) -> str:
    """Normaliza el título para que sea corto, completo (5-7 palabras ideal, máx 9 palabras) y sin '#Shorts'."""
    t = str(titulo_raw or "").strip()
    # Quitar hashtags del título (#Shorts va en description)
    t = re.sub(r"#\S+", "", t).strip()
    # Quitar comillas o adornos y espacios dobles
    t = t.replace('"', "").replace("“", "").replace("”", "").replace("*", "")
    t = " ".join(t.split()).strip(" -—|,;:")
    # Evitar finales truncados con puntos suspensivos seguidos de palabra suelta o vacíos
    t = re.sub(r"\.{2,}\s*$", "", t).strip()
    palabras = t.split()
    if len(palabras) > 9:
        stopwords_fin = {"de", "del", "la", "el", "los", "las", "y", "o", "en", "con", "por", "para", "que", "a", "un", "una"}
        recorte = palabras[:8]
        while len(recorte) > 5 and recorte[-1].lower().strip("¡!¿?,.:;") in stopwords_fin:
            recorte.pop()
        t = " ".join(recorte).rstrip(",;:")
    return t


def recortar_escenas_exceso_palabras(escenas: list[dict], max_palabras: int = MAX_PALABRAS_TOTALES) -> list[dict]:
    """
    Control de seguridad para nunca superar ~300 palabras (~1:58 en Shorts):
    si el guion supera max_palabras, elimina las escenas menos esenciales de la zona
    media manteniendo intactos el inicio (Acto 1: escenas 1-4) y el desenlace
    (Acto 4: giro final, remate y CTA en las últimas 5 escenas).
    """
    if not escenas:
        return escenas

    def _contar(lista: list[dict]) -> int:
        return sum(len(str(e.get("texto", "")).split()) for e in lista)

    if _contar(escenas) <= max_palabras:
        return escenas

    protegidas_inicio = min(4, len(escenas))
    protegidas_final = min(5, max(0, len(escenas) - protegidas_inicio))
    trabajo = list(escenas)

    while _contar(trabajo) > max_palabras and len(trabajo) > max(16, protegidas_inicio + protegidas_final):
        fin_medio = len(trabajo) - protegidas_final
        if fin_medio <= protegidas_inicio:
            break

        total_dialogos = sum(1 for e in trabajo if e.get("tipo_voz") == "personaje")

        mejor_idx = None
        mejor_score = -1e9
        for idx in range(protegidas_inicio, fin_medio):
            esc = trabajo[idx]
            palabras_e = len(str(esc.get("texto", "")).split())
            es_dialogo = esc.get("tipo_voz") == "personaje"
            mismo_esc_prev = idx > 0 and esc.get("escenario") == trabajo[idx - 1].get("escenario")
            mismo_esc_next = (idx + 1 < len(trabajo)) and esc.get("escenario") == trabajo[idx + 1].get("escenario")

            score = float(palabras_e)
            if mismo_esc_prev and mismo_esc_next:
                score += 12.0
            elif mismo_esc_prev or mismo_esc_next:
                score += 6.0
            if es_dialogo and total_dialogos <= 6:
                score -= 20.0
            elif es_dialogo:
                score -= 5.0
            if not esc.get("planos_camara"):
                score += 2.0

            if score > mejor_score:
                mejor_score = score
                mejor_idx = idx

        if mejor_idx is None:
            break
        eliminada = trabajo.pop(mejor_idx)
        print(
            f"  [CONTROL DURACIÓN] Recortada escena intermedia ({eliminada.get('escenario')}, "
            f"{len(str(eliminada.get('texto', '')).split())} palabras) para no superar {max_palabras} palabras."
        )

    if _contar(trabajo) > max_palabras:
        for idx in range(protegidas_inicio, max(protegidas_inicio, len(trabajo) - protegidas_final)):
            if _contar(trabajo) <= max_palabras:
                break
            palabras_esc = str(trabajo[idx].get("texto", "")).split()
            if trabajo[idx].get("tipo_voz") == "narrador" and len(palabras_esc) > 10:
                exceso = _contar(trabajo) - max_palabras
                nuevo_largo = max(9, len(palabras_esc) - min(4, exceso))
                trabajo[idx]["texto"] = " ".join(palabras_esc[:nuevo_largo]).rstrip(",;:") + "."
                p_cnt = len(trabajo[idx]["texto"].split())
                trabajo[idx]["duracion"] = round(max(1.8, p_cnt / 3.2 + 0.15), 2)

    for nuevo_i, esc in enumerate(trabajo, start=1):
        esc["id"] = f"escena_{nuevo_i}"

    return trabajo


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


def sanitizar_vecinos_escena(raw_escena: dict, escenario: str) -> int | bool | list[dict] | None:
    """
    Sanitiza el campo 'vecinos' (o 'cantidad_vecinos') siendo 100% compatible con
    resolver_vecinos_escena en render_blender.py (acepta bool, int o list[dict]).
    En exteriores y zonas públicas fomenta multitudes (3 a 6 vecinos) para dar vida al pueblo.
    """
    vecinos_in = raw_escena.get("vecinos")
    cant_in = raw_escena.get("cantidad_vecinos")

    if isinstance(vecinos_in, list) and vecinos_in:
        vecinos_limpios: list[dict] = []
        for idx_v, v_raw in enumerate(vecinos_in[:6]):
            if not isinstance(v_raw, dict):
                continue
            acc_v = normalizar_accion_personaje(v_raw.get("accion") or "saludar")
            if acc_v in ("perseguir", "caminar_a", "correr_a", "girar_hacia", "patear"):
                acc_v = "caminar" if acc_v in ("caminar_a", "correr_a", "perseguir") else "mirar_lados"
            emo_v = str(v_raw.get("emocion") or "sorprendido").strip().lower()
            if emo_v not in EMOCIONES_VALIDAS:
                emo_v = "neutral"
            nom_v = re.sub(
                r"\s+",
                "_",
                str(v_raw.get("nombre") or f"vecino_{idx_v + 1}").strip().lower(),
            ) or f"vecino_{idx_v + 1}"
            vecinos_limpios.append(
                {
                    "nombre": nom_v,
                    "accion": acc_v,
                    "emocion": emo_v,
                }
            )
        if vecinos_limpios:
            return vecinos_limpios

    if isinstance(vecinos_in, bool):
        if vecinos_in:
            return 4 if escenario == "gran_calle" else [
                {"nombre": f"vecino_{i + 1}", "accion": acc, "emocion": emo}
                for i, (acc, emo) in enumerate(
                    (("mirar_lados", "sorprendido"), ("hablar", "neutral"), ("saludar", "feliz"), ("gesticular", "sorprendido"))
                )
            ]
        return None

    if isinstance(vecinos_in, (int, float)) and int(vecinos_in) > 0:
        n_vec = max(1, min(6, int(vecinos_in)))
    elif isinstance(cant_in, (int, float)) and int(cant_in) > 0:
        n_vec = max(1, min(6, int(cant_in)))
    elif escenario in ESCENARIOS_CON_MULTITUD:
        n_vec = 4 if escenario in ("gran_calle", "pueblo", "parque") else 3
    else:
        return None

    if escenario == "gran_calle":
        return n_vec

    acciones_amb = ("mirar_lados", "hablar", "gesticular", "saludar", "cruzar_brazos", "asustarse")
    emociones_amb = ("sorprendido", "neutral", "feliz", "sorprendido", "enfadado", "sorprendido")
    return [
        {
            "nombre": f"vecino_{i + 1}",
            "accion": acciones_amb[i % len(acciones_amb)],
            "emocion": emociones_amb[i % len(emociones_amb)],
        }
        for i in range(n_vec)
    ]


def sanitizar_y_validar_escenas(escenas_raw: list[dict]) -> tuple[list[dict], str]:
    if not isinstance(escenas_raw, list) or len(escenas_raw) < MIN_ESCENAS:
        raise RuntimeError(
            f"La IA devolvió muy pocas escenas ({len(escenas_raw) if isinstance(escenas_raw, list) else 0}); "
            f"se requieren al menos {MIN_ESCENAS} (objetivo {OBJETIVO_MIN_ESCENAS}-{OBJETIVO_MAX_ESCENAS})."
        )

    escenas_recortadas = escenas_raw[:MAX_ESCENAS]
    registro_apariencia: dict[str, dict] = {}
    registro_mascotas: dict[str, dict] = {}
    escenas_limpias: list[dict] = []

    for idx_esc, raw in enumerate(escenas_recortadas, start=1):
        if not isinstance(raw, dict):
            continue

        if len(escenas_limpias) == 0:
            texto = asegurar_gancho_en_este_pueblo(str(raw.get("texto") or ""))
        else:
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

        offsets_x_def = (-1.15, 1.15, -0.38, 0.45)
        wps_defecto = ("centro", "derecha", "izquierda", "entrada")

        for idx_p, p_raw in enumerate(personajes_in[:4]):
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

            offset_x_defecto = offsets_x_def[idx_p % len(offsets_x_def)]
            wp_in = p_raw.get("waypoint")
            if isinstance(wp_in, str) and wp_in.strip().lower() not in ("", "ninguno", "none", "null"):
                posicion = resolver_waypoint_escenario(escenario, wp_in, respaldo_clave="centro")
            elif p_raw.get("posicion") is not None:
                posicion = normalizar_posicion_suelo(p_raw.get("posicion"), escenario, respaldo_x=offset_x_defecto)
            else:
                wp_cand = wps_defecto[idx_p % len(wps_defecto)]
                wp_def = wp_cand if wp_cand in waypoints_esc else "centro"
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

        # Vecinos / multitudes secundarias en exteriores y escenas públicas (compatible con render_blender.py)
        vecinos_sanitizados = sanitizar_vecinos_escena(raw, escenario)
        if vecinos_sanitizados is not None:
            escena_obj["vecinos"] = vecinos_sanitizados

        escenas_limpias.append(escena_obj)

    if len(escenas_limpias) < MIN_ESCENAS:
        raise RuntimeError(
            f"Quedaron solo {len(escenas_limpias)} escenas válidas tras sanitizar (mínimo {MIN_ESCENAS})."
        )

    # Control de seguridad: nunca superar ~300 palabras para quedar siempre por debajo de 1:58
    escenas_limpias = recortar_escenas_exceso_palabras(escenas_limpias, max_palabras=MAX_PALABRAS_TOTALES)
    # Reasegurar que la escena 1 empieza literalmente por 'En este pueblo'
    escenas_limpias[0]["texto"] = asegurar_gancho_en_este_pueblo(escenas_limpias[0]["texto"])

    guion_completo = " ".join(str(e["texto"]).strip() for e in escenas_limpias if str(e.get("texto", "")).strip()).strip()
    total_palabras = len(guion_completo.split())
    if total_palabras < MIN_PALABRAS_TOTALES or total_palabras > MAX_PALABRAS_TOTALES:
        raise RuntimeError(
            f"El guion tiene {total_palabras} palabras (rango objetivo para ~1:40-1:55: "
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


def es_error_503(exc: Exception) -> bool:
    texto = str(exc).lower()
    patrones = (
        "503",
        "service_unavailable",
        "unavailable",
        "high demand",
        "overloaded",
    )
    return any(p in texto for p in patrones)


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


def _procesar_respuesta_guion(texto_crudo: str, modelo: str, dur_modelo: float) -> dict:
    datos = extraer_json_respuesta(texto_crudo)
    escenas, guion_texto = sanitizar_y_validar_escenas(datos.get("escenas", []))

    titulo = limpiar_titulo_short(str(datos.get("title", "")))
    if not titulo:
        raise RuntimeError("El título generado está vacío.")

    descripcion = str(datos.get("description", "")).strip()
    if "#shorts" not in descripcion.lower():
        descripcion = f"{descripcion} #Shorts".strip()
    tags = [str(t).strip().lstrip("#") for t in datos.get("tags", []) if str(t).strip()]
    premisa = str(datos.get("premisa", "")).strip() or titulo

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


def generar_contenido_con_groq(
    groq_api_key: str,
    system_instruction: str,
    prompt: str,
) -> dict:
    system_groq = (
        f"{system_instruction} "
        "Responde únicamente con un objeto JSON válido que cumpla exactamente el esquema solicitado, "
        "sin texto extra ni bloques de código markdown. "
        "OBLIGATORIO en la raíz del JSON incluir EXACTAMENTE las 5 claves que lee el procesador: "
        "\"title\" (string corto 5-7 palabras sin #Shorts), "
        "\"description\" (string con #Shorts y hashtags), "
        "\"tags\" (lista de 10-15 strings sin #), "
        "\"premisa\" (string de 1 frase), y "
        "\"escenas\" (lista obligatoria de entre 22 y 28 objetos de escena). "
        "PROHIBIDO devolver solo \"title\", \"description\" y \"tags\" omitiendo \"escenas\" o \"premisa\"; "
        "y PROHIBIDO usar \"scenes\" en lugar de \"escenas\" o traducir las claves de las escenas al inglés. "
        "Cada objeto dentro de \"escenas\" debe incluir obligatoriamente las claves exactas en español: "
        "\"texto\", \"tipo_voz\" (\"narrador\" o \"personaje\"), \"escenario\", \"camara\", "
        "\"enfoque\", \"movimiento\" y \"personajes\" (lista de 2 a 4 objetos con \"nombre\", "
        "\"rotacion_z\", \"accion\", \"emocion\", \"pelo\" y \"materiales\" con "
        "\"mat_piel\", \"mat_camiseta\", \"mat_pantalon\", \"mat_pelo\", \"mat_accesorio\"), "
        "más las opcionales \"hablante\", \"planos_camara\", \"props_escena\", \"mascotas\", "
        "\"usar_pelota_futbol\", \"pelota_futbol\", \"cantidad_vecinos\" y \"vecinos\"."
    )
    headers = {
        "Authorization": f"Bearer {groq_api_key}",
        "Content-Type": "application/json",
    }
    errores_groq: list[str] = []

    for idx, modelo_groq in enumerate(GROQ_MODELS_FALLBACK, start=1):
        inicio_intento = time.monotonic()
        texto_crudo = ""
        procesando_respuesta = False
        try:
            print(
                f"[Fallback Groq {idx}/{len(GROQ_MODELS_FALLBACK)}] "
                f"Solicitando guion 3D al modelo '{modelo_groq}' "
                f"(timeout {GROQ_TIMEOUT_SEG}s)..."
            )
            payload: dict = {
                "model": modelo_groq,
                "messages": [
                    {"role": "system", "content": system_groq},
                    {"role": "user", "content": prompt},
                ],
                "max_completion_tokens": 8192,
            }
            if "gpt-oss" in modelo_groq:
                payload["reasoning_effort"] = "low"

            respuesta = requests.post(
                GROQ_API_URL,
                headers=headers,
                json=payload,
                timeout=GROQ_TIMEOUT_SEG,
            )
            if not respuesta.ok:
                cuerpo_err = sanitizar_mensaje_sensible(
                    respuesta.text.replace("\n", " ")[:240],
                    groq_api_key,
                )
                if respuesta.status_code in (400, 404):
                    print(
                        f"  Aviso: Groq '{modelo_groq}' devolvió HTTP {respuesta.status_code}: {cuerpo_err}"
                    )
                raise RuntimeError(f"Groq HTTP {respuesta.status_code}: {cuerpo_err}")

            cuerpo = respuesta.json()
            if not isinstance(cuerpo, dict):
                raise RuntimeError(
                    f"Respuesta JSON de Groq '{modelo_groq}' no es un objeto dict "
                    f"(tipo recibido: {type(cuerpo).__name__})."
                )

            choices = cuerpo.get("choices")
            if not isinstance(choices, list) or len(choices) == 0 or not isinstance(choices[0], dict):
                claves_cuerpo = list(cuerpo.keys())
                tipo_choices = type(choices).__name__
                raise RuntimeError(
                    f"Groq '{modelo_groq}' no devolvió 'choices' como lista no vacía "
                    f"(tipo={tipo_choices}, claves={claves_cuerpo})."
                )

            choice0 = choices[0]
            mensaje = choice0.get("message")
            if not isinstance(mensaje, dict):
                raise RuntimeError(
                    f"Groq '{modelo_groq}' no devolvió 'message' como dict "
                    f"(claves_cuerpo={list(cuerpo.keys())}, claves_choice0={list(choice0.keys())})."
                )

            contenido_raw = mensaje.get("content")
            if not isinstance(contenido_raw, str) or not contenido_raw.strip():
                raise RuntimeError(
                    f"'{modelo_groq}' en Groq no devolvió 'message.content' como string no vacío "
                    f"(tipo_content={type(contenido_raw).__name__}, "
                    f"claves_cuerpo={list(cuerpo.keys())}, "
                    f"claves_choice0={list(choice0.keys())}, "
                    f"claves_message={list(mensaje.keys())}, "
                    f"finish_reason={choice0.get('finish_reason')})."
                )

            texto_crudo = contenido_raw.strip()
            dur_modelo = time.monotonic() - inicio_intento
            procesando_respuesta = True
            return _procesar_respuesta_guion(texto_crudo, modelo_groq, dur_modelo)
        except Exception as exc:
            dur_modelo = time.monotonic() - inicio_intento
            detalle = sanitizar_mensaje_sensible(
                str(exc).replace("\n", " ")[:240],
                groq_api_key,
            )
            errores_groq.append(f"{modelo_groq}: {detalle}")
            if procesando_respuesta:
                tb_corto = sanitizar_mensaje_sensible(
                    traceback.format_exc(limit=5).strip(),
                    groq_api_key,
                )
                muestra_cruda = sanitizar_mensaje_sensible(
                    texto_crudo[:300],
                    groq_api_key,
                )
                print(
                    f"  Aviso: error procesando respuesta de Groq '{modelo_groq}' "
                    f"tras {dur_modelo:.1f}s ({detalle})."
                )
                print(f"  Traceback:\n{tb_corto}")
                print(f"  Primeros 300 chars de respuesta cruda: {muestra_cruda!r}")
            else:
                print(
                    f"  Aviso: Groq '{modelo_groq}' falló tras {dur_modelo:.1f}s ({detalle})."
                )

    raise RuntimeError(
        f"Todos los modelos de fallback en Groq fallaron ({list(GROQ_MODELS_FALLBACK)}): "
        + " | ".join(errores_groq)
    )


def generar_contenido(api_key: str, tendencias: list[str], historial: list[dict]) -> dict:
    formato_hoy = random.choice(FORMATOS_HISTORIA)
    incluir_mascota_sugerencia = random.random() < 0.55
    modelos_cascada = obtener_modelos_cascada()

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
        "en español de casi 2 minutos (~1:40 a 1:55) del formato 'En este pueblo...'. Creas historias "
        "adictivas, sin relleno, con altísima retención, multitudes vivas en pantalla, giros finales "
        "memorables y puesta en escena cinematográfica. PROHIBIDO mencionar la palabra 'Roblox' en "
        "ninguna línea hablada."
    )

    guia_escenarios = "\n".join(
        f"   - `{esc}` -> waypoints: {', '.join(WAYPOINTS_POR_ESCENARIO[esc].keys())} | "
        f"cámaras: {', '.join(CAMARAS_DISPONIBLES_POR_ESCENARIO[esc])}"
        for esc in ESCENARIOS_VALIDOS
    )

    prompt = f"""Crea un paquete completo 100% original para un YouTube Short 3D vertical renderizado en Blender de casi 2 minutos (~1:40 a 1:55).

REFERENCIAS VIRALES DE INSPIRACIÓN (analiza el gancho y el ritmo ágil, PROHIBIDO copiar ninguna literal):
{bloque_tendencias}

HISTORIAL DE HISTORIAS YA PUBLICADAS (PROHIBIDO repetir estas premisas, reglas del pueblo, conflictos o giros):
{bloque_historial}

ENFOQUE CREATIVO PARA HOY (asegura máxima variedad entre vídeos):
- Tipo de historia sugerido: {formato_hoy['nombre']} — {formato_hoy['descripcion']}
- Combinación de escenarios sugerida (recorre entre 4 y 7 escenarios distintos a lo largo de los 4 actos): {', '.join(formato_hoy['escenarios_sugeridos'])}
- Mascota: {nota_mascota}

REGLAS TÉCNICAS Y NARRATIVAS ESTRICTAS (`guion.json` para `generar_voces.py` y `render_blender.py`):

1. GANCHO INICIAL OBLIGATORIO ("En este pueblo...") Y PROHIBICIÓN DE DECIR "ROBLOX":
   - La **escena 1** DEBE empezar **SIEMPRE literalmente** con las palabras **"En este pueblo"** seguidas inmediatamente de una regla absurda, prohibición imposible o fenómeno rarísimo (ej.: *"En este pueblo nadie puede mirar hacia arriba nunca..."* o *"En este pueblo está prohibido correr..."*).
   - **PROHIBICIÓN ESTRICTA:** NUNCA digas *"En este pueblo de Roblox"* ni menciones la palabra *"Roblox"* en el gancho inicial ni en NINGÚN `texto` narrado o hablado de ninguna escena.

2. DURACIÓN OBJETIVO (~1:40 a 1:55, SIEMPRE POR DEBAJO DE 2:00) Y RITMO ÁGIL:
   - Genera entre **22 y 28 escenas** dinámicas (ideal: 24–26 escenas).
   - Mantén frases cortas, directas y con mucho ritmo (CERO relleno, no estires escenas):
     * `tipo_voz: "narrador"`: **8 a 14 palabras** por escena.
     * `tipo_voz: "personaje"`: **3 a 10 palabras** por escena (**intercala entre 5 y 7 frases cortas**, graciosas, exageradas o dramáticas dichas directamente por personajes con `hablante: "<nombre_del_personaje>"`).
   - La suma total de `texto` de todas las escenas DEBE estar entre **230 y 290 palabras** (NUNCA superar 300 palabras, para no pasarse jamás de 1:58).
   - `texto` contiene ÚNICAMENTE lo que se pronuncia en español natural: sin emojis, sin nombres con dos puntos ("Juan:"), sin comillas, sin corchetes ni acotaciones.

3. ESTRUCTURA OBLIGATORIA EN 4 ACTOS (SIN RELLENO, CON PISTAS Y GIRO FINAL):
   - **Acto 1 — Gancho y ejemplos absurdos (escenas 1–5):** la escena 1 lanza `"En este pueblo..."` con la regla imposible, y las escenas 2–5 encadenan 2–3 ejemplos rápidos, cotidianos y muy graciosos de cómo vive todo el pueblo cumpliendo esa regla (planta aquí una pista visual o detalle curioso que cobrará sentido al final).
   - **Acto 2 — Incidente y escalada (escenas 6–14):** alguien rompe la regla (por accidente absurdo o por cabezota) delante de testigos, y el caos/consecuencias escalan rápidamente pasando por distintos lugares del pueblo (calle, tienda, colegio, parque, playa, banco...).
   - **Acto 3 — Clímax y amenaza (escenas 15–21):** interviene la máxima autoridad, guardia, alcalde o peligro grave del pueblo; acorralan a los protagonistas y todo parece completamente perdido.
   - **Acto 4 — Giro final (plot twist) + remate + CTA (escenas 22–28):** revela un giro inesperado que explique o resignifique la pista vista en el Acto 1, añade un remate cómico de reacción colectiva y cierra con una **última escena muy corta (2–3 s, 6–10 palabras)** con una **CTA integrada dentro del propio chiste** (ej.: *"Dale like y suscríbete antes de que te multen a ti también."*).

4. MUCHAS PERSONAS POR ESCENA, MULTITUDES (`vecinos`) Y PLANOS GRANDES:
   - **NO pongas 1 solo personaje solo en pantalla salvo algún plano puntual**: en la mayoría de las escenas incluye **de 2 a 4 personajes principales** en `personajes` interactuando con acciones y emociones distintas.
   - Además, en exteriores y lugares públicos (`pueblo`, `gran_calle`, `parque`, `playa`, `campo_futbol`) rellena **`vecinos`** con **3 a 6 habitantes secundarios** (y `cantidad_vecinos`: 3..6) reaccionando (`mirar_lados`, `asustarse`, `celebrar`, `hablar`, `saludar`, `gesticular`, `cruzar_brazos`) para que se vea un pueblo lleno de vida y multitudes.
   - **Combina planos grandes/abiertos** (`plano_general`, `general`, `esquina_alta`, `gradas`, `patio`, `acera`, `paso_cebra`) cuando haya mucha gente reaccionando, persecuciones o caos general, con **planos medios y primeros planos** (`primer_plano`, `medio`, `contraplano`, `espalda`) para las frases de `tipo_voz: "personaje"`.
   - En **5 a 8 escenas clave**, usa `planos_camara` (2 o 3 planos con `t: 0.0` y `t: 0.45`..`0.65`, `transicion: "corte"` o `"suave"`) para abrir en plano general de multitud y cortar a reacción cercana.

5. LOS 12 ESCENARIOS PERMITIDOS, SUS WAYPOINTS Y CÁMARAS:
{guia_escenarios}

6. VARIEDAD VISUAL DE ACCIONES (18 VÁLIDAS), CÁMARA Y PROPS:
   - **PROHIBIDO repetir la misma `accion` o encuadre en escenas consecutivas**. Alterna entre las 18 acciones válidas:
     * Expresivas: `hablar`, `gesticular`, `senalar`, `senalar_lado`, `asustarse`, `celebrar`, `pensar`, `cruzar_brazos`, `mirar_lados`, `saludar`, `idle`, `saltar`, `patear`.
     * Desplazamientos reales con `destino` (waypoint o personaje): `caminar`, `caminar_a`, `correr_a`, `girar_hacia`, `perseguir`.
   - Varía `movimiento` de cámara entre `zoom_in`, `zoom_out`, `paneo_izq`, `paneo_der`, `follow`, `zoom_dramatico`, `paneo_rapido`, `shake` y ocasionalmente `fijo`.
   - `accesorio`: `"ninguno"`, `"gorra"`, `"gafas"`, `"corona"` o `"auriculares"`.
   - `prop_mano` y `props_escena` (0 a 2 objetos): SOLO de `{', '.join(PROPS_VALIDOS)}` (con `texto_cartel`/`texto` máx. 14 chars si usas `cartel_texto`).
   - Mantén consistente el `nombre` en minúsculas sin espacios y los colores HEX (`#RRGGBB`) de `materiales` de cada personaje recurrente en todas las escenas.
   - `emocion`: SOLO `feliz`, `sorprendido`, `enfadado` o `neutral`.
   - `usar_pelota_futbol` + `pelota_futbol`: SOLO en `campo_futbol` (`false` en el resto).

7. TÍTULOS Y METADATA YOUTUBE SHORTS:
   - `title`: título **corto, muy llamativo y COMPLETO** en español (**máximo 5 a 7 palabras**, frase cerrada con gancho, **SIN frases cortadas** tipo `"...Y #Shorts"` y **SIN incluir `#Shorts` en el título**).
   - `description`: 1-2 frases atractivas en español donde SÍ vayan los hashtags (`#Shorts #Historias #Animacion3D #Humor`).
   - `tags`: entre 10 y 15 etiquetas en español sin `#`.
   - `premisa`: 1 frase resumiendo la regla del pueblo + conflicto + giro final."""

    errores_por_modelo: list[str] = []
    groq_api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if groq_api_key:
        print(
            f"Proveedor principal: Groq ({list(GROQ_MODELS_FALLBACK)}) "
            f"(formato de hoy: '{formato_hoy['nombre']}')."
        )
        try:
            return generar_contenido_con_groq(groq_api_key, system_instruction, prompt)
        except Exception as exc:
            detalle = sanitizar_mensaje_sensible(
                str(exc).replace("\n", " ")[:240],
                groq_api_key,
            )
            errores_por_modelo.append(f"Groq: {detalle}")
            print(
                f"  Aviso: Groq falló ({detalle}). "
                "Pasando a respaldo secundario de Google/Gemini..."
            )
    else:
        print(
            "GROQ_API_KEY no definida; usando cascada de Google/Gemini "
            f"(formato de hoy: '{formato_hoy['nombre']}')."
        )

    print(
        f"Modelos Google/Gemini configurados en cascada: {modelos_cascada} "
        f"(timeout {TIMEOUT_INTENTO_SEG}s/modelo)."
    )

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(
            timeout=TIMEOUT_INTENTO_SEG * 1000,
            retry_options=types.HttpRetryOptions(attempts=1),
        ),
    )
    inicio_global = time.monotonic()

    def _ejecutar_ronda(modelos: list[str], etiqueta_ronda: str) -> tuple[dict | None, list[str]]:
        fallos_503: list[str] = []
        for idx, modelo in enumerate(modelos, start=1):
            transcurrido_global = time.monotonic() - inicio_global
            if transcurrido_global >= MAX_TIEMPO_TOTAL_GUION_SEG:
                print(
                    f"Alcanzado presupuesto máximo de tiempo ({MAX_TIEMPO_TOTAL_GUION_SEG}s); "
                    "abortando intentos restantes."
                )
                break

            inicio_intento = time.monotonic()
            try:
                print(
                    f"[{etiqueta_ronda} {idx}/{len(modelos)}] "
                    f"Solicitando guion 3D al modelo '{modelo}'..."
                )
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

                dur_modelo = time.monotonic() - inicio_intento
                resultado_modelo = _procesar_respuesta_guion(
                    interaction.output_text,
                    modelo,
                    dur_modelo,
                )
                return resultado_modelo, fallos_503
            except Exception as exc:
                dur_modelo = time.monotonic() - inicio_intento
                detalle = str(exc).replace("\n", " ")[:240]
                errores_por_modelo.append(f"{etiqueta_ronda}/{modelo}: {detalle}")
                if es_error_503(exc):
                    fallos_503.append(modelo)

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
        return None, fallos_503

    resultado, modelos_503 = _ejecutar_ronda(modelos_cascada, "Ronda 1")
    if resultado is not None:
        return resultado

    if len(modelos_503) == len(modelos_cascada) and modelos_503:
        transcurrido_global = time.monotonic() - inicio_global
        if transcurrido_global + ESPERA_REINTENTO_503_SEG < MAX_TIEMPO_TOTAL_GUION_SEG:
            print(
                f"Todos los modelos fallaron por 503 en la primera ronda. "
                f"Esperando {ESPERA_REINTENTO_503_SEG}s antes de reintentar ({modelos_503})..."
            )
            time.sleep(ESPERA_REINTENTO_503_SEG)
            resultado_reintento, _ = _ejecutar_ronda(modelos_503, "Ronda 2")
            if resultado_reintento is not None:
                return resultado_reintento
        else:
            print(
                "Todos los modelos fallaron por 503, pero no queda presupuesto de tiempo "
                f"para esperar {ESPERA_REINTENTO_503_SEG}s y ejecutar la segunda ronda."
            )

    resumen_errores = " | ".join(errores_por_modelo)
    raise RuntimeError(
        f"No se pudo generar guion.json con Groq ({list(GROQ_MODELS_FALLBACK)}) "
        f"ni con la cascada de Google/Gemini ({modelos_cascada}): {resumen_errores}"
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
    mensaje = re.sub(r"gsk_[0-9A-Za-z\-_]{20,}", "[REDACTED_GROQ_API_KEY]", mensaje)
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

    print("Generando historia 3D en 4 actos (~1:40-1:55), guion.json con multitudes y metadata...")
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
            os.environ.get("GROQ_API_KEY", ""),
            os.environ.get("TELEGRAM_BOT_TOKEN", ""),
            os.environ.get("TELEGRAM_CHAT_ID", ""),
        )
        print(f"Error: {err_seguro}", file=sys.stderr)
        sys.exit(1)
