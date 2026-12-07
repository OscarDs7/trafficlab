import logging
from threading import Event, Lock, Thread

from services.monitor_controladoras import MonitorControladoras

logger = logging.getLogger(__name__)



class MonitorRunner:
    """Ejecuta consultas periódicas al monitor de controladoras."""

    def __init__(
        self,
        monitor: MonitorControladoras,
        intervalo_segundos: float = 2.0,
    ):
        if intervalo_segundos <= 0:
            raise ValueError(
                "El intervalo debe ser mayor que cero."
            )

        self.monitor = monitor
        self.intervalo_segundos = intervalo_segundos

        self._detener = Event()
        self._lock = Lock()
        self._hilo = None
        self._ultima_error = None

    def iniciar(self) -> bool:
        """
        Inicia el proceso en segundo plano.
        Devuelve False si ya está ejecutándose.
        """

        with self._lock:
            if self._hilo is not None and self._hilo.is_alive():
                return False

            self._detener.clear()

            self._hilo = Thread(
                target=self._ejecutar,
                name="monitor-controladoras",
                daemon=True,
            )

            self._hilo.start()
            return True

    def _ejecutar(self) -> None:
        """Consulta el monitor y espera entre ciclos."""

        while not self._detener.is_set():
            try:
                self.monitor.actualizar()
                self._ultima_error = None

            except Exception as exc:
                self._ultima_error = (
                    f"{type(exc).__name__}: {exc}"
                )

                logger.exception(
                    "Error durante la actualización del monitor."
                )

            # Permite detener el proceso sin esperar todo el intervalo
            if self._detener.wait(self.intervalo_segundos):
                break

    def detener(self, timeout: float = 2.0) -> bool:
        """
        Solicita la detención y espera hasta timeout segundos.
        Devuelve True si el proceso ya se detuvo.
        """

        with self._lock:
            hilo = self._hilo

            if hilo is None:
                return True

            self._detener.set()

        hilo.join(timeout=max(0.0, timeout))

        detenido = not hilo.is_alive()

        if detenido:
            with self._lock:
                if self._hilo is hilo:
                    self._hilo = None

        return detenido

    @property
    def ejecutandose(self) -> bool:
        """Indica si el proceso está activo"""

        with self._lock:
            return (
                self._hilo is not None
                and self._hilo.is_alive()
            )

    @property
    def ultima_error(self) -> str | None:
        """Devuelve el último error del proceso, si existe."""
        return self._ultima_error