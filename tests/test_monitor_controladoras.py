import unittest

from adaptadores.simulador import AdaptadorSimulado
from services.servicio_controladoras import ServicioControladoras
from services.monitor_controladoras import MonitorControladoras


class AdaptadorIntermitente(AdaptadorSimulado):
    """Permite simular errores y recuperación de lectura."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.fallar = False

    def leer_estado(self):
        if self.fallar:
            raise TimeoutError("Tiempo de espera simulado")

        return super().leer_estado()


class TestMonitorControladoras(unittest.TestCase):

    def setUp(self):
        self.a = AdaptadorSimulado(
            equipo_id="CTRL-001",
            fabricante="Dahua",
            modelo="DHI-ITRTSC-072B-HS",
        )

        self.b = AdaptadorSimulado(
            equipo_id="CTRL-002",
            fabricante="Telvent",
            modelo="RMXY",
            conectada=False,
            fase_activa=None,
        )

        servicio = ServicioControladoras({
            "CTRL-001": self.a,
            "CTRL-002": self.b,
        })

        self.monitor = MonitorControladoras(servicio)

    def test_almacena_estado_de_dos_controladoras(self):
        snapshot = self.monitor.actualizar()

        self.assertEqual(snapshot["total"], 2)

        equipos = {
            item["equipo_id"]: item
            for item in snapshot["controladoras"]
        }

        self.assertTrue(
            equipos["CTRL-001"]["estado"]["conectada"]
        )
        self.assertFalse(
            equipos["CTRL-002"]["estado"]["conectada"]
        )

    def test_detecta_cambio_de_fase(self):
        self.monitor.actualizar()

        self.a.fase_activa = "B"
        self.monitor.actualizar()

        eventos = self.monitor.obtener_eventos()

        cambios = [
            evento
            for evento in eventos
            if evento["equipo_id"] == "CTRL-001"
            and evento["tipo"] == "cambio_fase"
        ]

        self.assertTrue(cambios)
        self.assertEqual(
            cambios[-1]["detalles"]["fase_anterior"],
            "A",
        )
        self.assertEqual(
            cambios[-1]["detalles"]["fase_nueva"],
            "B",
        )

    def test_detecta_perdida_de_comunicacion(self):
        self.monitor.actualizar()

        self.a.conectada = False
        self.monitor.actualizar()

        eventos = self.monitor.obtener_eventos()

        cambios = [
            evento
            for evento in eventos
            if evento["equipo_id"] == "CTRL-001"
            and evento["tipo"] == "cambio_comunicacion"
        ]

        self.assertTrue(cambios)
        self.assertEqual(
            cambios[-1]["severidad"],
            "advertencia",
        )

    def test_conserva_ultima_lectura_valida_si_falla(self):
        equipo = AdaptadorIntermitente(
            equipo_id="CTRL-003",
        )

        servicio = ServicioControladoras({
            "CTRL-003": equipo,
        })

        monitor = MonitorControladoras(servicio)

        monitor.actualizar()
        equipo.fallar = True

        snapshot = monitor.actualizar()
        estado = snapshot["controladoras"][0]

        self.assertFalse(estado["consulta_exitosa"])
        self.assertTrue(estado["dato_desactualizado"])
        self.assertIsNotNone(estado["estado"])
        self.assertIn("TimeoutError", estado["error"])

    def test_registra_recuperacion_de_lectura(self):
        equipo = AdaptadorIntermitente(
            equipo_id="CTRL-003",
        )

        monitor = MonitorControladoras(
            ServicioControladoras({"CTRL-003": equipo})
        )

        monitor.actualizar()
        equipo.fallar = True
        monitor.actualizar()

        equipo.fallar = False
        snapshot = monitor.actualizar()

        estado = snapshot["controladoras"][0]

        self.assertTrue(estado["consulta_exitosa"])
        self.assertFalse(estado["dato_desactualizado"])
        self.assertIsNone(estado["error"])

        eventos = monitor.obtener_eventos()

        self.assertTrue(
            any(
                evento["tipo"] == "lectura_recuperada"
                for evento in eventos
            )
        )

class TestResumenSalud(unittest.TestCase):

    def crear_controladora(
        self,
        consulta_exitosa=True,
        conectada=True,
        estado_operativo="normal",
        fallas=None,
    ):
        return {
            "equipo_id": "CTRL-001",
            "consulta_exitosa": consulta_exitosa,
            "error": None,
            "estado": {
                "conectada": conectada,
                "estado_operativo": estado_operativo,
                "fallas": fallas or [],
            },
            "dato_desactualizado": False,
        }

    def calcular(self, controladoras):
        return MonitorControladoras._calcular_resumen_salud(
            controladoras
        )

    def test_controladora_normal(self):
        resumen = self.calcular([
            self.crear_controladora()
        ])

        self.assertEqual(resumen["normales"], 1)
        self.assertEqual(resumen["total"], 1)

    def test_controladora_desconectada(self):
        resumen = self.calcular([
            self.crear_controladora(conectada=False)
        ])

        self.assertEqual(resumen["desconectadas"], 1)

    def test_controladora_con_alarma(self):
        resumen = self.calcular([
            self.crear_controladora(
                estado_operativo="alarma"
            )
        ])

        self.assertEqual(resumen["advertencias"], 1)

    def test_controladora_con_error(self):
        resumen = self.calcular([
            self.crear_controladora(
                estado_operativo="error"
            )
        ])

        self.assertEqual(resumen["errores"], 1)

    def test_controladora_con_fallas_reportadas(self):
        resumen = self.calcular([
            self.crear_controladora(
                fallas=["Falla de detector"]
            )
        ])

        self.assertEqual(resumen["advertencias"], 1)

    def test_consulta_fallida_se_clasifica_como_error(self):
        resumen = self.calcular([
            {
                "equipo_id": "CTRL-001",
                "consulta_exitosa": False,
                "error": "TimeoutError",
                "estado": None,
                "dato_desactualizado": False,
            }
        ])

        self.assertEqual(resumen["errores"], 1)

    def test_estado_desconocido_se_clasifica_como_advertencia(self):
        resumen = self.calcular([
            self.crear_controladora(
                estado_operativo="desconocido"
            )
        ])

        self.assertEqual(resumen["advertencias"], 1)

    def test_error_tiene_prioridad_sobre_fallas(self):
        resumen = self.calcular([
            self.crear_controladora(
                estado_operativo="error",
                fallas=["Falla de detector"]
            )
        ])

        self.assertEqual(resumen["errores"], 1)
        self.assertEqual(resumen["advertencias"], 0)

    def test_total_coincide_con_suma_de_categorias(self):
        controladoras = [
            self.crear_controladora(),
            self.crear_controladora(conectada=False),
            self.crear_controladora(estado_operativo="alarma"),
            self.crear_controladora(estado_operativo="error"),
        ]

        resumen = self.calcular(controladoras)

        suma = (
            resumen["normales"]
            + resumen["advertencias"]
            + resumen["errores"]
            + resumen["desconectadas"]
        )

        self.assertEqual(resumen["total"], suma)
        self.assertEqual(resumen["total"], 4)

        
if __name__ == "__main__":
    unittest.main()