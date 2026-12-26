"""Recetas de poses locales en grados XYZ. La trayectoria pertenece al render."""
import hashlib
import json

from .recetas import CatalogoRecetas, aplicar_individual, claves, numero


LIMITES = {
    "torso": ((-20, 35), (-20, 20), (-35, 35)),
    "cabeza": ((-30, 30), (-25, 25), (-60, 60)),
    "brazo_izq": ((-160, 45), (-15, 90), (-55, 55)),
    "brazo_der": ((-160, 45), (-90, 15), (-55, 55)),
    "pierna_izq": ((-65, 45), (-10, 35), (-20, 20)),
    "pierna_der": ((-65, 45), (-35, 10), (-20, 20)),
}
FASES = (0, .25, .5, .75, 1)
INSTRUCCIONES = f"""Crea un gesto corporal expresivo low-poly. Cuatro campos obligatorios:
es_desplazamiento y velocidad_aprox idénticos a la ficha, duracion_ciclo (0.6 a 3 segundos)
y poses (lista de cinco objetos). Cada pose contiene t en orden {list(FASES)}, las seis
articulaciones obligatorias como arrays de tres grados Euler XYZ locales al padre, y opcionalmente
altura_z entre 0 y 0.35 metros sobre el apoyo. Límites inclusivos por eje: {json.dumps(LIMITES)}.
El frente es -Y. X negativa adelanta extremidades. Para caminar alterna piernas y brazos opuestos.
Anticipa a .25, marca la acción a .5 y el rebote a .75. Coordina mirada y manos.
Opcionales raíz: bucle (false para acción única), desfases (objeto parte: retraso en segundos 0..0.18).
Repite exactamente la primera al final. No incluyas
posición XY, orientación de la raíz, nombres de objetos ni otros campos."""


def _movimiento(datos):
    mueve = datos.get("es_desplazamiento")
    if type(mueve) is not bool:
        raise ValueError("es_desplazamiento debe ser booleano")
    velocidad = datos.get("velocidad_aprox")
    numero(velocidad, .1 if mueve else 0, 4 if mueve else 0, "velocidad_aprox")
    return {"es_desplazamiento": mueve, "velocidad_aprox": velocidad}


def _ficha(datos):
    # Una declaración breve de gesto no requiere inventar una trayectoria.
    mueve = datos.get("es_desplazamiento", False)
    return _movimiento(dict(datos, es_desplazamiento=mueve,
                            velocidad_aprox=datos.get("velocidad_aprox", 1.2 if mueve else 0)))


def validar_animacion(receta):
    claves(receta, ("duracion_ciclo", "poses", "es_desplazamiento", "velocidad_aprox"), ("bucle", "desfases"))
    if type(receta.get("bucle", True)) is not bool:
        raise ValueError("bucle debe ser booleano")
    claves(receta.get("desfases", {}), (), LIMITES)
    for k, valor in receta.get("desfases", {}).items():
        numero(valor, 0, .18, k)
    _movimiento(receta)
    numero(receta["duracion_ciclo"], .6, 3, "duracion_ciclo")
    poses = receta["poses"]
    if not isinstance(poses, list) or len(poses) != len(FASES):
        raise ValueError("Se necesitan exactamente cinco poses")
    for fase, pose in zip(FASES, poses):
        claves(pose, ("t", *LIMITES), ("altura_z",))
        numero(pose["t"], fase, fase, "t")
        numero(pose.get("altura_z", 0), 0, .35, "altura_z")
        for parte, limites in LIMITES.items():
            xyz = pose[parte]
            if not isinstance(xyz, list) or len(xyz) != 3:
                raise ValueError(f"{parte} requiere tres ángulos XYZ")
            for eje, valor, rango in zip("XYZ", xyz, limites):
                numero(valor, *rango, f"t={fase}, {parte}.{eje}")
    if all(all(p.get(k, 0) == poses[0].get(k, 0) for k in (*LIMITES, "altura_z")) for p in poses):
        raise ValueError("El gesto necesita movimiento")
    for parte in (*LIMITES, "altura_z"):
        if poses[0].get(parte, 0) != poses[-1].get(parte, 0):
            raise ValueError(f"El bucle no cierra en {parte}")


def compilar_ciclo(receta):
    """Curva cúbica periódica por eje. Solo se hornean muestras, nunca código del modelo.

    La media armónica conserva la velocidad al atravesar una pose en la misma
    dirección y frena en los extremos. No rebasa los límites de la receta.
    """
    validar_animacion(receta)
    poses = receta["poses"][:-1]
    n = len(poses)

    def canal(valores):
        pendientes = [valores[(i+1) % n] - valor for i, valor in enumerate(valores)]
        tangentes = [2*a*b/(a+b) if a*b > 0 else 0
                     for a, b in zip(pendientes[-1:] + pendientes[:-1], pendientes)]

        def evaluar(fase):
            x = (fase % 1) * n
            i = int(x) % n
            u = x - int(x)
            return (valores[i] + pendientes[i]*u*u*(3-2*u)
                    + u*(1-u)*((1-u)*tangentes[i] - u*tangentes[(i+1) % n]))
        return evaluar

    rotaciones = {parte: [canal(eje) for eje in zip(*(p[parte] for p in poses))]
                  for parte in LIMITES}
    altura = canal([p.get("altura_z", 0) for p in poses])

    def muestra(fases):
        return [tuple(c(fase) for c in rotaciones[parte])
                for parte, fase in zip(LIMITES, fases)], altura(fases[0]), 0.
    return muestra


def catalogo_animaciones(escenas=(), cabecera=None, *, directorio=None):
    from .animaciones import listar_animaciones
    return CatalogoRecetas("animaciones", dict(listar_animaciones()), validar_animacion, INSTRUCCIONES,
                           _ficha, escenas, cabecera, directorio=directorio)


_FALLIDOS = set()
_INSTRUCCIONES_GESTO = """Diseña un gesto expresivo para el rig 3D de la ficha. Solo JSON:
{"duracion_ciclo":1.4,"bucle":true,"pistas":[{"parte":"cabeza","grados":[-20,0,6],"desfase":0.04}]}.
Duración 0.6..4 segundos, bucle false para un solo gesto. De 1 a 24 partes de la lista, sin repetir.
grados XYZ locales -120..120 es la pose de impacto respecto al reposo. El motor añade anticipación
y rebote. desfase es fracción del ciclo 0..0.45, escalona el arrastre de cola y alas.
Coordina las piezas relacionadas, amplitudes opuestas en alas. El frente mira hacia -Y, arriba Z."""


def validar_gesto(receta, partes):
    claves(receta, ("duracion_ciclo", "bucle", "pistas"))
    numero(receta["duracion_ciclo"], .6, 4, "duracion_ciclo")
    if type(receta["bucle"]) is not bool:
        raise ValueError("bucle debe ser booleano")
    pistas = receta["pistas"]
    if not isinstance(pistas, list) or not 1 <= len(pistas) <= 24:
        raise ValueError("Se necesitan de 1 a 24 pistas")
    vistos = set()
    for pista in pistas:
        claves(pista, ("parte", "grados", "desfase"))
        parte = pista["parte"]
        if not isinstance(parte, str) or parte not in partes or parte in vistos:
            raise ValueError(f"Articulación desconocida o duplicada: {parte}")
        vistos.add(parte)
        numero(pista["desfase"], 0, .45, "desfase")
        xyz = pista["grados"]
        if not isinstance(xyz, list) or len(xyz) != 3 or not any(xyz):
            raise ValueError("Se requiere rotación XYZ con movimiento")
        for grado in xyz:
            numero(grado, -120, 120, parte)


def _gesto_local(partes, gesto):
    pistas = []
    for parte in partes:
        signo = -1 if "izq" in parte else 1
        if parte.startswith("ala"):
            grados = [0, signo*(52 if gesto else 12), 0]
        elif parte.startswith("cola"):
            grados = [6, 0, 27]
        elif parte == "cabeza":
            grados = [-22, 0, 6] if gesto else [5, 0, 8]
        elif parte.startswith(("mandibula", "tapa")) and gesto:
            grados = [34, 0, 0]
        elif parte.startswith("brazo") and gesto:
            grados = [-32, signo*14, 0]
        else:
            continue
        pistas.append(dict(parte=parte, grados=grados, desfase=.025*len(pistas)))
        if len(pistas) == 16:
            break
    if not pistas:
        pistas.append(dict(parte="raiz", grados=[0, 0, 24], desfase=0))
    return dict(pistas=pistas, duracion_ciclo=1.35 if gesto else 2.4, bucle=True)


def animar_modelo(raiz, ficha, directorio):
    from .animaciones import aplicar_gesto_modelo

    partes = {o["articulacion"]: o for o in raiz.children_recursive if o.get("articulacion")}
    gesto = ficha["animacion"]
    if not gesto and raiz.get("clase") != "criatura" and not raiz.get("flotar") and not raiz.get("giro"):
        return

    def aplicar(receta):
        validar_gesto(receta, partes)
        aplicar_gesto_modelo(raiz, partes, receta)

    if gesto:
        # Una pista para un ave no puede reutilizarse en una serpiente con el mismo gesto.
        rig = sorted(partes)
        detalle = ficha["descripcion_animacion"] or gesto
        solicitud = dict(modelo=ficha["nombre_slug"], gesto=gesto, descripcion=detalle, partes=rig)
        firma = hashlib.sha256(json.dumps(solicitud, sort_keys=True).encode()).hexdigest()[:20]
        ruta = directorio / f"{gesto}_{firma}.json"
        if aplicar_individual(ruta, "Gestos", solicitud, _INSTRUCCIONES_GESTO, aplicar, _FALLIDOS):
            return
        print(f"[Gestos] {gesto}: movimiento local de emergencia.")
    try:
        accion = _gesto_local(partes, gesto) if gesto or raiz.get("clase") == "criatura" else None
        aplicar_gesto_modelo(raiz, partes, accion)
    except Exception as exc:
        print(f"[Gestos] Se conserva la geometría de {raiz.name}: {exc}")
