"""Contratos JSON y guion sin Blender ni red. python -m unittest discover -s tests"""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from assets import generador_accesorios as acc, generador_ropa as ropa


PIRATA = dict(slug="pirata", descripcion="Abrigo a rayas con cinturón y botas",
              estilo="aventura", colores_sugeridos=["#B91C30", "#FFF4DD"])
PARCHE = dict(slug="parche_ojo", descripcion="Parche de cuero izquierdo", punto_anclaje="ojo_izq")
MOCHILA = dict(slug="mochila", descripcion="Mochila escolar azul con bolsillo", punto_anclaje="espalda")
FICHAS = dict(ropa_nueva=[PIRATA], accesorios_nuevos=[PARCHE, MOCHILA])
TRAJE = dict(torso=dict(color_base="#B91C30", color_secundario="#FFF4DD", patron="rayas_horizontales",
                         tiene_cinturon=True, color_cinturon="#56311E", tiene_botones=True, color_botones="#FFBD40"),
             brazos=dict(color_mangas="#862038", manga_corta=True),
             piernas=dict(color_pantalon="#24325C", botas=True, color_botas="#492819"), rugosidad=.68)


def pieza(escala, posicion=(0, 0, 0), color="#231C27", forma="cubo", rotacion=(0, 0, 0)):
    return dict(forma=forma, escala=list(escala), posicion=list(posicion), rotacion=list(rotacion),
                color=color, rugosidad=.49)


OJO = dict(punto_anclaje="ojo_izq", piezas=[
    pieza((.172, .148, .034), forma="cilindro", rotacion=(90, 0, 0)),
    pieza((.114, .014, .094), (0, -.02, 0), "#443143", "esfera"),
    pieza((.039, .039, .013), (0, -.03, 0), "#F5BE42", "toro", (90, 0, 0)),
    pieza((.19, .018, .027), (0, 0, .04), "#231C27")])
BOLSA = dict(punto_anclaje="espalda", piezas=[
    pieza((.54, .24, .58), (0, .118, 0), "#2857B9"),
    pieza((.42, .11, .26), (0, .275, -.11), "#103789"),
    pieza((.36, .02, .02), (0, .33, -.03), "#F2C23A"),
    pieza((.03, .02, .057), (-.12, .344, -.053), "#F2C23A"),
    pieza((.11, .02, .11), (0, .245, .154), "#FFF4DD", rotacion=(0, 45, 0)),
    pieza((.07, .02, .07), (0, .259, .154), "#F2C23A", rotacion=(0, 45, 0)),
    *(pieza((.065, .04, .54), (s*.19, .012, .04), "#103789") for s in (-1, 1)),
    pieza((.15, .12, .045), (0, .095, .30), "#12317A", "cinta", (90, 0, 0))])


class Vestuario(unittest.TestCase):
    def setUp(self):
        temporal = self.enterContext(tempfile.TemporaryDirectory())
        for modulo in (acc, ropa):
            ruta = Path(temporal).resolve() / modulo.DIRECTORIO.name
            self.enterContext(patch.object(modulo, "DIRECTORIO", ruta))
        self.pedir = self.enterContext(patch("assets.recetas.pedir_texto"))

    def test_esquema_ropa(self):
        r = deepcopy(TRAJE)
        r["torso"].pop("patron")
        ropa.validar_ropa(r)
        for patron in ropa.PATRONES:
            r["torso"]["patron"] = patron
            ropa.validar_ropa(r)
        for zona, campo, valor in (("torso", "patron", "python"), ("brazos", "manga_corta", 1),
                                  ("piernas", "botas", "true"), ("torso", "codigo", "import os"),
                                  ("torso", "color_base", "FF0000"), ("piernas", "color_botas", "#00ZZ00"),
                                  ("brazos", "color_mangas", None)):
            with self.subTest(campo=campo), self.assertRaises(ValueError):
                r = deepcopy(TRAJE)
                r[zona][campo] = valor
                ropa.validar_ropa(r)
        for valor in (False, 1.5, 0, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                ropa.validar_ropa(dict(TRAJE, rugosidad=valor))

    def test_geometria_y_anclajes(self):
        for punto in acc.ANCLAJES:
            acc.validar_accesorio(dict(punto_anclaje=punto, piezas=[pieza((.04, .04, .04))]))
        acc.validar_accesorio(BOLSA)
        acc.validar_accesorio(OJO)
        with self.assertRaisesRegex(ValueError, "contacto"):
            acc.validar_accesorio(dict(BOLSA, piezas=[pieza((.10, .10, .10), (0, .26, -.8))]))
        for cambio in (dict(forma="script"), dict(escala=[0, .01, .01]), dict(color="azul"),
                       dict(escala=[.8, .03, .04]), dict(posicion=[0, 0, .09]),
                       dict(rotacion=[0, 0, 90]), dict(rotacion=[0, 0, 360]),
                       dict(posicion=[0, True, 0]), dict(rugosidad=-1), dict(exec="pass")):
            with self.subTest(cambio=cambio), self.assertRaises(ValueError):
                acc.validar_accesorio(dict(OJO, piezas=[dict(OJO["piezas"][0], **cambio)]))
        for cambio in (dict(piezas=[]), dict(piezas=OJO["piezas"]*9), dict(punto_anclaje="root"),
                       dict(cubre_rostro=True), dict(piezas="print(1)")):
            with self.assertRaises(ValueError):
                acc.validar_accesorio(dict(OJO, **cambio))

    def test_solo_mascara_o_casco_pueden_tapar_la_cara(self):
        cara = dict(punto_anclaje="cabeza", piezas=[pieza((.45, .05, .40), (0, -.29, -.25))])
        with self.assertRaises(ValueError):
            acc.validar_accesorio(cara)
        self.pedir.return_value = json.dumps(dict(cara, cubre_rostro=True))
        fichas = [dict(slug=s, descripcion=s, punto_anclaje="cabeza") for s in ("sombrero", "casco")]
        catalogo = acc.catalogo_accesorios(cabecera=dict(accesorios_nuevos=fichas))
        self.assertFalse(catalogo.aplicar("sombrero", self.fail))
        self.assertFalse((acc.DIRECTORIO / "sombrero.json").exists())
        self.assertTrue(catalogo.aplicar("casco", lambda r: None))

    def test_reparacion_y_reutilizacion(self):
        for modulo, crear, slug, receta, mala in (
            (ropa, ropa.catalogo_ropa, "pirata", TRAJE, dict(TRAJE, rugosidad=True)),
            (acc, acc.catalogo_accesorios, "parche_ojo", OJO, dict(OJO, punto_anclaje="ojo_der")),
        ):
            with self.subTest(slug=slug):
                ruta = modulo.DIRECTORIO / (slug+".json")
                self.pedir.reset_mock()
                self.pedir.side_effect = ['{"a":1,"a":2}', json.dumps(mala), json.dumps(receta)]
                catalogo = crear([FICHAS])
                self.assertTrue(catalogo.aplicar(slug, lambda r: self.assertFalse(ruta.exists())))
                self.assertIn("claves JSON duplicadas", self.pedir.call_args_list[1].args[0])
                self.assertTrue(self.pedir.call_args.kwargs["formato_json"])
                self.assertEqual(json.loads(ruta.read_text()), receta)
                self.assertTrue(crear().aplicar(slug, lambda r: self.assertEqual(r, receta)))
                self.assertEqual(self.pedir.call_count, 3)

    def test_cache_danada_y_nombres_reservados(self):
        for modulo, crear, slug in ((ropa, ropa.catalogo_ropa, "pirata"), (acc, acc.catalogo_accesorios, "mochila")):
            modulo.DIRECTORIO.mkdir()
            ruta = modulo.DIRECTORIO / (slug+".json")
            ruta.write_text("import os")
            self.assertFalse(crear([FICHAS]).aplicar(slug, self.fail))
            self.assertEqual(ruta.read_text(), "import os")
        nombres = ("../archivo", "con", "c:/ruta", "lpt1", "chaleco")
        self.assertFalse(ropa.catalogo_ropa([dict(ropa_nueva=[dict(PIRATA, slug=s) for s in nombres])]).fichas)
        fichas = [dict(PARCHE, slug=s) for s in (*nombres, "corona", "gafas_sol", "mochila_espalda")]
        self.assertFalse(acc.catalogo_accesorios([dict(accesorios_nuevos=fichas)]).fichas)
        self.pedir.assert_not_called()

    def test_slots_y_catalogo_preferente(self):
        derecha = dict(PARCHE, slug="monoculo", punto_anclaje="ojo_der")
        repetida = dict(MOCHILA, slug="corona")
        cat = acc.catalogo_accesorios([dict(accesorios_nuevos=[PARCHE, derecha, repetida, MOCHILA])])
        self.assertNotIn("corona", cat.nombres)
        lista = ["corona", "parche_ojo", "monoculo", "gafas_sol", "mochila", "capa"]
        self.assertEqual(list(acc.seleccionar_accesorios(lista, cat)), ["cabeza", "ojo_izq", "ojo_der", "espalda"])
        self.assertEqual(list(acc.seleccionar_accesorios(["gafas_sol", "monoculo"], cat)), ["ojos"])
        self.pedir.assert_not_called()

    def test_guion_principales_y_vecinos(self):
        import generar_guion as g

        escenas = [dict(escenario="tienda", texto="Los vecinos miraron al vendedor y se echaron a reír.",
                        personajes=[dict(nombre="leo", waypoint="derecha")]) for _ in range(24)]
        escenas[1]["personajes"][0].update(atuendo="pirata", accesorios=["parche_ojo", "sin_ficha", "corona"])
        escenas[2]["vecinos"] = [dict(nombre="ana", tipo="nino", atuendo="pirata",
                                       accesorios=[dict(nombre="mochila"), "capa"])]
        escenas[-1]["accesorios_nuevos"] = [MOCHILA]
        cabecera = dict(ropa_nueva=[PIRATA, dict(PIRATA, slug="sin_usar")], accesorios_nuevos=[PARCHE])
        limpias, _ = g.sanitizar_y_validar_escenas(escenas, cabecera)
        self.assertNotIn("atuendo", limpias[0]["personajes"][0])
        self.assertEqual(limpias[1]["ropa_nueva"], [PIRATA])
        self.assertEqual(limpias[1]["accesorios_nuevos"], [PARCHE])
        self.assertEqual(limpias[2]["accesorios_nuevos"], [MOCHILA])
        self.assertEqual(limpias[2]["personajes"][0]["accesorios"], [dict(nombre="parche_ojo"), dict(nombre="corona")])
        self.assertEqual(limpias[2]["vecinos"][0]["accesorios"], [dict(nombre="mochila")])
        self.assertEqual(limpias[2]["vecinos"][0]["atuendo"], "pirata")
        self.assertEqual(sum("ropa_nueva" in e for e in limpias), 1)
        self.assertEqual(sum("accesorios_nuevos" in e for e in limpias), 2)
        self.pedir.assert_not_called()
