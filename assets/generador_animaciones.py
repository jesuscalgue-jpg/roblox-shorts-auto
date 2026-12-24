"""Recetas de poses locales en grados XYZ. La trayectoria pertenece al render."""
import json

from .recetas import CatalogoRecetas, claves, numero


LIMITES = {
    "torso": ((-20, 35), (-20, 20), (-35, 35)),
    "cabeza": ((-30, 30), (-25, 25), (-60, 60)),
    "brazo_izq": ((-160, 45), (-15, 90), (-55, 55)),
    "brazo_der": ((-160, 45), (-90, 15), (-55, 55)),
    "pierna_izq": ((-65, 45), (-10, 35), (-20, 20)),
    "pierna_der": ((-65, 45), (-35, 10), (-20, 20)),
}
FASES = (0, .25, .5, .75, 1)
INSTRUCCIONES = f"""Crea un bucle corporal low-poly. Solo cuatro campos raíz:
es_desplazamiento y velocidad_aprox idénticos a la ficha, duracion_ciclo (0.6 a 3 segundos)
y poses (lista de cinco objetos). Cada pose contiene t en orden {list(FASES)}, las seis
articulaciones obligatorias como arrays de tres grados Euler XYZ locales al padre, y opcionalmente
altura_z entre 0 y 0.35 metros sobre el apoyo. Límites inclusivos por eje: {json.dumps(LIMITES)}.
El frente es -Y. X negativa adelanta extremidades. Para caminar alterna piernas y brazos opuestos.
Marca la preparación, acción y recuperación. Si manipula un objeto, coordina mirada y manos.
Repite exactamente la primera al final. No incluyas
posición XY, orientación de la raíz, nombres de objetos ni otros campos."""


def _movimiento(datos):
    mueve = datos.get("es_desplazamiento")
    if type(mueve) is not bool:
        raise ValueError("es_desplazamiento debe ser booleano")
    velocidad = datos.get("velocidad_aprox")
    numero(velocidad, .1 if mueve else 0, 4 if mueve else 0, "velocidad_aprox")
    return {"es_desplazamiento": mueve, "velocidad_aprox": velocidad}


def validar_animacion(receta):
    claves(receta, ("duracion_ciclo", "poses", "es_desplazamiento", "velocidad_aprox"))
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
                           _movimiento, escenas, cabecera, directorio=directorio)
