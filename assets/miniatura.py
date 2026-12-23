"""Portada vertical a partir de los planos del guion y sus clips renderizados."""
import io
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont, ImageStat


def elegir_texto_miniatura(propuesta, titulo):
    palabras_titulo = " ".join(re.findall(r"[^\W_]+", titulo.upper()))
    for frase in (propuesta, "VAYA REGLITA", "AQUÍ MANDAN ELLOS", "PUEBLO PATAS ARRIBA"):
        if not isinstance(frase, str):
            continue
        palabras = re.findall(r"[^\W_]+", frase.upper())
        texto = " ".join(palabras)
        if 2 <= len(palabras) <= 4 and f" {texto} " not in f" {palabras_titulo} ":
            return texto
    return "MENUDO LÍO"


def candidatos_portada(clips, duraciones, escenas):
    amplios = {"plano_general", "plano_general_amplio", "plano_abierto", "plano_elevado", "esquina_alta"}
    candidatos = []
    for i, (clip, duracion) in enumerate(zip(clips, duraciones)):
        escena = escenas[i] if escenas else {}
        vecinos = escena.get("vecinos", escena.get("cantidad_vecinos", 0))
        extras = len(vecinos) if isinstance(vecinos, list) else int(vecinos or 0)
        reparto = len(escena.get("personajes", [])) + extras
        planos = escena.get("planos_camara")
        if escena.get("plano") or not planos:
            planos = [{"camara": escena.get("plano") or escena.get("camara"), "t": 0}]
        planos = sorted(planos, key=lambda p: p.get("t", 0))
        for j, plano in enumerate(planos):
            inicio = duracion * plano.get("t", 0) if j else 0
            fin = duracion * planos[j + 1]["t"] if j + 1 < len(planos) else duracion
            if j and plano.get("transicion") == "suave":
                inicio += plano.get("duracion_transicion", 0.5)
            if fin > inicio:
                prioridad = (plano.get("camara") in amplios, reparto)
                candidatos.append((prioridad, clip, inicio, fin))
    return sorted(candidatos, key=lambda c: c[0], reverse=True)


def rotular(imagen, texto):
    dibujo = ImageDraw.Draw(imagen)
    palabras = texto.split()
    variantes = [texto] + [" ".join(palabras[:i]) + "\n" + " ".join(palabras[i:])
                           for i in range(1, len(palabras))]
    for nombre in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "LiberationSans-Bold.ttf"):
        try:
            fuente_base = ImageFont.truetype(nombre, 108)
            break
        except OSError:
            continue
    else:
        raise RuntimeError("Instala una fuente gruesa DejaVu Sans, Arial o Liberation Sans.")
    for tamano in range(108, 11, -2):
        fuente = fuente_base.font_variant(size=tamano)
        borde = max(2, tamano // 15)
        for variante in variantes:
            estilo = dict(font=fuente, spacing=4, align="center", anchor="mm", stroke_width=borde)
            caja = dibujo.multiline_textbbox((0, 0), variante, **estilo)
            if caja[2] - caja[0] <= imagen.width * 0.76:
                x, y = imagen.width // 2, int(imagen.height * 0.32)
                dibujo.multiline_text((x+4, y+6), variante, fill="#242424", stroke_fill="#242424", **estilo)
                dibujo.multiline_text((x, y), variante, fill="#FFE249", stroke_fill="black", **estilo)
                return
    raise ValueError("El rótulo es demasiado largo para los márgenes de la portada.")


def generar_miniatura(ffmpeg, clips, duraciones, escenas, metadata, destino):
    texto = elegir_texto_miniatura(metadata.get("texto_miniatura"), metadata.get("title", ""))
    for _, clip, inicio, fin in candidatos_portada(clips, duraciones, escenas):
        for fraccion in (0.50, 0.30, 0.70):
            instante = inicio + (fin - inicio) * fraccion
            datos = subprocess.check_output([
                ffmpeg, "-v", "error", "-ss", f"{instante:.6f}", "-i", str(clip),
                "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "pipe:1",
            ])
            if not datos:
                continue
            with Image.open(io.BytesIO(datos)) as fotograma:
                muestra = fotograma.convert("L").resize((64, 64))
                brillo = ImageStat.Stat(muestra)
                if brillo.mean[0] < 12 or brillo.stddev[0] < 5:
                    continue
                imagen = fotograma.convert("RGB").resize((1080, 1920), Image.Resampling.LANCZOS)
            rotular(imagen, texto)
            imagen.save(destino, quality=91)
            print(f"[OK] {destino} desde {clip} ({instante:.2f} s), rótulo: {texto}")
            return
    raise RuntimeError("No se encontró un fotograma visible para la miniatura.")
