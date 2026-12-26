import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import unir_clips
from control_short import validar_originalidad, verificar_subida, registrar_montaje, huella_guion


class ControlShort(unittest.TestCase):
    def test_historial_diciembre(self):
        anterior = {
            "titulo": "En este pueblo cada vez que cantas te vuelven piedra",
            "premisa": "En este pueblo, cantar convierte a la gente en piedra; un niño busca romper la maldición y descubre un secreto oculto",
            "guion_sha256": huella_guion("Narración anterior"),
        }
        nuevo = {
            "metadata": {"title": "En este pueblo cada vez que cantas te vuelves piedra 🗿"},
            "premisa": "En este pueblo cantar convierte a la gente en piedra, pero un niño descubre cómo romper la maldición.",
            "guion_texto": "Otra narración",
        }
        for campo in ("titulo", "premisa"):
            with self.assertRaisesRegex(RuntimeError, "Premisa repetida"):
                validar_originalidad(nuevo, [{campo: anterior[campo]}])
        nuevo["metadata"]["title"] = "La carrera de barcos"
        nuevo["premisa"] = "Un barco de papel gana una regata en una botella"
        validar_originalidad(nuevo, [anterior])
        nuevo["guion_texto"] = "¡Narración anterior!"
        with self.assertRaises(RuntimeError):
            validar_originalidad(nuevo, [anterior])

    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        self.salida = base / "output" / "123-2"
        self.salida.mkdir(parents=True)
        self.historial = base / "historial_temas.json"
        self.historial.write_text('[{"titulo":"Prueba"}]')
        self.guion = base / "guion.json"
        self.guion.write_text('[{"duracion":0.5}]')
        self.clip = self.salida / "escena_1.mp4"
        self.video = self.salida / "short_final.mp4"
        (self.salida.parent / "short_final.mp4").write_bytes(b"anterior")
        self.enterContext(patch.object(unir_clips, "__file__", str(base / "unir_clips.py")))
        self.enterContext(patch.dict(os.environ, SHORT_DIR=str(self.salida), GITHUB_ACTIONS="true",
                                     GITHUB_RUN_ID="123", GITHUB_RUN_ATTEMPT="2"))

    def montar(self):
        unir_clips.unir_clips(ruta_guion=str(self.guion), desactivar_subtitulos=True)

    def test_sin_render(self):
        with self.assertRaises(SystemExit):
            self.montar()
        self.clip.touch()
        with self.assertRaises(RuntimeError):
            self.montar()
        self.assertFalse(self.video.exists())

    def test_guion_invalido_no_busca_clips(self):
        self.clip.touch()
        self.guion.write_text("[]")
        with self.assertRaises(ValueError):
            self.montar()

    @patch.object(unir_clips, "generar_miniatura")
    def test_montaje_y_verificacion(self, miniatura):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "testsrc2=size=90x160:rate=24:duration=0.5", str(self.clip)], check=True)
        self.montar()
        verificar_subida(self.video, self.historial, "Prueba")
        with self.assertRaises(RuntimeError):
            registrar_montaje(self.video, self.historial)
        with patch.dict(os.environ, GITHUB_RUN_ATTEMPT="3"), self.assertRaises(RuntimeError):
            verificar_subida(self.video, self.historial, "Prueba")
        self.video.write_bytes(b"sustituido")
        with self.assertRaises(RuntimeError):
            verificar_subida(self.video, self.historial, "Prueba")
