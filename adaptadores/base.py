from abc import ABC, abstractmethod
from dataclasses import dataclass, field

@dataclass 
class EstadoControladora:
    """Representa una lectura normalizada de una controladora"""

    equipo_id: str
    fabricante: str
    modelo: str
    fuente: str
    conectada: bool
    estado_comunicacion: str
    estado_operativo: str
    fase_activa: str | None
    ultima_lectura: str
    fallas: list[str] = field(default_factory=list)

class AdaptadorControladora(ABC):
    """Interfaz común para todas las fuentes de supervisión"""

    @abstractmethod
    def leer_estado(self) -> EstadoControladora:
        """Obtiene y devuelve el estado de una controladora."""
        raise NotImplementedError

"""" En un futuro cuando se tenga más clara la información técnica de las controladora y su integración agregar abajo...
        - AdaptadorDahua, que consultaría la interfaz autorizada del equipo Dahua.
        - AdaptadorSegundaControladora, que utilizaría el protocolo o la interfaz de otro fabricante."""