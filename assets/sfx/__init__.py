"""Biblioteca y tiempos de los efectos de sonido de cada escena."""
from dataclasses import dataclass
from functools import cache
from pathlib import Path
import json
import subprocess
import wave

from assets.multimedia import encontrar_binario_multimedia


HUSH = "hush_hush_hush"

@dataclass(frozen=True)
class Ficha:
    descripcion: str
    uso: str
    modo: str


EFECTOS = {
    "vine_boom": Ficha("Golpe grave dramático", "Tras una regla absurda, una burrada o un primer plano repentino", "pausa"),
    "record_scratch": Ficha("Frenazo de disco", "Cuando algo rompe la normalidad o alguien la lía", "pausa"),
    "grillitos": Ficha("Grillos en un silencio incómodo", "Tras un chiste malo o cuando nadie responde", "pausa"),
    "fail_trombone": Ficha("Trombón triste de error", "Cuando alguien falla o incumple la regla del pueblo", "pausa"),
    HUSH: Ficha("Hush hush hush con gesto de brazos", "Para lucir la animación sincronizada desde el inicio", "pausa"),
    "cartoon_boing": Ficha("Rebote cómico", "Al saltar, tropezar o aparecer un prop gracioso", "fondo"),
    "crowd_gasp": Ficha("Exclamación de sorpresa colectiva", "Cuando todos los habitantes se asombran a la vez", "fondo"),
    "whoosh": Ficha("Ráfaga rápida de aire", "En un cambio rápido de plano o al entrar a un plano general", "fondo"),
    "suspense_hit": Ficha("Golpe de tensión", "Justo antes de revelar la regla o el giro final", "fondo"),
    "heartbeat": Ficha("Latidos de corazón", "En momentos de nervios o susto", "fondo"),
    "clock_ticking": Ficha("Tic-tac de reloj", "En cuentas atrás o reglas con límite de tiempo", "fondo"),
    "door_slam": Ficha("Portazo", "En entradas o salidas bruscas, o escenas de tienda", "fondo"),
    "ding": Ficha("Campanilla de acierto", "Cuando alguien cumple la regla o recibe un premio", "fondo"),
    "bruh": Ficha("Reacción seca de incredulidad", "Cuando un habitante hace algo sin sentido o el protagonista se queda sin palabras", "pausa"),
    "bonk": Ficha("Golpe cómico en la cabeza", "En tropiezos, choques o golpes graciosos", "pausa"),
    "camera_shutter": Ficha("Disparo del obturador de una cámara", "En cortes rápidos que muestran una prueba o cuando todos se congelan", "fondo"),
    "pop": Ficha("Pop limpio", "Cuando aparece de golpe un sombrero, un accesorio o un prop", "fondo"),
    "footsteps_run": Ficha("Pasos de carrera", "Cuando todo el pueblo sale corriendo a la vez", "fondo"),
    "applause": Ficha("Aplausos y vítores", "Cuando alguien cumple una regla absurda del pueblo y todos lo celebran", "fondo"),
}


@dataclass(frozen=True)
class Evento:
    ruta: Path
    modo: str
    duracion: float
    inicio: float

    @property
    def pausa(self):
        return self.duracion if self.modo == "pausa" else 0.0


def duracion_efecto(nombre):
    evento = evento_escena({"sfx": nombre})
    return evento.duracion if evento else 0.0


@cache
def _medir(ruta, modificacion):
    if ruta.suffix == ".wav":
        try:
            with wave.open(str(ruta), "rb") as audio:
                return audio.getnframes() / audio.getframerate()
        except wave.Error:
            pass  # FFprobe también admite WAV de coma flotante o comprimido.
    probe = encontrar_binario_multimedia("ffprobe")
    if not probe:
        raise ValueError("ffprobe no está disponible")
    salida = subprocess.check_output([
        probe, "-v", "error", "-select_streams", "a:0", "-show_entries",
        "stream=sample_rate:frame=nb_samples", "-of", "json", str(ruta),
    ])
    datos = json.loads(salida)
    return sum(int(f["nb_samples"]) for f in datos["frames"]) / int(datos["streams"][0]["sample_rate"])


def actores_hush(actores):
    return isinstance(actores, list) and any(
        isinstance(actor, dict) and actor.get("animacion") == HUSH for actor in actores
    )


def efecto_escena(escena):
    if not isinstance(escena, dict):
        return None
    nombre = escena.get("sfx")
    if isinstance(nombre, str) and nombre in EFECTOS:
        return nombre
    if any(
        actores_hush(escena.get(grupo)) for grupo in ("personajes", "vecinos")
    ):
        return HUSH
    return None


def modo_escena(escena, nombre):
    modo = escena.get("modo_sfx")
    return modo if modo in ("pausa", "fondo") else EFECTOS[nombre].modo


def evento_escena(escena):
    nombre = efecto_escena(escena)
    if not nombre:
        return None
    for extension in (".wav", ".mp3"):
        ruta = Path(__file__).with_name(nombre + extension)
        if ruta.is_file():
            try:
                duracion = _medir(ruta, ruta.stat().st_mtime_ns)
                if duracion <= 0:
                    raise ValueError("audio vacío")
            except (OSError, EOFError, ValueError, KeyError, IndexError, subprocess.SubprocessError) as exc:
                print(f"[WARN] Se omite {ruta.name}: {exc}")
                continue
            inicio = 0 if nombre == HUSH else escena.get("inicio_sfx", 0)
            return Evento(ruta, modo_escena(escena, nombre), duracion, float(inicio))
    print(f"[WARN] SFX omitido: falta un audio válido en assets/sfx/{nombre}.wav o .mp3")
    return None


def inicio_tras_frase(escena, bloques, duracion_voz):
    if efecto_escena(escena) == HUSH or escena.get("momento_sfx") != "tras_frase":
        return 0.0
    for actual, siguiente in zip(bloques, bloques[1:]):
        if actual["texto"].rstrip().endswith((".", "!", "?", ";", ":")):
            return min(actual["fin"], siguiente["inicio"], duracion_voz)
    return duracion_voz
