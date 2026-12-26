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

Cada escena se valida de forma independiente, con un máximo de 16 eventos. El generador puede pedir hasta dos correcciones. Al leer un guion local se omiten los eventos inválidos con un aviso. Para reglas complejas declara el actor, el objeto y la consecuencia. La detección automática reconoce la lectura, algunas condiciones sencillas y frases como «Bruma se agrandó» cuando Bruma ya está en el plano.

## Criaturas y objetos originales

Declara el modelo en su primera escena y reutiliza su identificador en las siguientes. Elige `clase` entre `criatura`, `mitico` y `prop`. Para objetos de mano usa `ubicacion` igual a `mano` y pon el identificador en `prop_mano` del personaje. La instancia de suelo puede tener un gesto diferente en cada plano.

```json
{
  "texto": "Bruma abrió las alas y encendió el cielo.",
  "escenario": "parque",
  "duracion": 2,
  "personajes": [{"nombre":"leo","animacion":"senalar_arriba","expresion":"shock"}],
  "props_nuevos": [{
    "nombre_slug":"draco_boreal","clase":"criatura","ubicacion":"suelo",
    "descripcion":"Dragón turquesa de alas ámbar y corona luminosa",
    "tamano_aprox_metros":3.1,"color_principal":"#16C8B2"
  }],
  "props_escena": [{
    "tipo":"draco_boreal","id":"bruma","waypoint":"derecha",
    "animacion":"abrir_aurora","descripcion_animacion":"Extiende las alas y sacude la cola"
  }],
  "eventos_visuales": [{"tipo":"brillar","objetivo":"bruma","palabra":"encendió"}]
}
```

El motor toma la descripción para diseñar de 2 a 64 piezas con pivotes. En `assets/generados/` guarda los modelos JSON y en `gestos/` los movimientos según las articulaciones disponibles. Solo publica una receta después de validarla y aplicarla en Blender. Si faltan credenciales o fallan los intentos, avisa y usa un diseño local temporal. Las plantillas antiguas de modelos se leen como datos.

Para un gesto humano se usa `animaciones_nuevas` con `slug`, `descripcion`, `es_desplazamiento` y `velocidad_aprox` en m/s. La receta puede especificar `bucle` y `desfases` en segundos por articulación. Los gestos de criaturas usan `desfase` como fracción del ciclo. El evento desplaza la raíz, así que las alas y la cola mantienen sus movimientos locales.

En `escenarios_nuevos` declara `slug`, `tipo` (interior o exterior), `momento_dia` y `descripcion`. La receta del escenario puede repetir un motivo tridimensional propio en varios hitos del perímetro y variar sus dimensiones. El ejemplo de prueba construye un santuario de cristales.

## Verificación sin red

Desde la raíz del proyecto con las dependencias de Python instaladas y Blender 5.3 disponible en el PATH.

```powershell
python -m unittest discover -s tests
blender -b --factory-startup --python-exit-code 1 -P tests/comprobar_fluidez_blender.py -- --video
blender -b --factory-startup --python-exit-code 1 -P tests/comprobar_criatura_blender.py -- --video
```

La prueba guarda el guion de ejemplo, tres PNG y el vídeo sin audio en `output/prueba_fluidez`. Para comprobar las curvas y los eventos sin renderizar usa `--sin-render` en lugar de `--video`.

La prueba de criatura usa respuestas simuladas, una caché temporal vacía y el render real. Guarda dos fotogramas y el clip de 36 fotogramas en `output/prueba_criatura`.
