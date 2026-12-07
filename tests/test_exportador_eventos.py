
import unittest

from io import BytesIO
from openpyxl import load_workbook

from services.exportador_eventos import ExportadorEventos


class TestExportadorEventos(unittest.TestCase):

    def crear_eventos(self):
        return [
            {
                "id": 1,
                "fecha": "2026-11-09T10:00:00.000+00:00",
                "equipo_id": "CTRL-001",
                "tipo": "cambio_fase",
                "severidad": "info",
                "mensaje": "Cambio de fase A a B",
                "detalles": {
                    "fase_anterior": "A",
                    "fase_nueva": "B",
                },
            },
            {
                "id": 2,
                "fecha": "2026-11-09T11:30:00.000+00:00",
                "equipo_id": "CTRL-002",
                "tipo": "desconexion",
                "severidad": "error",
                "mensaje": "Controladora desconectada",
                "detalles": {
                    "estado": "desconectada",
                },
            },
            {
                "id": 3,
                "fecha": "2026-11-10T08:00:00.000+00:00",
                "equipo_id": "CTRL-001",
                "tipo": "recuperacion",
                "severidad": "info",
                "mensaje": "Comunicación recuperada",
                "detalles": {},
            },
        ]

    def abrir_excel(self, archivo):
        self.assertIsInstance(archivo, BytesIO)
        return load_workbook(archivo)

    def test_genera_archivo_excel_valido(self):
        archivo = ExportadorEventos.generar_excel(
            self.crear_eventos()
        )

        libro = self.abrir_excel(archivo)

        self.assertIn("Eventos", libro.sheetnames)

    def test_exporta_todos_los_eventos(self):
        archivo = ExportadorEventos.generar_excel(
            self.crear_eventos()
        )

        hoja = self.abrir_excel(archivo)["Eventos"]

        self.assertEqual(hoja.max_row, 4)

    def test_separacion_de_fecha_y_hora(self):
        archivo = ExportadorEventos.generar_excel(
            self.crear_eventos()
        )

        hoja = self.abrir_excel(archivo)["Eventos"]

        self.assertEqual(hoja["B2"].value, "2026-11-09")
        self.assertEqual(hoja["C2"].value, "04:00:00")

    def test_exporta_detalles_del_evento(self):
        archivo = ExportadorEventos.generar_excel(
            self.crear_eventos()
        )

        hoja = self.abrir_excel(archivo)["Eventos"]

        self.assertIn(
            "Fase anterior: A",
            hoja["H2"].value,
        )

        self.assertIn(
            "Fase nueva: B",
            hoja["H2"].value,
        )

    def test_acepta_historial_vacio(self):
        archivo = ExportadorEventos.generar_excel([])

        hoja = self.abrir_excel(archivo)["Eventos"]

        self.assertEqual(hoja.max_row, 1)
        self.assertEqual(hoja["A1"].value, "ID")

    def test_protege_textos_que_parecen_formulas(self):
        eventos = self.crear_eventos()
        eventos[0]["mensaje"] = "=1+1"

        archivo = ExportadorEventos.generar_excel(eventos)

        hoja = self.abrir_excel(archivo)["Eventos"]

        self.assertEqual(hoja["G2"].value, "'=1+1")
        self.assertEqual(hoja["G2"].data_type, "s")

    def test_formatea_detalles_en_lenguaje_legible(self):
        detalles = {
            "fase_anterior": "A",
            "fase_nueva": "B",
            "estado_nuevo": "alarma"
        }

        resultado = ExportadorEventos._formatear_detalles(
            detalles
        )

        self.assertIn("Fase anterior: A", resultado)
        self.assertIn("Fase nueva: B", resultado)
        self.assertIn("Estado nuevo: alarma", resultado)

    def test_formatea_listas_de_fallas(self):
        detalles = {
            "nuevas_fallas": [
                "Falla simulada en detector vehicular",
                "Alarma de prueba",
            ]
        }

        resultado = ExportadorEventos._formatear_detalles(
            detalles
        )

        self.assertIn(
            "- Falla simulada en detector vehicular",
            resultado,
        )

        self.assertIn("- Alarma de prueba", resultado)


if __name__ == "__main__":
    unittest.main()
