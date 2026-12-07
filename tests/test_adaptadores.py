import unittest
from datetime import datetime

from adaptadores.base import (
    AdaptadorControladora,
    EstadoControladora,
)
from adaptadores.simulador import AdaptadorSimulado


class TestAdaptadorSimulado(unittest.TestCase):

    def test_estado_normal(self):
        equipo = AdaptadorSimulado()

        estado = equipo.leer_estado()

        self.assertIsInstance(estado, EstadoControladora)
        self.assertIsInstance(equipo, AdaptadorControladora)

        self.assertEqual(estado.equipo_id, "GDL-SIM-001")
        self.assertEqual(estado.fuente, "simulacion")
        self.assertTrue(estado.conectada)
        self.assertEqual(estado.estado_comunicacion, "conectada")
        self.assertEqual(estado.estado_operativo, "normal")
        self.assertEqual(estado.fase_activa, "A")
        self.assertEqual(estado.fallas, [])

    def test_sin_comunicacion(self):
        equipo = AdaptadorSimulado(conectada=False)

        estado = equipo.leer_estado()

        self.assertFalse(estado.conectada)
        self.assertEqual(
            estado.estado_comunicacion,
            "sin_respuesta",
        )
        self.assertEqual(estado.estado_operativo, "desconocido")
        self.assertIsNone(estado.fase_activa)

    def test_con_fallas(self):
        equipo = AdaptadorSimulado(
            fallas=["Falla de detector simulada"]
        )

        estado = equipo.leer_estado()

        self.assertTrue(estado.conectada)
        self.assertEqual(estado.estado_operativo, "alarma")
        self.assertEqual(
            estado.fallas,
            ["Falla de detector simulada"],
        )

    def test_marca_de_tiempo_valida(self):
        equipo = AdaptadorSimulado()

        estado = equipo.leer_estado()

        # Comprueba que la marca de tiempo sea una fecha ISO válida.
        fecha = datetime.fromisoformat(estado.ultima_lectura)

        self.assertIsNotNone(fecha.tzinfo)

    def test_dos_equipos_independientes(self):
        equipo_a = AdaptadorSimulado(
            equipo_id="CTRL-001",
        )
        equipo_b = AdaptadorSimulado(
            equipo_id="CTRL-002",
            conectada=False,
        )

        estado_a = equipo_a.leer_estado()
        estado_b = equipo_b.leer_estado()

        self.assertTrue(estado_a.conectada)
        self.assertFalse(estado_b.conectada)

        self.assertNotEqual(
            estado_a.equipo_id,
            estado_b.equipo_id,
        )


if __name__ == "__main__":
    unittest.main()