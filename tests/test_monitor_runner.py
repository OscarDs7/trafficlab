import unittest
from threading import Event
from unittest.mock import Mock

from services.monitor_runner import MonitorRunner


class TestMonitorRunner(unittest.TestCase):

    def test_rechaza_intervalo_no_positivo(self):
        monitor = Mock()

        with self.assertRaises(ValueError):
            MonitorRunner(monitor, intervalo_segundos=0)

        with self.assertRaises(ValueError):
            MonitorRunner(monitor, intervalo_segundos=-1)

    def test_inicia_y_detiene(self):
        llamada = Event()
        monitor = Mock()
        monitor.actualizar.side_effect = lambda: llamada.set()

        runner = MonitorRunner(
            monitor,
            intervalo_segundos=0.1,
        )

        self.assertTrue(runner.iniciar())
        self.assertTrue(llamada.wait(timeout=2))
        self.assertTrue(runner.ejecutandose)

        self.assertTrue(runner.detener(timeout=2))
        self.assertFalse(runner.ejecutandose)

    def test_no_inicia_dos_hilos_al_mismo_tiempo(self):
        llamada = Event()
        monitor = Mock()
        monitor.actualizar.side_effect = lambda: llamada.set()

        runner = MonitorRunner(
            monitor,
            intervalo_segundos=0.1,
        )

        self.assertTrue(runner.iniciar())
        self.assertTrue(llamada.wait(timeout=2))

        # El proceso ya está activo.
        self.assertFalse(runner.iniciar())

        self.assertTrue(runner.detener(timeout=2))

    def test_continua_despues_de_un_error(self):
        segunda_llamada = Event()
        monitor = Mock()

        contador = {"llamadas": 0}

        def actualizar_simulado():
            contador["llamadas"] += 1

            if contador["llamadas"] == 1:
                raise RuntimeError("Fallo simulado")

            segunda_llamada.set()

        monitor.actualizar.side_effect = actualizar_simulado

        runner = MonitorRunner(
            monitor,
            intervalo_segundos=0.1,
        )

        self.assertTrue(runner.iniciar())

        try:
            self.assertTrue(
                segunda_llamada.wait(timeout=2)
            )

            self.assertEqual(contador["llamadas"], 2)

        finally:
            runner.detener(timeout=2)


if __name__ == "__main__":
    unittest.main()