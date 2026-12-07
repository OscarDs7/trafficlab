import unittest
from simulador import InterseccionSimulada, TiemposFase


class PruebasSimulador(unittest.TestCase):
    def setUp(self):
        self.sim = InterseccionSimulada(
            TiemposFase(verde=20, amarillo=3, despeje=2),
            TiemposFase(verde=15, amarillo=3, despeje=2),
        )

    def test_duracion_ciclo(self):
        self.assertEqual(self.sim.tiempo_ciclo, 45)

    def test_norte_sur_verde_al_inicio(self):
        estado = self.sim.estado_en(0)
        self.assertEqual(estado.norte_sur, "Verde")
        self.assertEqual(estado.este_oeste, "Rojo")

    def test_norte_sur_amarillo(self):
        estado = self.sim.estado_en(20)
        self.assertEqual(estado.norte_sur, "Amarillo")
        self.assertEqual(estado.este_oeste, "Rojo")

    def test_despeje_todo_rojo(self):
        estado = self.sim.estado_en(23)
        self.assertEqual(estado.norte_sur, "Rojo")
        self.assertEqual(estado.este_oeste, "Rojo")

    def test_este_oeste_verde(self):
        estado = self.sim.estado_en(25)
        self.assertEqual(estado.norte_sur, "Rojo")
        self.assertEqual(estado.este_oeste, "Verde")

    def test_el_ciclo_se_repite(self):
        self.assertEqual(self.sim.estado_en(0), self.sim.estado_en(45))

    def test_rechaza_segundo_negativo(self):
        with self.assertRaises(ValueError):
            self.sim.estado_en(-1)

    def test_rechaza_verde_invalido(self):
        with self.assertRaises(ValueError):
            TiemposFase(verde=0, amarillo=3, despeje=2).validar()

    def test_dos_intersecciones_con_desfase(self):
        a = InterseccionSimulada(desfase=0)
        b = InterseccionSimulada(desfase=12)

        estado_a = a.estado_en(8)
        estado_b = b.estado_en(8)

        self.assertEqual(estado_a.etapa, "Verde")
        self.assertEqual(estado_b.etapa, "Amarillo")

    def test_interseccion_b_pasa_a_este_oeste(self):
        b = InterseccionSimulada(desfase=12)

        estado = b.estado_en(13)

        self.assertEqual(estado.fase, "EO")
        self.assertEqual(estado.norte_sur, "Rojo")
        self.assertEqual(estado.este_oeste, "Verde")

    def test_nunca_hay_dos_ejes_en_verde(self):
        a = InterseccionSimulada(desfase=0)
        b = InterseccionSimulada(desfase=12)

        for segundo in range(0, 135):
            for interseccion in (a, b):
                estado = interseccion.estado_en(segundo)

                self.assertFalse(
                    estado.norte_sur == "Verde"
                    and estado.este_oeste == "Verde",
                    f"Conflicto en t={segundo}"
                )


if __name__ == "__main__":
    unittest.main()
