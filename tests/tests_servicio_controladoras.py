import unittest

from adaptadores.base import (
    AdaptadorControladora,
    EstadoControladora,
)
from adaptadores.simulador import AdaptadorSimulado
from services.servicio_controladoras import (
    ServicioControladoras,
)


class AdaptadorQueFalla(AdaptadorControladora):
    """Simula un error técnico durante la consulta."""

    def leer_estado(self) -> EstadoControladora:
        raise TimeoutError("Tiempo de espera simulado")


class TestServicioControladoras(unittest.TestCase):

    def test_consulta_dos_controladoras(self):
        servicio = ServicioControladoras({
            "CTRL-001": AdaptadorSimulado(
                equipo_id="CTRL-001",
            ),
            "CTRL-002": AdaptadorSimulado(
                equipo_id="CTRL-002",
                conectada=False,
            ),
        })

        resultados = servicio.consultar_todas()
        por_id = {
            resultado.equipo_id: resultado
            for resultado in resultados
        }

        self.assertEqual(len(resultados), 2)

        self.assertTrue(
            por_id["CTRL-001"].consulta_exitosa
        )
        self.assertTrue(
            por_id["CTRL-001"].estado.conectada
        )

        self.assertTrue(
            por_id["CTRL-002"].consulta_exitosa
        )
        self.assertFalse(
            por_id["CTRL-002"].estado.conectada
        )

    def test_fallo_de_un_adaptador_no_detiene_el_otro(self):
        servicio = ServicioControladoras({
            "CTRL-001": AdaptadorQueFalla(),
            "CTRL-002": AdaptadorSimulado(
                equipo_id="CTRL-002",
            ),
        })

        resultados = servicio.consultar_todas()
        por_id = {
            resultado.equipo_id: resultado
            for resultado in resultados
        }

        self.assertFalse(
            por_id["CTRL-001"].consulta_exitosa
        )
        self.assertIn(
            "TimeoutError",
            por_id["CTRL-001"].error,
        )

        self.assertTrue(
            por_id["CTRL-002"].consulta_exitosa
        )

    def test_consultar_una_controladora(self):
        servicio = ServicioControladoras({
            "CTRL-001": AdaptadorSimulado(
                equipo_id="CTRL-001",
            ),
            "CTRL-002": AdaptadorSimulado(
                equipo_id="CTRL-002",
            ),
        })

        resultado = servicio.consultar_una("CTRL-002")

        self.assertEqual(resultado.equipo_id, "CTRL-002")
        self.assertTrue(resultado.consulta_exitosa)

    def test_controladora_inexistente(self):
        servicio = ServicioControladoras()

        with self.assertRaises(KeyError):
            servicio.consultar_una("CTRL-999")

    def test_no_permite_ids_duplicados(self):
        servicio = ServicioControladoras({
            "CTRL-001": AdaptadorSimulado(
                equipo_id="CTRL-001",
            ),
        })

        with self.assertRaises(ValueError):
            servicio.registrar(
                "CTRL-001",
                AdaptadorSimulado(),
            )


if __name__ == "__main__":
    unittest.main()