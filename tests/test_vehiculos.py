import unittest
from vehiculos import Vehiculo

class PruebasVehiculos(unittest.TestCase):

    def test_avanza_segun_velocidad_y_tiempo(self):
        auto = Vehiculo(id=1, eje="NS", velocidad=8)

        auto.avanzar(0.5)  # Avanza durante 0.5 segundos

        self.assertEqual(auto.posicion, 4.0) # 8 m/s * 0.5 s = 4 m

    def test_un_vehiculo_detenido_no_avanza(self):
        auto = Vehiculo(id=2, eje="EO", posicion=10)
        auto.detener()

        auto.avanzar(2)  # Intenta avanzar durante 2 segundos

        self.assertEqual(auto.posicion, 10)  # No debería moverse
        self.assertEqual(auto.estado, "detenido")

    def test_reanudar_permita_avanzar(self):
        auto = Vehiculo(id=3, eje="NS", velocidad=5)
        auto.detener()
        auto.reanudar()

        auto.avanzar(2)  # Avanza durante 2 segundos

        self.assertEqual(auto.posicion, 10)  # 5 m/s * 2 s = 10 m

    def test_rechaza_eje_invalido(self):
        with self.assertRaises(ValueError):
            Vehiculo(id=4, eje="NE")  # Eje inválido

    def test_rechaza_velocidad_negativa(self):
        with self.assertRaises(ValueError):
            Vehiculo(id=5, eje="NS", velocidad=-1)

    def test_rechaza_tiempo_negativo(self):
        auto = Vehiculo(id=6, eje="NS")
        with self.assertRaises(ValueError):
            auto.avanzar(-1)  # Tiempo negativo

if __name__ == "__main__":
    unittest.main()