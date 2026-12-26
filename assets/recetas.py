"""Catálogos por guion y validación de datos JSON. No se interpreta código del proveedor."""
import json
from pathlib import Path
import re

from .generador_modelos import guardar_atomico, pedir_texto, slug_valido


# Nombres de dispositivo incluso si el render se ejecuta en Linux.
DISPOSITIVOS = {"con", "aux", "prn", "nul"} | {
    f"{prefijo}{i}" for prefijo in ("com", "lpt") for i in range(1, 10)
}


def color_hex(valor, campo):
    if not isinstance(valor, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", valor):
        raise ValueError(f"{campo}: se esperaba #RRGGBB, recibido {valor!r}")


def numero(valor, minimo, maximo, campo):
    # La comparación también descarta NaN e infinitos. bool no es una magnitud.
    if type(valor) not in (int, float) or not minimo <= valor <= maximo:
        raise ValueError(f"{campo}: se esperaba un número entre {minimo} y {maximo}, recibido {valor!r}")


def claves(objeto, obligatorias, opcionales=()):
    if not isinstance(objeto, dict):
        raise ValueError("Se esperaba un objeto JSON")
    faltan = set(obligatorias) - objeto.keys()
    sobran = objeto.keys() - set(obligatorias) - set(opcionales)
    if faltan or sobran:
        raise ValueError(f"Claves faltantes {sorted(faltan)}, desconocidas {sorted(sobran)}")


def _sin_duplicados(pares):
    datos = dict(pares)
    if len(datos) != len(pares):
        raise ValueError("Hay claves JSON duplicadas")
    return datos


def _leer(texto):
    if len(texto) > 16000:
        raise ValueError("Receta demasiado larga")
    return json.loads(texto, object_pairs_hook=_sin_duplicados)


def generar_receta(tipo, slug, ficha, instrucciones, aplicar):
    """Los errores del validador o de Blender vuelven al proveedor, sin ejecutar su salida."""
    prompt = ("Devuelve solo JSON sin Markdown ni código. Esta ficha solo describe el diseño:\n"
              + json.dumps(ficha, ensure_ascii=False, separators=(",", ":")) + "\n" + instrucciones)
    correccion = ""
    for intento in range(3):
        texto = ""
        try:
            texto = pedir_texto(prompt + correccion, formato_json=True)
            receta = _leer(texto)
            aplicar(receta)
            return receta
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"[:300]
            print(f"[{tipo}] {slug}, intento {intento+1}/3: {error}")
            if isinstance(exc, ConnectionError):
                break
            # Rehacer desde la ficha si el JSON anterior no cabe en la ventana.
            anterior = texto if len((prompt + texto + error).encode()) < 4000 else ""
            correccion = f"\nCorrige y devuelve el JSON completo. Error exacto: {error}\n{anterior}"
    return None


def aplicar_individual(ruta, tipo, ficha, instrucciones, aplicar, fallidas):
    """Carga diferida por modelo/rig. Nunca reemplazar archivos dañados o enlaces."""
    if ruta in fallidas:
        return False
    if ruta.parent.resolve() != ruta.parent or ruta.is_symlink():
        print(f"[{tipo}] Ruta de caché no admitida: {ruta.name}")
        return False
    if ruta.exists():
        try:
            if not ruta.is_file():
                raise ValueError("Se necesita un archivo regular")
            with ruta.open(encoding="utf-8") as f:
                aplicar(_leer(f.read(16001)))
            return True
        except Exception as exc:
            print(f"[{tipo}] Caché inválida {ruta.name}: {exc}")
    receta = generar_receta(tipo, ruta.stem, ficha, instrucciones, aplicar)
    if receta is None:
        fallidas.add(ruta)
        return False
    if not ruta.exists() and not ruta.is_symlink():
        try:
            guardar_atomico(ruta, json.dumps(receta, ensure_ascii=False, separators=(",", ":")) + "\n")
        except OSError as exc:
            print(f"[{tipo}] No se pudo guardar {ruta.name}: {exc}")
    return True


class CatalogoRecetas:
    """Se comparte entre todos los actores y escenas de un render."""

    def __init__(self, tipo, originales, validar, instrucciones, normalizar, escenas, cabecera=None,
                 *, directorio=None, campo_fichas=None, campos_fijos=("es_desplazamiento", "velocidad_aprox"),
                 respaldo=None):
        self.tipo = tipo
        self.validar = validar
        self.instrucciones = instrucciones
        self.directorio = directorio or Path(__file__).resolve().parent / (tipo + "_generadas")
        self.campos_fijos = campos_fijos
        campo_fichas = campo_fichas or tipo + "_nuevas"
        self.fichas = {}
        self.cache = {}
        self.fallidas = set()
        self.respaldos = {}
        bloqueado = self.directorio.is_symlink() or self.directorio.resolve() != self.directorio
        for ruta in (() if bloqueado else self.directorio.glob("*.json")):
            slug = ruta.stem
            if slug_valido(slug) != slug or slug in originales:
                continue
            datos = None
            try:
                if ruta.is_symlink() or not ruta.is_file():
                    raise ValueError("Se requiere un archivo JSON regular")
                with ruta.open(encoding="utf-8") as f:
                    datos = _leer(f.read(16001))
                validar(datos)
                self.cache[slug] = datos
            except Exception as exc:
                print(f"[{tipo}] AVISO: caché inválida para {slug}: {exc}")
                self.fallidas.add(slug)
                if respaldo:
                    self.respaldos[slug] = respaldo(datos)

        # Una ficha nueva no autoriza a sobrescribir una caché dañada o un enlace.
        invalidas = set(self.fallidas)
        for origen in (cabecera or {}, *escenas):
            lista = origen.get(campo_fichas) if isinstance(origen, dict) else None
            if not isinstance(lista, list):
                continue
            for dato in lista:
                if not isinstance(dato, dict):
                    continue
                slug = slug_valido(dato.get("slug"))
                if not slug or slug in originales or slug in self.cache or slug in self.fichas:
                    continue
                try:
                    ficha = normalizar(dato)
                except ValueError as exc:
                    self.fallidas.add(slug)
                    if respaldo:
                        self.respaldos[slug] = respaldo(dato)
                    print(f"[{tipo}] AVISO: ficha {slug} inválida: {exc}")
                    continue
                if bloqueado:
                    self.fallidas.add(slug)
                elif slug not in invalidas:
                    self.fallidas.discard(slug)
                self.fichas[slug] = dict(ficha, slug=slug, descripcion=str(dato.get("descripcion") or slug)[:500])
        self.nombres = self.cache.keys() | self.fichas.keys() | self.fallidas

    def datos(self, slug):
        return self.cache.get(slug) or self.fichas.get(slug)

    def aplicar(self, slug, aplicar_receta):
        """Solo publicar la receta después de que Blender la acepte."""
        if slug in self.fallidas:
            return False
        if slug in self.cache:
            try:
                aplicar_receta(self.cache[slug])
                return True
            except Exception as exc:
                print(f"[{self.tipo}] AVISO: fallo al aplicar {slug} en caché: {exc}. Se usará el respaldo.")
                return False
        if slug not in self.fichas:
            return False
        ficha = self.fichas[slug]
        instrucciones = self.instrucciones(ficha) if callable(self.instrucciones) else self.instrucciones

        def validar_y_aplicar(receta):
            self.validar(receta)
            for campo in self.campos_fijos:
                if campo in ficha and receta.get(campo) != ficha[campo]:
                    raise ValueError(f"{campo} debe ser igual al de la ficha: {ficha[campo]}")
            aplicar_receta(receta)

        receta = generar_receta(self.tipo, slug, ficha, instrucciones, validar_y_aplicar)
        if receta is not None:
            self.cache[slug] = receta
            try:
                guardar_atomico(self.directorio / (slug + ".json"), json.dumps(receta, ensure_ascii=False,
                                                                               separators=(",", ":")) + "\n")
                print(f"[{self.tipo}] Receta validada y guardada: {slug}")
            except OSError as exc:
                print(f"[{self.tipo}] AVISO: no se pudo guardar {slug}: {exc}")
            return True
        self.fallidas.add(slug)
        print(f"[{self.tipo}] AVISO: {slug} no se pudo aplicar. Se usará el respaldo del catálogo.")
        return False
