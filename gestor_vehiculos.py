"""Administración de vehículos de la simulación."""


from vehiculos import Vehiculo


class GestorVehiculos:

    """Clase que gestiona una colección de vehículos en la simulación."""
    def __init__(self):
        self.vehiculos = []

    def agregar_vehiculo(self, vehiculo: Vehiculo) -> None:
        """Agrega un vehículo a la colección del gestor."""

        if not isinstance(vehiculo, Vehiculo):
            raise TypeError("Solo se pueden agregar objetos de tipo Vehiculo.")

        for existente in self.vehiculos:
            if existente.id == vehiculo.id:
                raise ValueError(
                    f"Ya existe un vehículo con ID {vehiculo.id}."
                )

        self.vehiculos.append(vehiculo)

    def obtener_vehiculos_por_eje(self, eje: str) -> list[Vehiculo]:
        """Devuelve los vehiculos pertenecientes a un eje específico ('NS' o 'EO')."""

        if eje not in ("NS", "SN", "EO", "OE"):
            raise ValueError("Sentido de circulación no válido.")

        return [
            vehiculo for vehiculo in self.vehiculos if vehiculo.eje == eje
        ]

    def actualizar_movimiento(self, delta_t: float) -> None:
        """Actualiza la posición de todos los vehículos según su velocidad y el tiempo transcurrido."""

        if delta_t < 0:
            raise ValueError("El tiempo transcurrido no puede ser negativo.")

        for vehiculo in self.vehiculos:
            vehiculo.avanzar(delta_t)

    def actualizar_circulacion(
        self,
        delta_t: float,
        estado_ns: str,
        estado_eo: str,
        linea_alto: float = 100.0,
        salida_interseccion: float = 120.0,
    ) -> None:
        
        """ Actualiza la circulación de los vehículos respetando los semáforos y la intersección. """

        if delta_t < 0:
            raise ValueError("El tiempo transcurrido no puede ser negativo.")

        if linea_alto < 0:
            raise ValueError("La línea de alto no puede ser negativa.")

        if salida_interseccion <= linea_alto:
            raise ValueError(
                "La salida de la intersección debe estar después de la línea de alto."
            )

        estados_validos = ("Verde", "Amarillo", "Rojo") # únicos estados válidos en los semáforos tradicionales

        if estado_ns not in estados_validos:
            raise ValueError("Estado semafórico NS no válido.")

        if estado_eo not in estados_validos:
            raise ValueError("Estado semafórico EO no válido.")

        for vehiculo in self.vehiculos:
            estado_semaforo = (
                estado_ns
                if vehiculo.eje in ("NS", "SN")
                else estado_eo
            )

            # ZONA 1: el vehículo está antes de la línea de alto
            if vehiculo.posicion < linea_alto:
                # Con rojo o amarillo, no debe cruzar la línea.
                if estado_semaforo != "Verde":
                    #vehiculo.posicion = min(
                        #vehiculo.posicion, linea_alto
                    #)
                    vehiculo.detener()
                    continue

                distancia_restante = linea_alto - vehiculo.posicion
                distancia_avance = vehiculo.velocidad * delta_t

                # Al llegar a la línea, espera un siguiente paso de simulación para entrar en la intersección
                if distancia_avance >= distancia_restante:
                    vehiculo.posicion = linea_alto
                    vehiculo.detener()
                else:
                    vehiculo.reanudar()
                    vehiculo.avanzar(delta_t)

            # ZONA 2: el vehículo está exactamente en la línea de alto.
            elif vehiculo.posicion  == linea_alto:
                # Un vehículo que todavía no ha entrado necesita verde.
                if not vehiculo.en_interseccion:
                    if estado_semaforo != "Verde":
                        vehiculo.detener()
                        continue

                     # Si ya entró, debe continuar despejando el cruce.
                vehiculo.reanudar()
                vehiculo.avanzar(delta_t)

                # Solo está dentro si avanzó más allá de la línea y todavía no ha llegado a la salida.
                #if delta_t > 0 and vehiculo.velocidad > 0:
                vehiculo.en_interseccion = (
                    vehiculo.posicion > linea_alto 
                    and
                    vehiculo.posicion < salida_interseccion
                )
                   

            # ZONA 3: el vehículo ya cruzó la línea de alto.
            else:
                # Continúa despejando el cruce, aunque cambie el semáforo.
                vehiculo.reanudar()
                vehiculo.avanzar(delta_t)

                vehiculo.en_interseccion = (
                    vehiculo.posicion < salida_interseccion
                )


                        
