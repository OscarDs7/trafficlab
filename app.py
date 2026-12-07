from flask import Flask, jsonify, render_template, request, Response, stream_with_context, send_file
import json, time
from simulador import InterseccionSimulada, TiemposFase

from vehiculos import Vehiculo
from gestor_vehiculos import GestorVehiculos

# Utilizamos asdict() para transformar el objeto Estado Controladora
# en un diccionario que Flask pueda devolver como JSON.
from dataclasses import asdict
from adaptadores.simulador import AdaptadorSimulado
from services.servicio_controladoras import ServicioControladoras
from services.monitor_controladoras import MonitorControladoras 
from services.monitor_runner import MonitorRunner

from services.almacen_eventos import AlmacenEventos
from pathlib import Path

from datetime import datetime
from zoneinfo import ZoneInfo
from services.exportador_eventos import ExportadorEventos


# Instancia del microframework de simulación
app = Flask(__name__) 

# Crear una instancia del adaptador de la controladora (solo 1 para la simulación)
adaptador_supervision = AdaptadorSimulado(
    equipo_id="GDL-SIM-001",
    fabricante="Simulado",
    modelo="Controladora de prueba",
)

# Adaptador simulado A: representa la controladora Dahua.
adaptador_controladora_a = AdaptadorSimulado(
    equipo_id="CTRL-001",
    fabricante="Dahua",
    modelo="DHI-ITRTSC-072B-HS",
    conectada=True,
    fase_activa="A"
)

# Adaptador simulado B: representa una segunda controladora.
adaptador_controladora_b = AdaptadorSimulado(
    equipo_id="CTRL-002",
    fabricante="Telvent",
    modelo="RMXY",
    conectada=False,
    fase_activa=None,
)

# Servicio que coordina ambas controladoras.
servicio_controladoras = ServicioControladoras({
    "CTRL-001": adaptador_controladora_a,
    "CTRL-002": adaptador_controladora_b
})

# ------------------------------------------
# Almacenamiento persistente de eventos
# ------------------------------------------

RUTA_BASE = Path(__file__).resolve().parent
RUTA_BASE_DATOS = RUTA_BASE / "data" / "trafficlab.db"

almacen_eventos = AlmacenEventos(RUTA_BASE_DATOS)

# ------------------------------------------
# Monitor centralizado de controladoras
# ------------------------------------------

monitor_controladoras = MonitorControladoras(
    servicio_controladoras, # servicio que consulta las controladoras
    almacen_eventos=almacen_eventos # almacenamiento persistente de eventos en SQLite
)

# Ejecutar periódico del monitor.
# Todavía no se inicia automáticamente: se puede iniciar con monitor_runner.iniciar() y detener con monitor_runner.detener().
monitor_runner = MonitorRunner(
    monitor_controladoras,
    intervalo_segundos=2.0
)

def iniciar_monitor():
    """Inicia el monitor periódico de controladoras si no está ya iniciado."""

    iniciado = monitor_runner.iniciar()

    if iniciado:
        print("Monitor de controladoras iniciado.")
    else:
        print("Advertencia: el monitor de controladoras ya estaba iniciado.")

    return iniciado

def detener_monitor():
    """Detiene el monitor periódico si todavía no está ejecutándose."""

    detenido = monitor_runner.detener(timeout=5.0)

    if detenido:
        print("Monitor de controladoras detenido.")
    else:
        print("Advertencia: no se pudo detener el monitor de controladoras en el tiempo esperado.")

    return detenido

# V0.1: tiempos educativos, modificables solo desde la interfaz de simulación.
simulador = InterseccionSimulada()


def crear_gestor_vehiculos():
    """Crea los vehículos en sus posiciones iniciales."""

    gestor = GestorVehiculos()

    # Vehículo 1: Norte -> Sur
    gestor.agregar_vehiculo(
        Vehiculo(id=1, eje="NS", posicion=0, velocidad=8)
    )

    # Vehículo 2: Sur -> Norte
    gestor.agregar_vehiculo(
        Vehiculo(id=2, eje="SN", posicion=0, velocidad=8)
    )

    # Vehículo 3: Este -> Oeste
    gestor.agregar_vehiculo(
        Vehiculo(id=3, eje="EO", posicion=15, velocidad=7)
    )

    # Vehículo 3: Oeste -> Este
    gestor.agregar_vehiculo(
        Vehiculo(id=4, eje="OE", posicion=15, velocidad=7)
    )

    return gestor

# Estado inicial al arrancar la aplicación.
gestor_vehiculos = crear_gestor_vehiculos()


@app.get("/")
def inicio():
    return render_template("index.html")


@app.get("/api/estado")
def estado():
    try:
        segundo = int(request.args.get("segundo", "0"))
        resumen = simulador.resumen(segundo)
        return jsonify({"ok": True, **resumen})
    except (ValueError, TypeError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.get("/api/vehiculos")
def obtener_vehiculos():
    """Devuelve las posiciones de los vehículos de la simulación."""

    return jsonify({
        "ok": True,
        "vehiculos": [
            {
                "id": vehiculo.id,
                "eje": vehiculo.eje,
                "posicion": vehiculo.posicion,
                "velocidad": vehiculo.velocidad,
                "estado": vehiculo.estado,
                "en_interseccion": vehiculo.en_interseccion,
            }
            for vehiculo in gestor_vehiculos.vehiculos
        ],
    })

@app.post("/api/paso")
def avanzar_simulacion():
    """Avanza un paso y devuelve semáforos y vehículos sincronizados"""

    datos = request.get_json(silent=True) or {} # se recibe los datos JSON y se convierten en un diccionario de datos de Python

    try:
        segundo = int(datos["segundo"])
        delta_t = float(datos.get("delta_t", 1))

        if segundo < 0:
            raise ValueError("El segundo no puede ser negativo.")

        if delta_t < 0 or delta_t > 1:
            raise ValueError("delta_t de estar entre 0 y 1 segundo.")

        resumen = simulador.resumen(segundo)

        gestor_vehiculos.actualizar_circulacion(
            delta_t = delta_t,
            estado_ns = resumen["norte_sur"],
            estado_eo = resumen["este_oeste"],
        )

        vehiculos = [
            {
                "id": vehiculo.id,
                "eje": vehiculo.eje,
                "posicion": vehiculo.posicion,
                "velocidad": vehiculo.velocidad,
                "estado": vehiculo.estado,
                "en_interseccion": vehiculo.en_interseccion,
            }
            for vehiculo in gestor_vehiculos.vehiculos
        ]

        return jsonify({
            "ok": True,
            **resumen,
            "vehiculos": vehiculos
        })

    except (KeyError, ValueError, TypeError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


@app.post("/api/configurar")
def configurar():
    """Actualiza tiempos del simulador únicamente; no configura hardware."""
    global simulador
    datos = request.get_json(silent=True) or {}
    try:
        ns = TiemposFase(
            verde=int(datos["ns_verde"]),
            amarillo=int(datos["ns_amarillo"]),
            despeje=int(datos["ns_despeje"]),
        )
        eo = TiemposFase(
            verde=int(datos["eo_verde"]),
            amarillo=int(datos["eo_amarillo"]),
            despeje=int(datos["eo_despeje"]),
        )
        ns.validar()
        eo.validar()
        simulador = InterseccionSimulada(ns, eo)
        return jsonify({"ok": True, "ciclo": simulador.tiempo_ciclo})
    except (KeyError, ValueError, TypeError) as exc:
        return jsonify({"ok": False, "error": str(exc)}), 400


# endpoint para el monitoreo simulado de la controladora
@app.get("/api/supervision")
def api_supervision():
    estado = adaptador_supervision.leer_estado()

    return jsonify({
        "ok": True,
        "supervision": asdict(estado),
    })

def serializar_resultado_controladora(resultado):
    """Convierte el resultado de una consulta en datos JSON."""

    return {
        "equipo_id": resultado.equipo_id,
        "consulta_exitosa": resultado.consulta_exitosa,
        "error": resultado.error,
        "estado": (
            asdict(resultado.estado)
            if resultado.estado is not None
            else None
        ),
    }

# Consulta todas las controladoras registradas.
@app.get("/api/controladoras")
def api_controladoras():
    resultados = servicio_controladoras.consultar_todas()

    return jsonify({
        "ok": True,
        "total": len(resultados),
        "controladoras": [
            serializar_resultado_controladora(resultado)
            for resultado in resultados
        ]
    })

# Consulta una controladora por su identificador
@app.get("/api/controladoras/<equipo_id>")
def api_controladora_detalle(equipo_id):
    try:
        resultado = servicio_controladoras.consultar_una(
            equipo_id
        )
    except KeyError:
        return jsonify({
            "ok": False,
            "error": f"No existe la controladora: {equipo_id}"
        }), 404

    return jsonify({
        "ok": True,
        "controladora": serializar_resultado_controladora(
            resultado
        ),
    })

# Devuelve el último estado consolidado por el monitor de controladoras.
@app.get("/api/monitor/snapshot")
def api_monitor_snapshot():
    return jsonify({
        "ok": True,
        "snapshot": monitor_controladoras.obtener_snapshot(),
    })

# Devuelve el historial de eventos registrados por el monitor de controladoras.
@app.get("/api/monitor/eventos")
def api_monitor_eventos():
    return jsonify({
        "ok": True,
        "eventos": monitor_controladoras.obtener_eventos(),
    })

# Devuelve la información de la jornada operativa actual.
@app.get("/api/monitor/jornada-activa")
def api_monitor_jornada_activa():
    jornada = almacen_eventos.obtener_jornada_abierta()

    if jornada is None:
        return jsonify({
            "ok": True,
            "jornada": None,
        })

    cantidad_eventos = almacen_eventos.contar_eventos_por_jornada(
        jornada["id"]
    )

    return jsonify({
        "ok": True,
        "jornada": {
            "id": jornada["id"],
            "fecha_inicio": jornada["fecha_inicio"],
            "fecha_cierre": jornada["fecha_cierre"],
            "estado": jornada["estado"],
            "total_eventos": cantidad_eventos
        }
    })

# Devuelve el historial completo de jornadas
@app.get("/api/monitor/jornadas")
def api_monitor_obtener_jornadas():
    jornadas = almacen_eventos.obtener_jornadas()

    return jsonify({
        "ok": True,
        "total_jornadas": len(jornadas),
        "jornadas": jornadas,
    }), 200

# Devuelve los eventos de una jornada específica.
@app.get("/api/monitor/jornadas/<int:jornada_id>/eventos")
def api_monitor_obtener_eventos_jornada(jornada_id):
    jornadas = almacen_eventos.obtener_jornadas()

    jornada = next(
        (
            jornada
            for jornada in jornadas
            if jornada["id"] == jornada_id
        ),
        None,
    )

    if jornada is None:
        return jsonify({
            "ok": False,
            "mensaje": "La jornada solicitada no existe.",
        }), 404

    eventos = almacen_eventos.obtener_eventos_por_jornada(
        jornada_id
    )

    return jsonify({
        "ok": True,
        "jornada": jornada,
        "total_eventos": len(eventos),
        "eventos": eventos,
    }), 200

# Elimina una jornada cerrada y todos sus eventos asociados.
@app.delete("/api/monitor/jornadas/<int:jornada_id>")
def api_monitor_eliminar_jornada(jornada_id):
    """Elimina una jornada cerrada y sus eventos de forma permanente."""

    try:
        resultado = almacen_eventos.eliminar_jornada(jornada_id)

    except ValueError as exc:
        # La jornada permanece abierta y no puede eliminarse.
        return jsonify({
            "ok": False,
            "mensaje": str(exc),
        }), 409

    # Verificar si la jornada solicitada existe.
    if resultado is None:
        return jsonify({
            "ok": False,
            "mensaje": "La jornada solicitada para eliminar no existe.",
        }), 404

    return jsonify({
        "ok": True,
        "mensaje": (
            f"La jornada {jornada_id} y sus eventos "
            "asociados se eliminaron correctamente."
        ),
        "jornada_id": resultado["id"],
        "total_eventos_eliminados": (
            resultado["total_eventos_eliminados"]
        ),
    }), 200

# Devuelve eventos y cierra la jornada correctamente
@app.post("/api/monitor/jornada/cerrar")
def api_monitor_cerrar_jornada():
    """Cierra la jornada activa y conserva sus eventos."""

    # Recuperar la jornada que está abierta
    jornada_activa = almacen_eventos.obtener_jornada_abierta()

    if jornada_activa is None:
        return jsonify({
            "ok": False,
            "mensaje": "No existe una jornada abierta para cerrar.",
        }), 409

    # Obtener el total de eventos antes del cierre.
    total_eventos = almacen_eventos.contar_eventos_por_jornada(
        jornada_activa["id"]
    )

    # Cerramos la jornada.
    jornada_cerrada = almacen_eventos.cerrar_jornada_abierta()

    if jornada_cerrada is None:
        return jsonify({
            "ok": False,
            "mensaje": "No fue posible cerrar la jornada.",
        }), 409

    return jsonify({
        "ok": True,
        "mensaje": "La jornada se cerró correctamente.",
        "jornada": {
            "id": jornada_cerrada["id"],
            "fecha_inicio": jornada_cerrada["fecha_inicio"],
            "fecha_cierre": jornada_cerrada["fecha_cierre"],
            "estado": jornada_cerrada["estado"],
            "total_eventos": total_eventos,
        },
    }), 200

# Descarga el historial completo de eventos en formato Excel.
@app.get("/api/monitor/exportar/excel")
def api_monitor_exportar_excel():
    """Genera y descarga un Excel con todos los eventos de TrafficLab."""

    # Recuperar todos los eventos directamente desde SQLite ordenados del más reciente al antiguo.
    eventos = list(reversed(almacen_eventos.obtener_todos()))

    # Generar el archivo Excel en memoria.
    archivo = ExportadorEventos.generar_excel(eventos)

    # Crear nombre único para cada descarga.
    zona_jalisco = ZoneInfo("America/Mexico_City")

    nombre_archivo = (
        "trafficlab_eventos_"
        f"{datetime.now(zona_jalisco).strftime('%Y%m%d_%H%M%S')}.xlsx"
    )

    return send_file(
        archivo,
        as_attachment=True,
        download_name=nombre_archivo,
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )

# Endpoint para exportar en excel por una jornada específica
@app.get("/api/monitor/jornadas/<int:jornada_id>/exportar/excel")
def api_monitor_exportar_jornada_excel(jornada_id):
    """Genera y descarga un Excel con los eventos de una jornada."""

    # Verificar que la jornada exista.
    jornadas = almacen_eventos.obtener_jornadas()

    # Búsqueda de un elemento dentro de la lista de "jornadas" donde id coincide con jornada_id
    jornada = next(
        (j for j in jornadas if j["id"] == jornada_id),
        None
    )

    if jornada is None:
        return jsonify({
            "ok": False,
            "mensaje": "La jornada solicitda no existe.",

        }), 404

    # Recuperar exclusivamente los eventos de esta jornada.
    eventos = list(reversed(
        almacen_eventos.obtener_eventos_por_jornada(jornada_id)
    ))

    if not eventos:
        return jsonify({
            "ok": False,
            "mensaje": "La jornada no tiene eventos para exportar.", 
        }), 404

    # Generar el archivo Excel reutilizando el exportador existente.
    archivo = ExportadorEventos.generar_excel(eventos)

    # Crear nombre del archivo con el identificador de la jornada.
    zona_jalisco = ZoneInfo("America/Mexico_City")

    nombre_archivo = (
        f"trafficlab_jornada_{jornada_id:03d}_"
        f"{datetime.now(zona_jalisco).strftime('%Y%m%d_%H%M%S')}.xlsx"
    )

    return send_file(
        archivo,
        as_attachment=True,
        download_name=nombre_archivo,
        mimetype=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
    )

@app.get("/api/monitor/stream")
def transmitir_monitor():
    """Transmite eventos del monitor de controladoras en tiempo real mediante Server-Sent Events (SSE)."""

    def generar():
        # Recuperar el último evento recibido por el navegador.
        ultimo_evento_id = request.headers.get("Last-Event-ID", "0")

        try:
            ultimo_evento_id = int(ultimo_evento_id)
        except ValueError:
            ultimo_evento_id = 0

        # Enviar el snapshot inicial al cliente.
        snapshot = monitor_controladoras.obtener_snapshot()
        ultima_actualizacion = snapshot.get("actualizado_en")

        yield (
            "event: snapshot\n"
            f"data: {json.dumps(snapshot, ensure_ascii=False)}\n\n"
        )

        ultima_actividad = time.monotonic()

        while True:
            # Consultar el estado almacenado en memoria.
            # Aquí NO se consulta directamente ninguna controladora.
            snapshot = monitor_controladoras.obtener_snapshot()

            # Enviar snapshot solamente cuando haya una nueva actualización.
            nueva_actualizacion = snapshot.get("actualizado_en")

            if nueva_actualizacion != ultima_actualizacion:
                ultima_actualizacion = nueva_actualizacion

                yield (
                    "event: snapshot\n"
                    f"data: {json.dumps(snapshot, ensure_ascii=False)}\n\n"
                )

                ultima_actividad = time.monotonic()

            # Recuperar los eventos más recientes desde el último evento recibido por el navegador.
            eventos = almacen_eventos.obtener_posteriores(
                ultimo_evento_id,
                limite=50
            )

            for evento in eventos:
                evento_id = evento["id"]

                yield (
                    f"id: {evento_id}\n"
                    "event: evento\n"
                    f"data: {json.dumps(evento, ensure_ascii=False)}\n\n"
                )

                ultimo_evento_id = evento_id
                ultima_actividad = time.monotonic()

            # Enviar un heartbeat para mantener activa la conexión.
            if time.monotonic() - ultima_actividad >= 15:
                yield ": heartbeat\n\n"
                ultima_actividad = time.monotonic()

            time.sleep(0.5)

    return Response(
        stream_with_context(generar()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        }
    )

# reinicio correcto de la simulación de semaforización
@app.post("/api/reiniciar")
def reiniciar_simulacion():
    global gestor_vehiculos

    gestor_vehiculos = crear_gestor_vehiculos()

    return jsonify({
        "ok": True,
        "mensaje": "Simulación reiniciada correctamente."
    })

# ---- Pruebas controladas para comprobar la actualización de los eventos por SSE en el navegador --- #

@app.route("/api/prueba/cambiar-comunicacion", methods=["POST"])
def prueba_cambiar_comunicacion():
    adaptador_controladora_a.conectada = (
        not adaptador_controladora_a.conectada
    )

    return jsonify({
        "ok": True,
        "equipo_id": "CTRL-001",
        "conectada": adaptador_controladora_a.conectada,
        "mensaje": (
            "Controladora conectada."
            if adaptador_controladora_a.conectada
            else "Controladora desconectada."
        )
    })

@app.route("/api/prueba/cambiar-fase", methods=["POST"])
def prueba_cambiar_fase():
    if not adaptador_controladora_a.conectada:
        return jsonify({
            "ok": False,
            "mensaje": "La controladora está desconectada."
        }), 400

    adaptador_controladora_a.fase_activa = (
        "B"
        if adaptador_controladora_a.fase_activa == "A"
        else "A"
    )

    return jsonify({
        "ok": True,
        "equipo_id": "CTRL-001",
        "fase_activa": adaptador_controladora_a.fase_activa
    })

@app.route("/api/prueba/cambiar-fallas", methods=["POST"])
def prueba_cambiar_fallas():
    if not adaptador_controladora_a.conectada:
        return jsonify({
            "ok": False,
            "mensaje": "La controladora está desconectada."
        }), 400

    if adaptador_controladora_a.fallas:
        adaptador_controladora_a.fallas = []
    else:
        adaptador_controladora_a.fallas = [
            "Falla simulada en detector vehicular",
            "Alarma de prueba"
        ]

    return jsonify({
        "ok": True,
        "equipo_id": "CTRL-001",
        "fallas": adaptador_controladora_a.fallas,
        "mensaje": (
            "Se eliminaron las fallas simuladas."
            if not adaptador_controladora_a.fallas
            else "Se activaron fallas simuladas."
        )
    })

# Bloque principal del programa: inicia el monitor y arranca el servidor web.
if __name__ == "__main__":
    try:
        iniciar_monitor()

        # Escuchar solo en localhost, puerto 5000
        app.run(
            host="127.0.0.1",
            port=5000,
            debug=False
        )
    finally:
        detener_monitor()