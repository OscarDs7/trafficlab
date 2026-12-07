from collections import deque
from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock
from dataclasses import asdict


from services.servicio_controladoras import ServicioControladoras


class MonitorControladoras:
    """Conserva estados y detecta cambios entre lecturas."""

    def __init__(
        self,
        servicio: ServicioControladoras,
        historial_max: int = 500,
        almacen_eventos = None,
    ):
        if historial_max < 1:
            raise ValueError("historial_max debe ser mayor que cero.")

        self.servicio = servicio
        self.almacen_eventos = almacen_eventos
        self._estados = {}
        self._eventos = deque(maxlen=historial_max) # guarda los eventos más recientes hasta el límite especificado en memoria
        self._secuencia_evento = 0
        self._ultima_actualizacion = None
        self._lock = RLock()

    @staticmethod
    def _ahora() -> str:
        """Devuelve la hora actual del servidor en UTC."""
        return datetime.now(timezone.utc).isoformat(
            timespec="milliseconds"
        )

    def _registrar_evento(
        self,
        equipo_id: str,
        tipo: str,
        severidad: str,
        mensaje: str,
        detalles: dict | None = None,
    ) -> None:
        """Agrega un evento en SQLite y en el historial en memoria."""

        evento = {
            "fecha": self._ahora(),
            "equipo_id": equipo_id,
            "tipo": tipo,
            "severidad": severidad,
            "mensaje": mensaje,
            "detalles": detalles or {},
        }

        if self.almacen_eventos is not None:
            # SQLite asigna el identificador persistente.
            evento = self.almacen_eventos.guardar(evento)
        else:
            # Compatibilidad con pruebas y monitores sin almacenamiento persistente.
            self._secuencia_evento += 1
            evento["id"] = self._secuencia_evento

        self._eventos.append(evento)
    
    def _comparar_estados(
        self,
        equipo_id: str,
        anterior: dict,
        actual: dict,
    ) -> None:
        """Detecta cambios y genera eventos descriptivos."""

        # ------------------------------------------
        # 1. Cambios en la comunicación
        # ------------------------------------------
        comunicacion_anterior = anterior.get(
            "estado_comunicacion"
        )
        comunicacion_actual = actual.get(
            "estado_comunicacion"
        )

        if (
            anterior.get("conectada") != actual.get("conectada")
            or comunicacion_anterior != comunicacion_actual
        ):
            conectada = actual.get("conectada") is True

            self._registrar_evento(
                equipo_id=equipo_id,
                tipo="cambio_comunicacion",
                severidad="info" if conectada else "advertencia",
                mensaje=(
                    "La comunicación se restableció correctamente."
                    if conectada
                    else "Se perdió la comunicación con la controladora."
                ),
                detalles={
                    "estado_anterior": comunicacion_anterior,
                    "estado_nuevo": comunicacion_actual,
                    "conectada_anterior": anterior.get("conectada"),
                    "conectada_actual": actual.get("conectada"),
                },
            )

        # ------------------------------------------
        # 2. Cambios en el estado operativo
        # ------------------------------------------
        operativo_anterior = anterior.get("estado_operativo")
        operativo_actual = actual.get("estado_operativo")

        if operativo_anterior != operativo_actual:
            severidad_por_estado = {
                "normal": "info",
                "desconocido": "info",
                "alarma": "advertencia",
                "error": "error",
                "falla": "error",
            }

            severidad = severidad_por_estado.get(
                operativo_actual,
                "advertencia",
            )

            self._registrar_evento(
                equipo_id=equipo_id,
                tipo="cambio_operativo",
                severidad=severidad,
                mensaje=(
                    f"El estado operativo cambió de "
                    f"{operativo_anterior} a {operativo_actual}."
                ),
                detalles={
                    "estado_anterior": operativo_anterior,
                    "estado_nuevo": operativo_actual,
                },
            )

        # ------------------------------------------
        # 3. Cambios de fase
        # ------------------------------------------
        fase_anterior = anterior.get("fase_activa")
        fase_actual = actual.get("fase_activa")

        if (
            anterior.get("conectada") is True
            and actual.get("conectada") is True
            and fase_anterior != fase_actual
        ):
            self._registrar_evento(
                equipo_id=equipo_id,
                tipo="cambio_fase",
                severidad="info",
                mensaje=(
                    f"La fase activa cambió de "
                    f"{fase_anterior} a {fase_actual}."
                ),
                detalles={
                    "fase_anterior": fase_anterior,
                    "fase_nueva": fase_actual,
                },
            )

        # ------------------------------------------
        # 4. Cambios en las fallas reportadas
        # ------------------------------------------
        fallas_anteriores = anterior.get("fallas", []) or []
        fallas_actuales = actual.get("fallas", []) or []

        if fallas_anteriores != fallas_actuales:
            nuevas_fallas = [
                falla for falla in fallas_actuales
                if falla not in fallas_anteriores
            ]

            fallas_resueltas = [
                falla for falla in fallas_anteriores
                if falla not in fallas_actuales
            ]

            if nuevas_fallas and not fallas_resueltas:
                mensaje = (
                    f"Se detectaron {len(nuevas_fallas)} "
                    f"nueva(s) falla(s) en la controladora."
                )
                severidad = "advertencia"

            elif fallas_resueltas and not nuevas_fallas:
                mensaje = (
                    f"Se resolvieron {len(fallas_resueltas)} "
                    f"falla(s) reportada(s)."
                )
                severidad = "info"

            else:
                mensaje = (
                    "Se actualizaron las fallas reportadas: "
                    f"{len(nuevas_fallas)} nueva(s), "
                    f"{len(fallas_resueltas)} resuelta(s)."
                )
                severidad = "advertencia"

            if not fallas_actuales:
                mensaje += " No hay fallas reportadas."

            self._registrar_evento(
                equipo_id=equipo_id,
                tipo="cambio_fallas",
                severidad=severidad,
                mensaje=mensaje,
                detalles={
                    "fallas_anteriores": fallas_anteriores,
                    "fallas_actuales": fallas_actuales,
                    "nuevas_fallas": nuevas_fallas,
                    "fallas_resueltas": fallas_resueltas,
                },
            )


    def actualizar(self) -> dict:
        """
        Consulta todos los adaptadores, actualiza el estado
        almacenado y registra los cambios detectados.
        """

        with self._lock:
            hora_consulta = self._ahora()
            resultados = self.servicio.consultar_todas()

            for resultado in resultados:
                equipo_id = resultado.equipo_id
                anterior = self._estados.get(equipo_id)

                if ( 
                    not resultado.consulta_exitosa
                    or resultado.estado is None
                ):
                    error = (
                        resultado.error
                        or "La consulta no devolvió un estado válido."
                    )

                    # Evita repetir el mismo evento de error en
                    # cada consulta mientras persista el problema.
                    if anterior is None or anterior.get("error") is None:
                        self._registrar_evento(
                            equipo_id=equipo_id,
                            tipo="error_lectura",
                            severidad="error",
                            mensaje="Falló la lectura de la controladora.",
                            detalles={"error": error},
                        )

                    self._estados[equipo_id] = {
                        "equipo_id": equipo_id,
                        "consulta_exitosa": False,
                        "error": error,
                        "estado": (
                            anterior.get("estado")
                            if anterior is not None
                            else None
                        ),
                        "ultima_consulta": hora_consulta,
                        "ultima_respuesta_valida": (
                            anterior.get("ultima_respuesta_valida")
                            if anterior is not None
                            else None
                        ),
                        "dato_desactualizado": (
                            anterior is not None
                            and anterior.get("estado") is not None
                        ),
                    }

                    continue

                estado_actual = resultado.estado

                datos_actuales = asdict(estado_actual)

                if anterior is not None and anterior.get("error"):
                    self._registrar_evento(
                        equipo_id=equipo_id,
                        tipo="lectura_recuperada",
                        severidad="info",
                        mensaje="La consulta volvió a responder correctamente.",
                        detalles={"error_anterior": anterior["error"]},
                    )

                estado_anterior = (
                    anterior.get("estado")
                    if anterior is not None
                    else None
                )

                if estado_anterior is None:
                    """self._registrar_evento(
                        equipo_id=equipo_id,
                        tipo="lectura_inicial",
                        severidad="info",
                        mensaje="Se recibió una lectura válida.",
                    )"""
                    # Primera lectura: establecer el estado de referencia.
                    # No generar un evento, porque no representa un cambio operativo.
                    pass
                else:
                    self._comparar_estados(
                        equipo_id,
                        estado_anterior,
                        datos_actuales,
                    )

                self._estados[equipo_id] = {
                    "equipo_id": equipo_id,
                    "consulta_exitosa": True,
                    "error": None,
                    "estado": datos_actuales,
                    "ultima_consulta": hora_consulta,
                    "ultima_respuesta_valida": hora_consulta,
                    "dato_desactualizado": False,
                }

            self._ultima_actualizacion = hora_consulta
            return self.obtener_snapshot()

    @staticmethod
    def _calcular_resumen_salud(controladoras: list[dict]) -> dict:
        """Clasifica las controladoras y genera un resumen general de salud."""

        resumen = {
            "total": len(controladoras),
            "normales": 0,
            "advertencias": 0,
            "errores": 0,
            "desconectadas": 0,
        }

        for controladora in controladoras:

            # 1. Primero verificamos si la consulta fue exitosa, es decir, si hubo comunicación con la controladora.
            # Una lectura fallida no debe considerarse como un estado operativo saludable, sino como un problema de comunicación.
            if(
                not controladora.get("consulta_exitosa")
                or controladora.get("estado") is None
            ):
                resumen["errores"] += 1
                continue

            estado = controladora["estado"]

            # 2. Verificamos si la controladora está desconectada.
            if not estado.get("conectada", False):
                resumen["desconectadas"] += 1
                continue

            estado_operativo = (
                estado.get("estado_operativo")
                or "desconocido"
            ).lower()

            # 3. Errores operativos.
            if estado_operativo in ("error", "falla"):
                resumen["errores"] += 1
                continue

            # 4. Advertencias operativas.
            if (
                estado_operativo in ("alarma", "desconocido")
                or estado.get("fallas")
            ):
                resumen["advertencias"] += 1
                continue

            # 5. Estados normales.
            if estado_operativo == "normal":
                resumen["normales"] += 1
                continue

            # 6. Cualquier otro estado operativo NO reconocido se considera una advertencia.
            resumen["advertencias"] += 1

        return resumen


    def obtener_snapshot(self) -> dict:
        """Devuelve una copia segura de los estados almacenados."""

        with self._lock:
            controladoras = [
                deepcopy(estado)
                for estado in self._estados.values()
            ]

            resumen_salud = self._calcular_resumen_salud(controladoras)

            return {
                "actualizado_en": self._ultima_actualizacion,
                "total": len(controladoras),
                "resumen_salud": resumen_salud,
                "controladoras": controladoras,
            }

    def obtener_eventos(self, limite: int = 50) -> list[dict]:
        """Devuelve los eventos más recientes."""

        if limite < 1:
            return []

        with self._lock:
            
            if self.almacen_eventos is not None:
                # SQLite devuelve los más recientes primero.
                # Invertimos el orden para conservar el formato anterior.
                eventos = self.almacen_eventos.obtener_recientes(limite)
                eventos.reverse()
                return deepcopy(eventos)

            eventos = list(self._eventos)[-limite:]
            return deepcopy(eventos)