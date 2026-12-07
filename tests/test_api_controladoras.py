import unittest

from app import app as flask_app


class TestApiControladoras(unittest.TestCase):

    def setUp(self):
        flask_app.config.update(TESTING=True)
        self.client = flask_app.test_client()

    def test_listar_controladoras(self):
        respuesta = self.client.get("/api/controladoras")

        self.assertEqual(respuesta.status_code, 200)

        datos = respuesta.get_json()

        self.assertTrue(datos["ok"])
        self.assertEqual(datos["total"], 2)
        self.assertEqual(len(datos["controladoras"]), 2)

    def test_controladoras_tienen_ids_esperados(self):
        respuesta = self.client.get("/api/controladoras")
        datos = respuesta.get_json()

        equipos = {
            equipo["equipo_id"]: equipo
            for equipo in datos["controladoras"]
        }

        self.assertIn("CTRL-001", equipos)
        self.assertIn("CTRL-002", equipos)

    def test_consultar_controladora_individual(self):
        respuesta = self.client.get(
            "/api/controladoras/CTRL-001"
        )

        self.assertEqual(respuesta.status_code, 200)

        datos = respuesta.get_json()
        controladora = datos["controladora"]

        self.assertTrue(datos["ok"])
        self.assertEqual(controladora["equipo_id"], "CTRL-001")
        self.assertTrue(controladora["consulta_exitosa"])

        estado = controladora["estado"]

        self.assertTrue(estado["conectada"])
        self.assertEqual(estado["fuente"], "simulacion")

    def test_controladora_desconectada(self):
        respuesta = self.client.get(
            "/api/controladoras/CTRL-002"
        )

        self.assertEqual(respuesta.status_code, 200)

        datos = respuesta.get_json()
        controladora = datos["controladora"]
        estado = controladora["estado"]

        # La consulta al simulador funciona,
        # aunque el equipo simulado esté desconectado.
        self.assertTrue(controladora["consulta_exitosa"])
        self.assertFalse(estado["conectada"])
        self.assertEqual(
            estado["estado_comunicacion"],
            "sin_respuesta",
        )
        self.assertIsNone(estado["fase_activa"])

    def test_controladora_inexistente_devuelve_404(self):
        respuesta = self.client.get(
            "/api/controladoras/CTRL-999"
        )

        self.assertEqual(respuesta.status_code, 404)

        datos = respuesta.get_json()

        self.assertFalse(datos["ok"])
        self.assertIn("error", datos)


if __name__ == "__main__":
    unittest.main()