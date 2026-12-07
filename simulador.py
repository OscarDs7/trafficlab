"""Motor didáctico de fases para una intersección simulada.

No controla hardware. Los tiempos son ejemplos educativos, no recomendaciones
para una instalación semafórica real.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class TiemposFase:
    verde: int
    amarillo: int
    despeje: int

    @property
    def duracion(self) -> int:
        return self.verde + self.amarillo + self.despeje

    def validar(self) -> None:
        if self.verde < 1:
            raise ValueError("El verde debe ser de al menos 1 segundo en la simulación.")
        if self.amarillo < 1:
            raise ValueError("El amarillo debe ser de al menos 1 segundo en la simulación.")
        if self.despeje < 0:
            raise ValueError("El despeje todo-rojo no puede ser negativo.")


@dataclass(frozen=True)
class EstadoSimulado:
    fase: str
    etapa: str
    segundos_restantes: int
    norte_sur: str
    este_oeste: str
    tiempo_ciclo: int


class InterseccionSimulada:
    """Intersección de dos fases: eje Norte-Sur y eje Este-Oeste."""

    def __init__(
        self,
        ns: TiemposFase = TiemposFase(verde=20, amarillo=3, despeje=2),
        eo: TiemposFase = TiemposFase(verde=15, amarillo=3, despeje=2),
        desfase: int = 0,
    ):
        ns.validar()
        eo.validar()

        if desfase < 0:
            raise ValueError("El desfase no puede ser negativo.")
        
        self.ns = ns
        self.eo = eo
        self.desfase = desfase
        self._ciclo = ns.duracion + eo.duracion

    @property
    def tiempo_ciclo(self) -> int:
        return self._ciclo

    def estado_en(self, segundo: int) -> EstadoSimulado:
        """Devuelve el estado en un segundo simulado desde el inicio del ciclo."""
        if segundo < 0:
            raise ValueError("El segundo simulado no puede ser negativo.")

        t = (segundo + self.desfase) % self._ciclo
        ns_d = self.ns.duracion
        eo_d = self.eo.duracion

        if t < self.ns.verde:
            return EstadoSimulado(
                "NS", "Verde", self.ns.verde - t, "Verde", "Rojo", self._ciclo
            )
        if t < self.ns.verde + self.ns.amarillo:
            transcurrido = t - self.ns.verde
            return EstadoSimulado(
                "NS", "Amarillo", self.ns.amarillo - transcurrido,
                "Amarillo", "Rojo", self._ciclo
            )
        if t < ns_d:
            transcurrido = t - self.ns.verde - self.ns.amarillo
            return EstadoSimulado(
                "NS", "Despeje todo-rojo", self.ns.despeje - transcurrido,
                "Rojo", "Rojo", self._ciclo
            )

        t_eo = t - ns_d
        if t_eo < self.eo.verde:
            return EstadoSimulado(
                "EO", "Verde", self.eo.verde - t_eo, "Rojo", "Verde", self._ciclo
            )
        if t_eo < self.eo.verde + self.eo.amarillo:
            transcurrido = t_eo - self.eo.verde
            return EstadoSimulado(
                "EO", "Amarillo", self.eo.amarillo - transcurrido,
                "Rojo", "Amarillo", self._ciclo
            )

        transcurrido = t_eo - self.eo.verde - self.eo.amarillo
        return EstadoSimulado(
            "EO", "Despeje todo-rojo", self.eo.despeje - transcurrido,
            "Rojo", "Rojo", self._ciclo
        )

    def resumen(self, segundo: int) -> dict:
        estado = self.estado_en(segundo)
        return {
            "segundo": segundo,
            "ciclo": self.tiempo_ciclo,
            "fase": estado.fase,
            "etapa": estado.etapa,
            "restantes": estado.segundos_restantes,
            "norte_sur": estado.norte_sur,
            "este_oeste": estado.este_oeste,
        }
