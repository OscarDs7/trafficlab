
import tempfile
import unittest

from pathlib import Path

from app import app as flask_app
import app as modulo_app

from services.almacen_eventos import AlmacenEventos


class TestApiJornadas(unittest.TestCase):

    def setUp(self):
        self.directorio = tempfile.TemporaryDirectory()
        self.ruta_db = Path(self.directorio.name) / "trafficlab.db"

        self.almacen_original = modulo_app.almacen_eventos
        self.almacen_pruebas = AlmacenEventos(self.ruta_db)

        modulo_app.almacen_eventos = self.almacen_pruebas

        flask_app.config.update(TESTING=True)
        self.client = flask_app.test_client()

    def tearDown(self):
        modulo_app.almacen_eventos = self.almacen_original
        self.directorio.cleanup()

    def crear_evento(self, mensaje="Evento de prueba"):
        return {
            "fecha": "2026-11-12T10:00:00+00:00",
            "equipo_id": "CTRL-001",
            "tipo": "cambio_fase",
            "severidad": "info",
            "mensaje": mensaje,
            "detalles": {
                "fase_anterior": "A",
                "fase_nueva": "B",
            },
        }

    def test_consultar_jornada_activa(self):
        respuesta = self.client.get(
            "/api/monitor/jornada-activa"
        )

        self.assertEqual(respuesta.status_code, 200)

        datos = respuesta.get_json()
        jornada = datos["jornada"]

        self.assertTrue(datos["ok"])
        self.assertIsNotNone(jornada)
        self.assertEqual(jornada["id"], 1)
        self.assertEqual(jornada["estado"], "abierta")
        self.assertIsNotNone(jornada["fecha_inicio"])
        self.assertIsNone(jornada["fecha_cierre"])

    
    def test_consultar_historial_de_jornadas(self):
        # Primera jornada: dos eventos.
        self.almacen_pruebas.guardar(
            self.crear_evento("Evento primera jornada 1")
        )
        self.almacen_pruebas.guardar(
            self.crear_evento("Evento primera jornada 2")
        )

        self.almacen_pruebas.cerrar_jornada_abierta()

        # Segunda jornada: un evento.
        self.almacen_pruebas.guardar(
            self.crear_evento("Evento segunda jornada")
        )

        respuesta = self.client.get(
            "/api/monitor/jornadas"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["total_jornadas"], 2)
        self.assertEqual(len(datos["jornadas"]), 2)

        jornadas = datos["jornadas"]

        # Orden descendente por ID.
        self.assertGreater(
            jornadas[0]["id"],
            jornadas[1]["id"],
        )

        # Segunda jornada.
        self.assertEqual(jornadas[0]["total_eventos"], 1)
        self.assertEqual(jornadas[0]["estado"], "abierta")

        # Primera jornada.
        self.assertEqual(jornadas[1]["total_eventos"], 2)
        self.assertEqual(jornadas[1]["estado"], "cerrada")

    def test_historial_incluye_jornada_sin_eventos(self):
        respuesta = self.client.get(
            "/api/monitor/jornadas"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(datos["total_jornadas"], 1)
        self.assertEqual(
            datos["jornadas"][0]["total_eventos"],
            0,
        )


    def test_consultar_total_eventos_de_jornada(self):
        self.almacen_pruebas.guardar(
            self.crear_evento("Primer evento")
        )
        self.almacen_pruebas.guardar(
            self.crear_evento("Segundo evento")
        )

        respuesta = self.client.get(
            "/api/monitor/jornada-activa"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            datos["jornada"]["total_eventos"],
            2,
        )

    def test_jornada_activa_sin_eventos(self):
        respuesta = self.client.get(
            "/api/monitor/jornada-activa"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(
            datos["jornada"]["total_eventos"],
            0,
        )

    def test_no_devuelve_jornada_cuando_no_hay_una_abierta(self):
        self.almacen_pruebas.cerrar_jornada_abierta()

        respuesta = self.client.get(
            "/api/monitor/jornada-activa"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(datos["ok"])
        self.assertIsNone(datos["jornada"])

    # Cerrar correctamente una jornada con eventos.
    def test_cerrar_jornada_activa(self):
        self.almacen_pruebas.guardar(
            self.crear_evento("Primer evento")
        )
        self.almacen_pruebas.guardar(
            self.crear_evento("Segundo evento")
        )

        respuesta = self.client.post(
            "/api/monitor/jornada/cerrar"
        )

        datos = respuesta.get_json()
        jornada = datos["jornada"]

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(datos["ok"])
        self.assertEqual(jornada["id"], 1)
        self.assertEqual(jornada["estado"], "cerrada")
        self.assertIsNotNone(jornada["fecha_cierre"])
        self.assertEqual(jornada["total_eventos"], 2)

    # No permitir cerrar cuando no hay jornada abierta.
    def test_cerrar_sin_jornada_activa(self):
        self.almacen_pruebas.cerrar_jornada_abierta()

        respuesta = self.client.post(
            "/api/monitor/jornada/cerrar"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 409)
        self.assertFalse(datos["ok"])
        self.assertIn("No existe una jornada abierta", datos["mensaje"])

    # Comprobar que los eventos se conservan 
    # y no se crea otra jornada automáticamente.
    def test_cerrar_jornada_conserva_eventos(self):
        self.almacen_pruebas.guardar(
            self.crear_evento("Evento que debe conservarse")
        )

        respuesta = self.client.post(
            "/api/monitor/jornada/cerrar"
        )

        self.assertEqual(respuesta.status_code, 200)

        # La jornada anterior debe permanecer en la base de datos.
        eventos = self.almacen_pruebas.obtener_eventos_por_jornada(1)

        self.assertEqual(len(eventos), 1)
        self.assertEqual(
            eventos[0]["mensaje"],
            "Evento que debe conservarse",
        )

        # No debe existir otra jornada abierta todavía.
        jornada_activa = self.almacen_pruebas.obtener_jornada_abierta()

        self.assertIsNone(jornada_activa)

    
    def test_consultar_eventos_de_una_jornada(self):
        primer_evento = self.almacen_pruebas.guardar(
            self.crear_evento("Evento primera jornada")
        )

        self.almacen_pruebas.cerrar_jornada_abierta()

        segundo_evento = self.almacen_pruebas.guardar(
            self.crear_evento("Evento segunda jornada")
        )

        respuesta = self.client.get(
            f"/api/monitor/jornadas/{primer_evento['jornada_id']}/eventos"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["total_eventos"], 1)
        self.assertEqual(len(datos["eventos"]), 1)

        self.assertEqual(
            datos["eventos"][0]["mensaje"],
            "Evento primera jornada",
        )

        self.assertNotEqual(
            primer_evento["jornada_id"],
            segundo_evento["jornada_id"],
        )

    def test_consultar_eventos_de_jornada_inexistente(self):
        respuesta = self.client.get(
            "/api/monitor/jornadas/999/eventos"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 404)
        self.assertFalse(datos["ok"])
        self.assertIn("no existe", datos["mensaje"])

    
    # --- Pruebas del endpoint para eliminar jornadas. --- #

    def test_eliminar_jornada_cerrada(self):
        # Crear una jornada con dos eventos.
        self.almacen_pruebas.guardar(
            self.crear_evento("Primer evento")
        )
        self.almacen_pruebas.guardar(
            self.crear_evento("Segundo evento")
        )

        # Cerrar la jornada.
        self.almacen_pruebas.cerrar_jornada_abierta()

        # Solicitar la eliminación mediante HTTP.
        respuesta = self.client.delete(
            "/api/monitor/jornadas/1"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["jornada_id"], 1)
        self.assertEqual(
            datos["total_eventos_eliminados"],
            2,
        )

        # Comprobar que la jornada fue eliminada.
        jornadas = self.almacen_pruebas.obtener_jornadas()

        self.assertEqual(len(jornadas), 0)

        # Comprobar que sus eventos también fueron eliminados.
        eventos = self.almacen_pruebas.obtener_todos()

        self.assertEqual(len(eventos), 0)

    def test_eliminar_jornada_inexistente(self):
        respuesta = self.client.delete(
            "/api/monitor/jornadas/999"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 404)
        self.assertFalse(datos["ok"])
        self.assertIn("no existe", datos["mensaje"])

    def test_rechazar_eliminacion_de_jornada_abierta(self):
        # Registrar un evento en la jornada activa.
        self.almacen_pruebas.guardar(
            self.crear_evento("Evento que debe conservarse")
        )

        # Intentar eliminarla sin cerrarla.
        respuesta = self.client.delete(
            "/api/monitor/jornadas/1"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 409)
        self.assertFalse(datos["ok"])
        self.assertIn("Primero debes cerrarla", datos["mensaje"])

        # Comprobar que la jornada continúa abierta.
        jornada = self.almacen_pruebas.obtener_jornada_abierta()

        self.assertIsNotNone(jornada)
        self.assertEqual(jornada["id"], 1)

        # Comprobar que el evento sigue existiendo.
        eventos = self.almacen_pruebas.obtener_eventos_por_jornada(1)

        self.assertEqual(len(eventos), 1)
        self.assertEqual(
            eventos[0]["mensaje"],
            "Evento que debe conservarse",
        )

    def test_eliminar_jornada_no_afecta_otras_jornadas(self):
        # Crear la primera jornada.
        primer_evento = self.almacen_pruebas.guardar(
            self.crear_evento("Evento de primera jornada")
        )

        primera_jornada_id = primer_evento["jornada_id"]

        self.almacen_pruebas.cerrar_jornada_abierta()

        # Crear la segunda jornada.
        segundo_evento = self.almacen_pruebas.guardar(
            self.crear_evento("Evento de segunda jornada")
        )

        segunda_jornada_id = segundo_evento["jornada_id"]

        self.almacen_pruebas.cerrar_jornada_abierta()

        # Eliminar la primera jornada mediante HTTP.
        respuesta = self.client.delete(
            f"/api/monitor/jornadas/{primera_jornada_id}"
        )

        datos = respuesta.get_json()

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(datos["ok"])
        self.assertEqual(datos["jornada_id"], primera_jornada_id)

        # Comprobar que la primera jornada ya no existe.
        jornadas = self.almacen_pruebas.obtener_jornadas()

        ids_jornadas = [j["id"] for j in jornadas]

        self.assertNotIn(primera_jornada_id, ids_jornadas)

        # Comprobar que la segunda jornada permanece.
        self.assertIn(segunda_jornada_id, ids_jornadas)

        # Comprobar que su evento también permanece.
        eventos = self.almacen_pruebas.obtener_eventos_por_jornada(
            segunda_jornada_id
        )

        self.assertEqual(len(eventos), 1)
        self.assertEqual(
            eventos[0]["mensaje"],
            "Evento de segunda jornada",
        )




if __name__ == "__main__":
    unittest.main()
