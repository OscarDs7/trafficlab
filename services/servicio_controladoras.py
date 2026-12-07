from dataclasses import dataclass

from adaptadores.base import (
    AdaptadorControladora,
    EstadoControladora
)

@dataclass
class ResultadoLectura:
    """Resultado de consultar una controladora."""

    equipo_id: str
    estado: EstadoControladora | None = None
    error: str | None = None

    @property
    def consulta_exitosa(self) -> bool:
        """Indica si el adaptador devolvió un estado válido."""
        return self.estado is not None and self.error is None


class ServicioControladoras:
    """Coordina las consultas a múltiples controladora."""

    def __init__(
        self,
        adaptadores: dict[str, AdaptadorControladora] | None = None,
    ):
        self.adaptadores = dict(adaptadores or {})

    def registrar(
        self,
        equipo_id: str,
        adaptador: AdaptadorControladora
    ) -> None:
        """Registra un adaptador con un identificador único."""

        if equipo_id in self.adaptadores:
            raise ValueError(
                f"Ya existe una controladora con ID: {equipo_id}"
            ) 
        self.adaptadores[equipo_id] = adaptador

    def consultar_todas(self) -> list[ResultadoLectura]:
        """Consulta todas las controladoras registradas."""

        resultados = []

        for equipo_id, adaptador in self.adaptadores.items():
            resultado = self._consultar_equipo(
                equipo_id,
                adaptador,
            )
            resultados.append(resultado)

        return resultados

    def consultar_una(self, equipo_id: str) -> ResultadoLectura:
        """Consulta una controladora por su identificador."""

        if equipo_id not in self.adaptadores:
            raise KeyError(
                f"No existe la controladora: {equipo_id}"
            )
        adaptador = self.adaptadores[equipo_id]

        return self._consultar_equipo(
            equipo_id,
            adaptador,
        )

    @staticmethod
    def _consultar_equipo(
        equipo_id: str,
        adaptador: AdaptadorControladora,
    ) -> ResultadoLectura:
        """Aísla los errores para no interrumpir otras consultas con demás controladoras."""

        try:
            estado = adaptador.leer_estado()

            if not isinstance(estado, EstadoControladora):
                raise TypeError(
                    "El adaptador no devolvió un EstadoControladora válido."
                )

            # Devuelve el resultado de la lectura de la controladora específica
            return ResultadoLectura(
                equipo_id=equipo_id,
                estado=estado,
            )

        except Exception as exc:
            return ResultadoLectura(
                equipo_id=equipo_id,
                error=f"{type(exc).__name__}: {exc}",
            )