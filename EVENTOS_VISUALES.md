# Eventos visuales por escena

Cada entrada en `eventos_visuales` apunta al nombre o ID de un personaje o de un prop de la escena. Si hay varios objetos del mismo tipo, dales IDs distintos. Los eventos complementan la animación corporal. Se pueden omitir en guiones antiguos.

```json
[
  {
    "texto": "En este pueblo, si lees un libro desapareces.",
    "escenario": "pueblo",
    "duracion": 4,
    "tipo_plano": "plano_entero",
    "objetivo_camara": "leo",
    "movimiento": "fijo",
    "vecinos": false,
    "personajes": [
      {"nombre": "leo", "animacion": "idle_respirar", "prop_mano": "libro"}
    ],
    "eventos_visuales": [
      {"tipo": "interactuar_prop", "objetivo": "leo", "prop": "libro", "momento": "inicio"},
      {"tipo": "desaparecer", "objetivo": "leo", "momento": "mitad", "destello": true}
    ]
  }
]
```

## Tiempo

- `momento` acepta `inicio`, `mitad` (por defecto), `final` o una fracción entre 0 y 1. La transición se centra en ese instante y se ajusta para caber en la escena. `duracion` se mide en segundos.
- Para sincronizar la desaparición con la voz, añade `"palabra": "desapareces"` al segundo evento antes de generar las voces. Se usa la primera coincidencia. El orden de prioridad es la marca de voz con sus pausas, la estimación dentro del bloque de subtítulos y finalmente `momento`.
- En `interactuar_prop`, el instante marca el inicio del gesto y la duración incluye el tiempo de agarre. Sin duración, el personaje conserva el prop hasta `soltar` o hasta que termine la escena.

## Acciones

| Tipo | Parámetros y efecto |
| --- | --- |
| `desaparecer`, `aparecer` | Escala y visibilidad del conjunto. `destello` opcional. |
| `teletransportar` | Requiere `destino` como waypoint o posición `[x,y,z]`. Se mueve durante la ocultación y reaparece con destello. |
| `encoger`, `agrandar` | `factor` relativo a la escala anterior. De 0.05 a 0.99 o de 1.01 a 4, respectivamente. |
| `flotar`, `caer` | `altura` en metros, de 0.05 a 6. Si ya está en el aire, `caer` lo devuelve al suelo. |
| `temblar` | Vibración amortiguada. |
| `brillar`, `cambiar_color` | `color` en formato `#RRGGBB`, obligatorio para cambiar color. El brillo es temporal. |
| `interactuar_prop` | `objetivo` es el actor. `prop` identifica un objeto de mano por tipo o ID. `mano` acepta `der` o `izq`. `accion` acepta `acercar`, `sostener` o `soltar`. Para recoger un prop del suelo, decláralo en `props_escena` y referencia su ID. |

Cada escena se valida de forma independiente, con un máximo de 16 eventos. El generador puede pedir hasta dos correcciones. Al leer un guion local se omiten los eventos inválidos con un aviso. Para reglas complejas conviene declarar explícitamente el actor, el objeto y la consecuencia. La detección automática solo cubre la lectura de un libro y algunas condiciones sencillas.

## Verificación sin red

Desde la raíz del proyecto con las dependencias de Python instaladas y Blender 5.3 disponible en el PATH.

```powershell
python -m unittest discover -s tests
blender -b --factory-startup --python-exit-code 1 -P tests/comprobar_fluidez_blender.py -- --video
```

La prueba guarda el guion de ejemplo, tres PNG y el vídeo sin audio en `output/prueba_fluidez`. Para comprobar las curvas y los eventos sin renderizar usa `--sin-render` en lugar de `--video`.
