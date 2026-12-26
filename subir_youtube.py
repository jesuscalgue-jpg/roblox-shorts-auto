import json
import os
import re
import sys
import time
from pathlib import Path

import requests
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

BASE_DIR = Path(__file__).resolve().parent
RUTA_METADATA = BASE_DIR / "metadata.json"
RUTA_VIDEO = Path(os.environ.get("SHORT_DIR", BASE_DIR / "output")) / "short_final.mp4"

TOKEN_URI = "https://oauth2.googleapis.com/token"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CHUNK_SIZE = 8 * 1024 * 1024  # 8 MB
ESTADOS_PRIVACIDAD_VALIDOS = {"public", "unlisted", "private"}
CODIGOS_REINTENTO_HTTP = {500, 502, 503, 504}
MAX_REINTENTOS_SUBIDA = 5
MAX_TELEGRAM_VIDEO_BYTES = 49 * 1024 * 1024  # 49 MB


def obtener_env_requerida(nombre: str) -> str:
    valor = os.environ.get(nombre, "").strip()
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno obligatoria: {nombre}")
    return valor


def obtener_estado_privacidad() -> str:
    estado = os.environ.get("YOUTUBE_PRIVACY_STATUS", "public").strip().lower() or "public"
    if estado not in ESTADOS_PRIVACIDAD_VALIDOS:
        opciones = ", ".join(sorted(ESTADOS_PRIVACIDAD_VALIDOS))
        raise ValueError(
            f"Valor inválido para YOUTUBE_PRIVACY_STATUS: '{estado}'. Usa uno de: {opciones}."
        )
    return estado


def cargar_metadata(ruta: Path) -> dict:
    if not ruta.is_file():
        raise FileNotFoundError(f"No se encontró el archivo de metadata: {ruta}")

    datos = json.loads(ruta.read_text(encoding="utf-8"))
    titulo = str(datos.get("title", "")).strip()
    if not titulo:
        raise ValueError("El campo 'title' en metadata.json está vacío.")
    if len(titulo) > 100:
        titulo = titulo[:100].rstrip()

    descripcion = str(datos.get("description", "")).strip()
    raw_tags = datos.get("tags", [])
    if not isinstance(raw_tags, list):
        raise ValueError("El campo 'tags' en metadata.json debe ser una lista.")
    tags = [str(tag).strip() for tag in raw_tags if str(tag).strip()]

    return {
        "title": titulo,
        "description": descripcion,
        "tags": tags,
    }


def autenticar_youtube(client_id: str, client_secret: str, refresh_token: str):
    credenciales = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri=TOKEN_URI,
        client_id=client_id,
        client_secret=client_secret,
        scopes=SCOPES,
    )
    credenciales.refresh(Request())
    return build("youtube", "v3", credentials=credenciales, cache_discovery=False)


def subir_video_youtube(youtube, ruta_video: Path, metadata: dict, privacy_status: str) -> str:
    if not ruta_video.is_file() or ruta_video.stat().st_size == 0:
        raise FileNotFoundError(f"No se encontró un vídeo válido para subir en: {ruta_video}")

    body = {
        "snippet": {
            "title": metadata["title"],
            "description": metadata["description"],
            "tags": metadata["tags"],
            "categoryId": "20",  # Gaming
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }

    media = MediaFileUpload(
        str(ruta_video),
        mimetype="video/mp4",
        chunksize=CHUNK_SIZE,
        resumable=True,
    )

    solicitud = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media,
    )

    respuesta = None
    reintentos = 0

    while respuesta is None:
        try:
            estado, respuesta = solicitud.next_chunk()
            if estado:
                progreso = int(estado.progress() * 100)
                print(f"Progreso de subida a YouTube: {progreso}%")
        except HttpError as err:
            if err.resp.status in CODIGOS_REINTENTO_HTTP and reintentos < MAX_REINTENTOS_SUBIDA:
                reintentos += 1
                espera = 2**reintentos
                print(
                    f"Error temporal de YouTube ({err.resp.status}). "
                    f"Reintentando en {espera}s ({reintentos}/{MAX_REINTENTOS_SUBIDA})..."
                )
                time.sleep(espera)
            else:
                raise

    video_id = respuesta.get("id")
    if not video_id:
        raise RuntimeError(f"YouTube no devolvió el ID del vídeo subido: {respuesta}")

    return video_id


def sanitizar_mensaje_sensible(texto: object, *valores_ocultos: str) -> str:
    """Oculta tokens de Telegram, chat_id y secretos OAuth en cualquier mensaje de log o error."""
    mensaje = str(texto)
    mensaje = re.sub(r"bot\d+:[A-Za-z0-9_-]+", "bot[REDACTED]", mensaje)
    for secreto in valores_ocultos:
        limpio = (secreto or "").strip()
        if limpio:
            mensaje = mensaje.replace(limpio, "[REDACTED]")
    return mensaje


def _descripcion_error_telegram_segura(respuesta: requests.Response, token: str, chat_id: str) -> str:
    """Extrae únicamente el motivo general del error HTTP sin volcar chat_id ni payloads crudos."""
    try:
        datos = respuesta.json()
        if isinstance(datos, dict) and datos.get("description"):
            desc = str(datos["description"]).strip()[:200]
            return sanitizar_mensaje_sensible(desc, token, chat_id)
    except ValueError:
        pass
    return "respuesta de error recibida de la API de Telegram"


def enviar_mensaje_telegram(
    token: str,
    chat_id: str,
    titulo: str,
    enlace_short: str,
    privacy_status: str,
    miniatura: Path | None = None,
) -> None:
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    texto = (
        f"✅ SHORT PUBLICADO EN YOUTUBE\n"
        f"📌 Título: {titulo}\n"
        f"🔒 Privacidad: {privacy_status}\n"
        f"🔗 Enlace: {enlace_short}"
    )

    try:
        if miniatura and miniatura.is_file():
            try:
                with miniatura.open("rb") as foto:
                    previa = requests.post(
                        f"https://api.telegram.org/bot{token}/sendPhoto",
                        data={"chat_id": chat_id, "caption": texto},
                        files={"photo": (miniatura.name, foto, "image/jpeg")}, timeout=30,
                    )
                if previa.ok:
                    return
            except (OSError, requests.RequestException):
                pass
            print("No se pudo enviar la portada. Se enviará la confirmación por texto.")
        respuesta = requests.post(
            url,
            json={
                "chat_id": chat_id,
                "text": texto,
            },
            timeout=30,
        )
    except requests.RequestException as exc:
        detalle = sanitizar_mensaje_sensible(exc, token, chat_id)
        raise RuntimeError(
            f"Error de red enviando mensaje a Telegram ({type(exc).__name__}): {detalle}"
        ) from None

    if not respuesta.ok:
        motivo = _descripcion_error_telegram_segura(respuesta, token, chat_id)
        raise RuntimeError(
            f"Error enviando mensaje a Telegram (HTTP {respuesta.status_code}): {motivo}"
        )


def enviar_video_telegram(
    token: str,
    chat_id: str,
    ruta_video: Path,
    titulo: str,
    enlace_short: str,
) -> None:
    tamano_bytes = ruta_video.stat().st_size
    if tamano_bytes > MAX_TELEGRAM_VIDEO_BYTES:
        tamano_mb = tamano_bytes / (1024 * 1024)
        print(
            f"Aviso: '{ruta_video.name}' pesa {tamano_mb:.2f} MB y supera el límite de "
            f"49 MB para Telegram. Se omite el envío del vídeo."
        )
        return

    url = f"https://api.telegram.org/bot{token}/sendVideo"
    caption = f"🎬 {titulo}\n🔗 {enlace_short}\n📲 Listo para descargar y subir a TikTok."

    try:
        with ruta_video.open("rb") as archivo_video:
            respuesta = requests.post(
                url,
                data={
                    "chat_id": chat_id,
                    "caption": caption[:1024],
                    "supports_streaming": "true",
                },
                files={
                    "video": (ruta_video.name, archivo_video, "video/mp4"),
                },
                timeout=300,
            )
    except requests.RequestException as exc:
        detalle = sanitizar_mensaje_sensible(exc, token, chat_id)
        raise RuntimeError(
            f"Error de red enviando vídeo a Telegram ({type(exc).__name__}): {detalle}"
        ) from None

    if not respuesta.ok:
        motivo = _descripcion_error_telegram_segura(respuesta, token, chat_id)
        raise RuntimeError(
            f"Error enviando vídeo a Telegram (HTTP {respuesta.status_code}): {motivo}"
        )


def main() -> None:
    client_id = obtener_env_requerida("YOUTUBE_CLIENT_ID")
    client_secret = obtener_env_requerida("YOUTUBE_CLIENT_SECRET")
    refresh_token = obtener_env_requerida("YOUTUBE_REFRESH_TOKEN")
    telegram_token = obtener_env_requerida("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = obtener_env_requerida("TELEGRAM_CHAT_ID")
    privacy_status = obtener_estado_privacidad()

    print("Cargando metadata.json...")
    metadata = cargar_metadata(RUTA_METADATA)
    if os.environ.get("GITHUB_ACTIONS") == "true":
        from control_short import verificar_subida
        verificar_subida(RUTA_VIDEO, BASE_DIR / "historial_temas.json", metadata["title"])

    print("Autenticando con YouTube Data API v3...")
    youtube = autenticar_youtube(client_id, client_secret, refresh_token)

    print(f"Subiendo '{RUTA_VIDEO.name}' a YouTube (privacidad: {privacy_status})...")
    video_id = subir_video_youtube(youtube, RUTA_VIDEO, metadata, privacy_status)
    enlace_short = f"https://youtube.com/shorts/{video_id}"
    print(f"Short subido correctamente: {enlace_short}")

    print("Enviando enlace del Short a Telegram...")
    enviar_mensaje_telegram(
        telegram_token,
        telegram_chat_id,
        metadata["title"],
        enlace_short,
        privacy_status,
        RUTA_VIDEO.with_name("miniatura.jpg"),
    )

    print("Enviando archivo MP4 a Telegram para TikTok...")
    try:
        enviar_video_telegram(
            telegram_token,
            telegram_chat_id,
            RUTA_VIDEO,
            metadata["title"],
            enlace_short,
        )
    except Exception as e:
        err_seguro = sanitizar_mensaje_sensible(e, telegram_token, telegram_chat_id)
        print(
            f"Aviso: No se pudo enviar el vídeo MP4 a Telegram ({err_seguro}). "
            f"Se continúa con el flujo."
        )

    print("Proceso finalizado correctamente.")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        err_seguro = sanitizar_mensaje_sensible(
            exc,
            os.environ.get("TELEGRAM_BOT_TOKEN", ""),
            os.environ.get("TELEGRAM_CHAT_ID", ""),
            os.environ.get("YOUTUBE_CLIENT_SECRET", ""),
            os.environ.get("YOUTUBE_REFRESH_TOKEN", ""),
            os.environ.get("YOUTUBE_CLIENT_ID", ""),
        )
        print(f"Error: {err_seguro}", file=sys.stderr)
        sys.exit(1)
