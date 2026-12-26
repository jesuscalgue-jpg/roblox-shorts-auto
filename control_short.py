"""Controles de originalidad y procedencia para el Short diario."""
import hashlib
import json
import os
import re
import unicodedata
from difflib import SequenceMatcher


def normalizar(texto):
    texto = unicodedata.normalize("NFKD", texto.casefold())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", texto.replace("#shorts", "")))


def huella_guion(texto):
    return hashlib.sha256(normalizar(texto).encode()).hexdigest()


def validar_originalidad(contenido, historial):
    titulo = normalizar(contenido["metadata"]["title"])
    premisa = normalizar(contenido["premisa"])
    guion = huella_guion(contenido["guion_texto"])
    for item in reversed(historial):
        anterior = normalizar(item.get("titulo", ""))
        idea = normalizar(item.get("premisa", ""))
        if (guion == item.get("guion_sha256")
                or (anterior and SequenceMatcher(None, titulo, anterior).ratio() >= 0.90)
                or (idea and SequenceMatcher(None, premisa, idea).ratio() >= 0.75)):
            raise RuntimeError(
                f"Premisa repetida: {anterior or idea}. Cambia la regla, el conflicto y el desenlace."
            )


def huella_video(video):
    if not video.is_file() or not video.stat().st_size:
        raise RuntimeError(f"No hay vídeo para publicar en {video}")
    with video.open("rb") as archivo:
        return hashlib.file_digest(archivo, "sha256").hexdigest()


def intento():
    return f"{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"


def registrar_montaje(video, ruta_historial):
    historial = json.loads(ruta_historial.read_text(encoding="utf-8"))
    digest = huella_video(video)
    if any(item.get("video_sha256") == digest for item in historial):
        raise RuntimeError("El MP4 ya figura en el historial")
    historial[-1].update(video_sha256=digest, intento=intento())
    ruta_historial.write_text(json.dumps(historial, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def verificar_subida(video, ruta_historial, titulo):
    registro = json.loads(ruta_historial.read_text(encoding="utf-8"))[-1]
    if (video.parent.name != intento() or registro.get("intento") != intento()
            or registro["titulo"][:100].rstrip() != titulo
            or registro.get("video_sha256") != huella_video(video)):
        raise RuntimeError("El vídeo o los metadatos no corresponden al montaje de este intento")
