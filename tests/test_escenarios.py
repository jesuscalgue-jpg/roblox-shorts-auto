"""Pruebas sin red. Ejecutar python -m unittest discover -s tests."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assets import generador_escenarios as gen


FICHA = {"slug": "mercado_azahar", "tipo": "exterior", "momento_dia": "dia",
         "descripcion": "Mercado de flores con toldos a rayas y casas de colores"}


def mercado():
    def casa(lado, centro, alto):
        return dict(pieza="casa", lado=lado, centro=centro, distancia=10, ancho=5.8, fondo=4, alto=alto)

    return {
        "tipo": "exterior", "momento_dia": "dia", "estilo": "toldos",
        "paleta": {"cielo": "#4AA9F8", "horizonte": "#CFF7FF", "suelo": "#AF9F90",
                   "acera": "#F8D8AD", "fachada": "#F9B567", "secundaria": "#52BAAB",
                   "techo": "#38436B", "marco": "#FFF6DA", "acento": "#E94953"},
        "iluminacion": {"color": "#FFF0D6", "intensidad": 3.5},
        "arquitectura": [
            casa("fondo", -6.4, 6.5),
            dict(casa("fondo", 0, 7.5), pieza="edificio", rotulo="Mercado Azahar"),
            casa("fondo", 6.4, 6.6),
            casa("derecha", 0, 7.8), casa("izquierda", -2, 6.8),
        ],
    }


def sala():
    r = mercado()
    r.update(tipo="interior", estilo="libreria", momento_dia="noche",
             iluminacion={"color": "#95BEFF", "intensidad": 1.3},
             arquitectura=[
                 dict(pieza="mostrador", rotulo="Libros", lado="fondo", centro=0,
                      distancia=8, ancho=5, fondo=1, alto=1.2),
                 *(dict(pieza="columna", lado="fondo", centro=s*4, distancia=8.5,
                        ancho=.7, fondo=.7, alto=5.5) for s in (-1, 1))])
    r["paleta"].update(cielo="#162953", horizonte="#345993")
    return r


class Escenarios(unittest.TestCase):
    def setUp(self):
        carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(carpeta.cleanup)
        self.ruta = Path(carpeta.name) / "escenarios_generados"
        self.archivo = self.ruta / (FICHA["slug"] + ".json")
        self.enterContext(patch.object(gen, "DIRECTORIO", self.ruta))
        self.pedir = self.enterContext(patch("assets.recetas.pedir_texto"))

    def test_restricciones(self):
        gen.validar_escenario(mercado())
        gen.validar_escenario(sala())
        for campo, valor in (("alto", 6), ("ancho", True), ("alto", float("nan")),
                             ("pieza", "python"), ("distancia", 3), ("centro", 0),
                             ("rotulo", "__import__('os')"), ("codigo", "print(1)")):
            with self.subTest(campo=campo, valor=valor), self.assertRaises(ValueError):
                r = mercado()
                r["arquitectura"][0][campo] = valor
                gen.validar_escenario(r)
        for campo, valor in (("suelo", "#888888"), ("acera", "#AF9F90"),
                             ("cielo", "#FFFFFF"), ("horizonte", "red")):
            with self.subTest(campo=campo), self.assertRaises(ValueError):
                r = mercado()
                r["paleta"][campo] = valor
                gen.validar_escenario(r)
        with self.assertRaisesRegex(ValueError, "iluminacion.color"):
            r = sala()
            r["iluminacion"]["color"] = "#FFAA66"
            gen.validar_escenario(r)

    def test_nombres_reservados_y_rutas(self):
        fichas = [dict(FICHA, slug=s) for s in ("../a", "C:/file", "con", "tienda", "calle", "plaza", "_modular")]
        self.assertFalse(gen.catalogo_escenarios([dict(escenarios_nuevos=fichas)]).nombres)
        self.pedir.assert_not_called()

    def test_reintentos_y_cache(self):
        slug = FICHA["slug"]
        catalogo = gen.catalogo_escenarios(cabecera=dict(escenarios_nuevos=[FICHA]))
        mala = mercado()
        mala["arquitectura"][0]["distancia"] = 1
        self.pedir.side_effect = ['{"tipo":"x","tipo":"y"}', json.dumps(mala), json.dumps(mercado())]
        self.assertTrue(catalogo.aplicar(slug, lambda r: self.assertFalse(self.archivo.exists())))
        self.assertIn("claves JSON duplicadas", self.pedir.call_args_list[1].args[0])
        self.assertIn("arquitectura[0] invade la zona central", self.pedir.call_args.args[0])
        self.assertTrue(self.archivo.is_file())
        self.assertTrue(gen.catalogo_escenarios().aplicar(slug, lambda r: self.assertEqual(r, mercado())))
        self.assertEqual(self.pedir.call_count, 3)

    def test_cache_invalida_no_se_ejecuta_ni_sobrescribe(self):
        self.ruta.mkdir()
        self.archivo.write_text('{"tipo":"interior","codigo":"print(1)"}', encoding="utf-8")
        self.assertEqual(gen.catalogo_escenarios().respaldos[FICHA["slug"]], "tienda")
        catalogo = gen.catalogo_escenarios([dict(escenarios_nuevos=[FICHA])])
        self.assertFalse(catalogo.aplicar(FICHA["slug"], self.fail))
        self.pedir.assert_not_called()

    def test_respeta_tipo_y_momento(self):
        catalogo = gen.catalogo_escenarios([dict(escenarios_nuevos=[FICHA])])
        tarde = mercado()
        tarde.update(momento_dia="atardecer", iluminacion={"color": "#FFAC62", "intensidad": 2.8})
        tarde["paleta"].update(cielo="#8764DC", horizonte="#FFAF72")
        self.pedir.side_effect = [json.dumps(sala()), json.dumps(tarde), json.dumps(mercado())]
        self.assertTrue(catalogo.aplicar(FICHA["slug"], lambda r: self.assertEqual(r, mercado())))
        self.assertIn("tipo debe ser igual", self.pedir.call_args_list[1].args[0])
        self.assertIn("momento_dia debe ser igual", self.pedir.call_args.args[0])

    def test_sin_proveedor_no_repite_por_escena(self):
        catalogo = gen.catalogo_escenarios([dict(escenarios_nuevos=[FICHA])])
        self.pedir.side_effect = ConnectionError("sin proveedor")
        for _ in range(2):
            self.assertFalse(catalogo.aplicar(FICHA["slug"], self.fail))
        self.pedir.assert_called_once()
        self.assertFalse(self.archivo.exists())

    def test_fallo_de_construccion(self):
        def fallo(r):
            raise RuntimeError("error simulado al construir")

        catalogo = gen.catalogo_escenarios([dict(escenarios_nuevos=[FICHA])])
        self.pedir.return_value = json.dumps(mercado())
        for _ in range(2):
            self.assertFalse(catalogo.aplicar(FICHA["slug"], fallo))
        self.assertIn("RuntimeError: error simulado al construir", self.pedir.call_args.args[0])
        self.assertEqual(self.pedir.call_count, 3)
        self.assertFalse(self.archivo.exists())

    def test_guion_conserva_solo_fichas_usadas(self):
        import generar_guion as g

        escenas = [dict(escenario=FICHA["slug"], texto="Los vecinos miraron al vendedor y se echaron a reír.",
                        personajes=[dict(nombre="leo", waypoint="derecha")]) for _ in range(24)]
        escenas[0]["escenario"] = "calle"
        escenas[1]["escenario"] = "sin_declarar"
        cabecera = dict(escenarios_nuevos=[FICHA, dict(FICHA, slug="sin_usar")])
        limpias, _ = g.sanitizar_y_validar_escenas(escenas, cabecera)
        self.assertEqual([e["escenario"] for e in limpias[:3]], ["gran_calle", "pueblo", FICHA["slug"]])
        self.assertEqual(limpias[2]["escenarios_nuevos"], [FICHA])
        self.assertEqual(limpias[2]["personajes"][0]["posicion"], [2.6, .6, 0])
        self.assertEqual(sum("escenarios_nuevos" in e for e in limpias), 1)
        self.pedir.assert_not_called()
