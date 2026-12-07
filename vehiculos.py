""" Modelo básico de vehiculos para el laboratorio de semaforos. 

Se define la clase Vehiculo, que representa un vehículo en el sistema de simulación.
"""

from dataclasses import dataclass

@dataclass
class Vehiculo:
    id: int
    eje: str  # Sentido de circulación: NS, SN, EO u OE
    posicion: float = 0.0  # Distancia recorrida desde el punto de entrada
    velocidad: float = 8.0  # Velocidad del vehículo medida en metros por segundo
    estado: str = "circulando"  # Estado del vehículo: "circulando", "detenido", etc.
    en_interseccion: bool = False

    def __post_init__(self):
        if self.id < 1:
            raise ValueError("El id del vehículo debe ser un entero positivo.")

        if self.eje not in ("NS", "SN", "EO", "OE"):
            raise ValueError(
                "El sentido debe ser 'NS', 'SN', 'EO' u 'OE'."
            )

        if self.posicion < 0:
            raise ValueError("La posición del vehículo no puede ser negativa.")

        if self.velocidad < 0:
            raise ValueError("La velocidad del vehículo no puede ser negativa.")

        if self.estado not in ("circulando", "detenido"):
            raise ValueError("El estado del vehículo debe ser 'circulando' o 'detenido'.")

    def avanzar(self, delta_t: float) -> None:
        """Actualiza la posición durante delta_t segundos."""

        if delta_t < 0:
            raise ValueError("El tiempo transcurrido no puede ser negativo.")

        if self.estado == "detenido":
            return # No se mueve si está detenido

        self.posicion += self.velocidad * delta_t

    def detener(self) -> None:
        """Detiene el movimiento del vehículo."""
        self.estado = "detenido"

    def reanudar(self) -> None:
        """Permite que el vehículo continúe moviéndose."""
        self.estado = "circulando"
