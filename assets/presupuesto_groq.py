"""Límite compartido por guion y recetas REST, sin dependencias externas de Blender."""
from collections import deque
import json
import math
from pathlib import Path
import re
import time


TPM = 8000
MARGEN = 400  # Plantilla de chat, roles y modo JSON de GPT-OSS.


def limitar_salida(mensajes, deseado, minimo=512):
    # BPE por bytes: aun con caracteres multibyte, cada token de contenido
    # consume al menos un byte. Separar el coste de la plantilla del proveedor.
    entrada = sum(len(m["content"].encode("utf-8")) for m in mensajes) + MARGEN
    salida = min(deseado, TPM - entrada)
    if salida < minimo:
        raise ValueError(f"Entrada demasiado larga para {TPM} TPM ({entrada} con margen)")
    return entrada, salida


class Ventana:
    """Llamadas síncronas. Conservar el saldo entre el guion y el render secuencial."""

    def __init__(self, ruta=None):
        self.consumos = deque()
        self.ruta = ruta
        if ruta is not None:
            try:
                # Solo tiempos de expiración y tokens. Nunca texto, cabeceras ni claves.
                if ruta.resolve() != ruta or not ruta.is_file():
                    return
                with ruta.open(encoding="utf-8") as f:
                    filas = json.loads(f.read(8192))
                ahora, reloj = time.time(), time.monotonic()
                self.consumos = deque(sorted((reloj + (t - ahora), n) for t, n in filas
                                             if ahora < t <= ahora + 60 and type(n) is int and n > 0))
            except (OSError, ValueError, TypeError):
                print("[Groq] No se pudo recuperar el saldo local de tokens.")

    def esperar(self, reserva):
        ahora = time.monotonic()
        while self.consumos and self.consumos[0][0] <= ahora:
            self.consumos.popleft()
        total = sum(n for _, n in self.consumos) + reserva
        espera = 0
        for vence, n in self.consumos:
            if total <= TPM:
                break
            espera = vence - ahora
            total -= n
        if espera > 0:
            print(f"[Groq] Presupuesto de tokens: pausa de {espera:.1f}s")
            time.sleep(espera + .1)

    def registrar(self, respuesta, reserva):
        uso = respuesta.get("usage") if isinstance(respuesta, dict) else None
        total = uso.get("total_tokens") if isinstance(uso, dict) else None
        self.consumos.append((time.monotonic() + 60, total if type(total) is int and total > 0 else reserva))
        if self.ruta is not None:
            from .generador_modelos import guardar_atomico
            try:
                if self.ruta.resolve() == self.ruta:
                    ahora, reloj = time.time(), time.monotonic()
                    filas = [(ahora + (t - reloj), n) for t, n in self.consumos if t > reloj]
                    guardar_atomico(self.ruta, json.dumps(filas))
            except OSError as exc:
                print(f"[Groq] No se pudo guardar el saldo local de tokens: {exc}")


VENTANA = Ventana(Path(__file__).resolve().parents[1] / "temp" / "groq_consumos.json")


def duracion(valor):
    if not isinstance(valor, (str, int, float)) or isinstance(valor, bool):
        return None
    texto = str(valor).strip().lower()
    try:
        segundos = float(texto)
    except ValueError:
        m = re.fullmatch(r"(?:(\d+(?:\.\d+)?)m)?(?:(\d+(?:\.\d+)?)s)?", texto)
        if not m or not any(m.groups()):
            return None
        segundos = 60 * float(m[1] or 0) + float(m[2] or 0)
    return max(0., segundos) if math.isfinite(segundos) else None


def espera_429(respuesta, cuerpo_err):
    headers = getattr(respuesta, "headers", None)
    if hasattr(headers, "get"):
        for campo, divisor in (("retry-after", 1), ("Retry-After", 1), ("retry-after-ms", 1000),
                               ("x-ratelimit-reset-tokens", 1)):
            espera = duracion(headers.get(campo))
            if espera is not None:
                return espera / divisor
    m = re.search(r"try again in\s+(\d+(?:\.\d+)?)\s*(ms|s|m)\b", cuerpo_err, flags=re.I)
    if m:
        return float(m[1]) * {"ms": .001, "s": 1, "m": 60}[m[2].lower()]
    return None
