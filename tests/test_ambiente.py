import itertools
import math
import unittest

from assets.animaciones import listar_animaciones
from assets.escenarios.metadatos import PLANTA_MODULAR
from assets.expresiones import listar_expresiones
from assets.generador_escenarios import ambiente_escenario, receta_local, validar_escenario
from assets.props import _franjas_mobiliario
from assets.vecinos import planificar_vecinos


class Ambientes(unittest.TestCase):
    def test_recetas_locales(self):
        for slug, tipo, tema in (("bosque", "exterior", "bosque"), ("santuario", "exterior", "mistico"),
                                 ("feria", "exterior", "mercado"), ("taller", "interior", "laboratorio"),
                                 ("archivo", "interior", "biblioteca")):
            for momento in ("dia", "atardecer", "noche"):
                with self.subTest(slug=slug, momento=momento):
                    receta = receta_local(dict(slug=slug, descripcion=slug, tipo=tipo, momento_dia=momento))
                    validar_escenario(receta)
                    self.assertEqual(receta.pop("ambiente"), tema)
                    self.assertEqual(ambiente_escenario(receta, slug), tema)
                    with self.assertRaisesRegex(ValueError, "ambiente"):
                        validar_escenario(dict(receta, ambiente="otro"))

    def test_hito_urbano(self):
        r = receta_local(dict(slug="bosque", descripcion="Pinos", tipo="exterior", momento_dia="dia"))
        r.pop("ambiente")
        r["arquitectura"][0] = dict(pieza="casa", centro=0, lado="fondo", distancia=10, ancho=6, fondo=4, alto=7)
        validar_escenario(r)
        self.assertEqual(ambiente_escenario(r, "plaza"), "urbano")

    def test_franjas_peatonales(self):
        for x0, x1, _, _, _ in _franjas_mobiliario("gran_calle", (-6, 6, -12, 12)):
            self.assertTrue(x1 < -3.1 or x0 > 3.1)
        for _, _, y0, y1, _ in _franjas_mobiliario("pueblo", (-8, 8, -9, 3)):
            self.assertTrue(y1 < -6.85 or y0 > -1.85)


class Multitud(unittest.TestCase):
    def setUp(self):
        self.escena = dict(personajes=[dict(nombre="leo", waypoint="centro")])
        self.info = dict(modo_luz="exterior", ambiente="mercado")

    def vecinos(self, **datos):
        return planificar_vecinos(dict(self.escena, **datos), self.info, PLANTA_MODULAR, [])

    def test_densidad_y_soledad(self):
        self.assertGreaterEqual(len(self.vecinos()), 6)
        self.assertEqual(len(self.vecinos(texto="Todos los vecinos aplaudieron")), 14)
        self.assertFalse(self.vecinos(texto="Todo el pueblo aplaudió", vecinos=False))
        self.assertFalse(self.vecinos(cantidad_vecinos=0))
        self.assertFalse(self.vecinos(texto="Leo caminaba solo por la plaza vacía"))
        self.info["ambiente"] = "bosque"
        self.assertFalse(self.vecinos())
        self.assertEqual(len(self.vecinos(texto="Los viajeros escucharon a Leo")), 4)
        self.info["modo_luz"] = "interior"
        self.assertFalse(self.vecinos())

    def test_obstaculos_mirada_y_reacciones(self):
        self.info["obstaculos_2d"] = [(-3, -1, 1, 3)]
        evento = dict(tipo="temblar", objetivo="reloj", momento=.4)
        datos = dict(vecinos=12, props_escena=[dict(tipo="reloj", posicion=[2, 0, 0])],
                     eventos_visuales=[evento])
        grupo = self.vecinos(**datos)
        self.assertEqual(grupo, self.vecinos(**datos))
        self.assertEqual(len({p["nombre"] for p in grupo}), 12)
        for p in grupo:
            x, y, _ = p["posicion"]
            self.assertFalse(-3.78 < x < -.22 and .22 < y < 3.78)
            self.assertAlmostEqual(math.degrees(math.atan2(2-x, y)), p["rotacion_z"])
            self.assertEqual(p["_reaccion"], evento)
            self.assertIn(p["animacion"], dict(listar_animaciones()))
            self.assertIn(p["expresion"], listar_expresiones())
            self.assertNotIn(p["animacion"], ("aplaudir", "saludar"))
        for a, b in itertools.combinations(grupo, 2):
            self.assertGreaterEqual(math.dist(a["posicion"], b["posicion"]), 1.72)
        self.info["obstaculos_2d"] = [(-6, 6, -6, 6)]
        self.assertFalse(self.vecinos(**datos))

    def test_instrucciones_y_conversacion(self):
        ficha = dict(nombre="mara", posicion=[3, 2, 0], rotacion_z=55, expresion="neutral", animacion="asentir")
        actor, = self.vecinos(vecinos=[ficha])
        for clave in ficha:
            self.assertEqual(actor[clave], ficha[clave])
        grupo = self.vecinos(conversacion_entre=["leo", "ana"],
                             personajes=[dict(nombre="leo", posicion=[-1, 0]), dict(nombre="ana", posicion=[1, 0])])
        self.assertTrue(any(p["animacion"] == "hablar_normal" for p in grupo))
        self.assertTrue(any(p["animacion"] == "asentir" for p in grupo))
