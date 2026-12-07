
import unittest

import app as modulo_app


class TestApiReiniciar(unittest.TestCase):

    def setUp(self):
        self.cliente = modulo_app.app.test_client()

    def test_reinicia_vehiculos_a_posiciones_iniciales(self):
        # Simular que los vehículos ya se han desplazado.
        for vehiculo in modulo_app.gestor_vehiculos.vehiculos:
            vehiculo.posicion = 150

        respuesta = self.cliente.post("/api/reiniciar")

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.get_json()["ok"])

        respuesta_vehiculos = self.cliente.get("/api/vehiculos")
        self.assertEqual(respuesta_vehiculos.status_code, 200)

        datos = respuesta_vehiculos.get_json()

        posiciones_esperadas = {
            1: 0,
            2: 0,
            3: 15,
            4: 15,
        }

        posiciones_obtenidas = {
            vehiculo["id"]: vehiculo["posicion"]
            for vehiculo in datos["vehiculos"]
        }

        self.assertEqual(
            posiciones_obtenidas,
            posiciones_esperadas,
        )


if __name__ == "__main__":
    unittest.main()
