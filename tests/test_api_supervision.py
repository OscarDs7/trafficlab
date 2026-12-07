import unittest

from app import app

class TestApiSupervision(unittest.TestCase):

    def setUp(self):
        self.cliente = app.test_client()

    def test_devuelve_estado_de_supervision(self):
        respuesta = self.cliente.get("/api/supervision")

        self.assertEqual(respuesta.status_code, 200)

        datos = respuesta.get_json()

        self.assertTrue(datos["ok"])
        self.assertIn("supervision", datos)

        estado = datos["supervision"]

        self.assertEqual(estado["equipo_id"], "GDL-SIM-001")
        self.assertEqual(estado["fuente"], "simulacion")
        self.assertTrue(estado["conectada"])
        self.assertEqual(estado["estado_comunicacion"], "conectada")
        self.assertEqual(estado["estado_operativo"], "normal")
        self.assertEqual(estado["fase_activa"], "A")

if __name__ == "__main__":
    unittest.main()