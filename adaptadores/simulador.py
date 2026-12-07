from datetime import datetime, timezone

from adaptadores.base import (
    AdaptadorControladora,
    EstadoControladora,
)

class AdaptadorSimulado(AdaptadorControladora): # Clase Hija que hereda de la Clase Padre "AdaptadorControladora"
    """Genera estados de prueba sin conectarse a equipos reales."""

    def __init__(
        self,
        equipo_id: str= "GDL-SIM-001",
        fabricante: str = "Simulado",
        modelo: str = "Controladora de prueba",
        conectada: bool = True,
        fase_activa: str | None = "A",
        fallas: list[str] | None = None,
    ):
        self.equipo_id = equipo_id
        self.fabricante = fabricante
        self.modelo = modelo 
        self.conectada = conectada
        self.fase_activa = fase_activa
        self.fallas = list(fallas) if fallas is not None else []

    def leer_estado(self) -> EstadoControladora:
        ahora = datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        )

        if not self.conectada:
            comunicacion = "sin_respuesta"
            estado_operativo = "desconocido"
            fase = None

        else:
            comunicacion = "conectada"
            estado_operativo = (
                "alarma" if self.fallas else "normal"
            )
            fase = self.fase_activa

        return EstadoControladora(
            equipo_id=self.equipo_id,
            fabricante=self.fabricante,
            modelo=self.modelo,
            fuente="simulacion",
            conectada=self.conectada,
            estado_comunicacion=comunicacion,
            estado_operativo=estado_operativo,
            fase_activa=fase,
            ultima_lectura=ahora,
            fallas=self.fallas.copy(),
        )