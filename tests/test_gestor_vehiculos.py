import unittest

from vehiculos import Vehiculo
from gestor_vehiculos import GestorVehiculos


class PruebasGestorVehiculos(unittest.TestCase):

    def setUp(self):
        self.gestor = GestorVehiculos()

    def test_agregar_vehiculo(self):
        auto = Vehiculo(id=1, eje="NS")

        self.gestor.agregar_vehiculo(auto)

        self.assertEqual(len(self.gestor.vehiculos), 1)
        self.assertIs(self.gestor.vehiculos[0], auto)

    def test_rechaza_vehiculo_duplicado(self):
        self.gestor.agregar_vehiculo(Vehiculo(id=1, eje="NS"))

        with self.assertRaises(ValueError):
            self.gestor.agregar_vehiculo(Vehiculo(id=1, eje="EO"))

    def test_rechaza_objeto_que_no_es_vehiculo(self):
        with self.assertRaises(TypeError):
            self.gestor.agregar_vehiculo("auto")

    def test_filtra_vehiculos_por_eje(self):
        self.gestor.agregar_vehiculo(Vehiculo(id=1, eje="NS"))
        self.gestor.agregar_vehiculo(Vehiculo(id=2, eje="EO"))
        self.gestor.agregar_vehiculo(Vehiculo(id=3, eje="NS"))

        resultado = self.gestor.obtener_vehiculos_por_eje("NS")

        self.assertEqual(len(resultado), 2)
        self.assertTrue(all(auto.eje == "NS" for auto in resultado))

    def test_rechaza_eje_invalido(self):
        with self.assertRaises(ValueError):
            self.gestor.obtener_vehiculos_por_eje("NE")

    def test_actualiza_movimiento_de_todos(self):
        auto_ns = Vehiculo(id=1, eje="NS", velocidad=8)
        auto_eo = Vehiculo(id=2, eje="EO", velocidad=4)

        self.gestor.agregar_vehiculo(auto_ns)
        self.gestor.agregar_vehiculo(auto_eo)

        self.gestor.actualizar_movimiento(2)

        self.assertEqual(auto_ns.posicion, 16)
        self.assertEqual(auto_eo.posicion, 8)

    def test_rechaza_tiempo_negativo(self):
        with self.assertRaises(ValueError):
            self.gestor.actualizar_movimiento(-1)

    """ Pruebas relacionadas con la actualización de circulación según semáforos. """
    def test_vehiculo_avanza_con_verde_desde_inicio(self):
        auto = Vehiculo(id=10, eje="NS", velocidad=8)
        self.gestor.agregar_vehiculo(auto)

        self.gestor.actualizar_circulacion(
            delta_t=1,
            estado_ns="Verde",
            estado_eo="Rojo",
        )

        self.assertEqual(auto.posicion, 8)
        self.assertEqual(auto.estado, "circulando")


    def test_vehiculo_se_detiene_con_rojo_antes_de_linea(self):
        auto = Vehiculo(id=11, eje="NS", posicion=80, velocidad=8)
        self.gestor.agregar_vehiculo(auto)

        self.gestor.actualizar_circulacion(
            delta_t=1,
            estado_ns="Rojo",
            estado_eo="Verde",
        )

        self.assertEqual(auto.posicion, 80)
        self.assertEqual(auto.estado, "detenido")


    def test_vehiculo_se_detiene_con_amarillo(self):
        auto = Vehiculo(id=12, eje="EO", posicion=50)
        self.gestor.agregar_vehiculo(auto)

        self.gestor.actualizar_circulacion(
            delta_t=1,
            estado_ns="Rojo",
            estado_eo="Amarillo",
        )

        self.assertEqual(auto.posicion, 50)
        self.assertEqual(auto.estado, "detenido")


    def test_vehiculo_detenido_reanuda_con_verde(self):
        auto = Vehiculo(id=13, eje="NS", posicion=40)
        auto.detener()
        self.gestor.agregar_vehiculo(auto)

        self.gestor.actualizar_circulacion(
            delta_t=2,
            estado_ns="Verde",
            estado_eo="Rojo",
        )

        self.assertEqual(auto.posicion, 56)
        self.assertEqual(auto.estado, "circulando")


    def test_vehiculo_que_paso_linea_continua(self):
        auto = Vehiculo(id=14, eje="NS", posicion=105, velocidad=8)
        self.gestor.agregar_vehiculo(auto)

        self.gestor.actualizar_circulacion(
            delta_t=1,
            estado_ns="Rojo",
            estado_eo="Verde",
            linea_alto=100,
        )

        self.assertEqual(auto.posicion, 113)
        self.assertEqual(auto.estado, "circulando")


    def test_rechaza_estado_semaforico_invalido(self):
        with self.assertRaises(ValueError):
            self.gestor.actualizar_circulacion(
                delta_t=1,
                estado_ns="Azul",
                estado_eo="Rojo",
            )

    def test_vehiculo_avanza_con_verde(self):
        auto = Vehiculo(id=10, eje="NS", posicion=10, velocidad=8)
        self.gestor.agregar_vehiculo(auto)

        self.gestor.actualizar_circulacion(
            delta_t=1,
            estado_ns="Verde",
            estado_eo="Rojo",
            linea_alto=100,
        )

        self.assertEqual(auto.posicion, 18)
        self.assertEqual(auto.estado, "circulando")

    def test_vehiculo_se_detiene_con_rojo(self):
        auto = Vehiculo(id=11, eje="NS", posicion=95, velocidad=8)
        self.gestor.agregar_vehiculo(auto)

        self.gestor.actualizar_circulacion(
            delta_t=1,
            estado_ns="Rojo",
            estado_eo="Verde",
            linea_alto=100,
        )

        self.assertEqual(auto.posicion, 95)
        self.assertEqual(auto.estado, "detenido")

    def test_vehiculo_no_rebasa_linea_con_verde(self):
        auto = Vehiculo(id=12, eje="NS", posicion=98, velocidad=8)
        self.gestor.agregar_vehiculo(auto)

        self.gestor.actualizar_circulacion(
            delta_t=1,
            estado_ns="Verde",
            estado_eo="Rojo",
            linea_alto=100,
        )

        self.assertEqual(auto.posicion, 100)
        self.assertEqual(auto.estado, "detenido")


if __name__ == "__main__":
    unittest.main()