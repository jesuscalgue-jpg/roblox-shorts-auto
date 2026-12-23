import json
import os
import re
import time
from pathlib import Path

import requests


BASE_DIR = Path(__file__).resolve().parent
COLA = BASE_DIR / ".telegram_cola"
PENDIENTE = BASE_DIR / "tema_pendiente.json"


def parsear_mensaje(texto: str) -> dict | None:
    texto = texto.strip()
    if not texto:
        return None
    cabecera = re.match(r"^tema[ \t]*:[ \t]*([^\n]*)", texto, re.IGNORECASE)
    if not cabecera:
        return {"tema": texto, "momentos": [], "guion": ""}

    tema = cabecera[1].strip()
    resto = texto[cabecera.end():].strip()
    if not tema:
        return None
    momentos = []
    guion = ""
    if resto:
        etiqueta = re.match(r"^gui[oó]n[ \t]*:", resto, re.IGNORECASE)
        if etiqueta:
            guion = resto[etiqueta.end():].strip()
            if not guion:
                return None
        else:
            momentos = re.findall(r"^[ \t]*(?:[1-3][.)]|-)[ \t]*(\S[^\n]*)", resto, re.MULTILINE)
            momentos = [linea.strip() for linea in momentos]
            if len(momentos) != 3:
                return None
    return {"tema": tema, "momentos": momentos, "guion": guion}


def guardar_json(ruta: Path, contenido) -> None:
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(contenido, ensure_ascii=False) + "\n", encoding="utf-8")
    temporal.replace(ruta)


def llamar_telegram(token: str, metodo: str, datos: dict):
    respuesta = requests.post(f"https://api.telegram.org/bot{token}/{metodo}", json=datos, timeout=15)
    respuesta.raise_for_status()
    cuerpo = respuesta.json()
    if not cuerpo.get("ok"):
        raise ValueError("Respuesta no válida de Telegram")
    return cuerpo["result"]


def recoger_mensajes(token: str, chat_id: str) -> None:
    cursor = COLA / "offset"
    datos = {"allowed_updates": ["message"], "limit": 100}
    # Telegram descarta updates a las 24 h y puede reiniciar los IDs tras una semana.
    if cursor.exists() and time.time() - cursor.stat().st_mtime < 2 * 86400:
        datos["offset"] = json.loads(cursor.read_text(encoding="utf-8")) + 1

    while True:
        updates = llamar_telegram(token, "getUpdates", datos)
        if not updates:
            return
        COLA.mkdir(exist_ok=True)
        guardados = 0
        for update in updates:
            mensaje = update.get("message", {})
            texto = mensaje.get("text")
            if str(mensaje.get("chat", {}).get("id")) != chat_id or not isinstance(texto, str):
                continue
            propuesta = parsear_mensaje(texto)
            if propuesta is None:
                print("Aviso: se ha recibido un tema vacío o con formato incompleto.")
                continue
            nombre = f"{mensaje['date']:012d}-{update['update_id']:012d}.json"
            guardar_json(COLA / nombre, propuesta)
            guardados += 1

        ultimo = updates[-1]["update_id"]
        guardar_json(cursor, ultimo)
        # Los temas leídos se respaldan en Actions antes de confirmar este lote a Telegram.
        if guardados or len(updates) < datos["limit"]:
            return
        datos["offset"] = ultimo + 1


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if token and chat_id:
        try:
            recoger_mensajes(token, chat_id)
        except (requests.RequestException, ValueError) as exc:
            # El texto de las excepciones HTTP puede contener el token en la URL.
            print(f"Aviso: no se pudo consultar la cola de Telegram ({type(exc).__name__}).")
    else:
        print("Aviso: faltan las credenciales de Telegram para consultar la cola.")

    if PENDIENTE.exists():
        print("Se conserva el tema pendiente de generar.")
        return
    primero = min(COLA.glob("*.json"), default=None)
    if primero is None:
        print("Aviso: no hay temas nuevos de Telegram.")
        return
    primero.replace(PENDIENTE)
    propuesta = json.loads(PENDIENTE.read_text(encoding="utf-8"))
    detalle = " (con guion)" if propuesta["guion"] else ""
    if propuesta["momentos"]:
        detalle = " (con 3 momentos)"
    if token and chat_id:
        try:
            llamar_telegram(token, "sendMessage", {
                "chat_id": chat_id,
                "text": f"Guardado para el próximo vídeo{detalle}: {propuesta['tema'][:160]}",
            })
        except (requests.RequestException, ValueError) as exc:
            print(f"Aviso: tema guardado, pero falló la confirmación ({type(exc).__name__}).")


if __name__ == "__main__":
    main()
