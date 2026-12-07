import tempfile
import unittest

from pathlib import Path

from services.almacen_eventos import AlmacenEventos


class TestAlmacenEventos(unittest.TestCase):

    def setUp(self):
        self.directorio = tempfile.TemporaryDirectory()
        self.ruta_db = Path(self.directorio.name) / "trafficlab.db"

        self.almacen = AlmacenEventos(self.ruta_db)

    def tearDown(self):
        self.directorio.cleanup()

    def crear_evento(self, mensaje="Evento de prueba"):
        return {
            "fecha": "2026-11-04T10:00:00.000+00:00",
            "equipo_id": "CTRL-001",
            "tipo": "cambio_fase",
            "severidad": "info",
            "mensaje": mensaje,
            "detalles": {
                "fase_anterior": "A",
                "fase_nueva": "B",
            },
        }

    def test_guarda_evento_y_asigna_id(self):
        evento = self.almacen.guardar(self.crear_evento())

        self.assertEqual(evento["id"], 1)
        self.assertEqual(evento["equipo_id"], "CTRL-001")

    def test_recupera_eventos_guardados(self):
        self.almacen.guardar(self.crear_evento())

        eventos = self.almacen.obtener_recientes()

        self.assertEqual(len(eventos), 1)
        self.assertEqual(
            eventos[0]["detalles"]["fase_nueva"],
            "B",
        )

    def test_conserva_eventos_tras_recrear_almacen(self):
        self.almacen.guardar(self.crear_evento())

        nuevo_almacen = AlmacenEventos(self.ruta_db)
        eventos = nuevo_almacen.obtener_recientes()

        self.assertEqual(len(eventos), 1)
        self.assertEqual(eventos[0]["id"], 1)

    def test_ids_son_persistentes_y_consecutivos(self):
        primero = self.almacen.guardar(self.crear_evento("Primero"))

        nuevo_almacen = AlmacenEventos(self.ruta_db)
        segundo = nuevo_almacen.guardar(self.crear_evento("Segundo"))

        self.assertEqual(primero["id"], 1)
        self.assertEqual(segundo["id"], 2)

    def test_obtener_posteriores_a_un_id(self):
        self.almacen.guardar(self.crear_evento("Primero"))
        self.almacen.guardar(self.crear_evento("Segundo"))
        self.almacen.guardar(self.crear_evento("Tercero"))

        eventos = self.almacen.obtener_posteriores(1)

        self.assertEqual(len(eventos), 2)
        self.assertEqual(eventos[0]["mensaje"], "Segundo")
        self.assertEqual(eventos[1]["mensaje"], "Tercero")

    def test_limite_menor_a_uno_devuelve_lista_vacia(self):
        self.almacen.guardar(self.crear_evento())

        self.assertEqual(
            self.almacen.obtener_recientes(0),
            [],
        )

        self.assertEqual(
            self.almacen.obtener_posteriores(0, 0),
            [],
        )

    def test_rechaza_evento_sin_campos_requeridos(self):
        with self.assertRaises(ValueError):
            self.almacen.guardar({
                "equipo_id": "CTRL-001",
            })

    # Pruebas de nueva tabla "jornadas" de eventos

    def test_crea_una_jornada_abierta_al_inicializar(self):
        jornada = self.almacen.obtener_jornada_abierta()

        self.assertIsNotNone(jornada)
        self.assertEqual(jornada["estado"], "abierta")
        self.assertIsNotNone(jornada["fecha_inicio"])
        self.assertIsNone(jornada["fecha_cierre"])

    def test_asigna_eventos_a_la_jornada_abierta(self):
        evento = self.almacen.guardar(self.crear_evento())

        jornada = self.almacen.obtener_jornada_abierta()

        self.assertEqual(
            evento["jornada_id"],
            jornada["id"],
        )

    def test_cierra_jornada_abierta(self):
        jornada_original = self.almacen.obtener_jornada_abierta()

        jornada_cerrada = self.almacen.cerrar_jornada_abierta()

        self.assertEqual(
            jornada_cerrada["id"],
            jornada_original["id"],
        )
        self.assertEqual(jornada_cerrada["estado"], "cerrada")
        self.assertIsNotNone(jornada_cerrada["fecha_cierre"])

        self.assertIsNone(
            self.almacen.obtener_jornada_abierta()
        )

    def test_crea_nueva_jornada_despues_del_cierre(self):
        jornada_original = self.almacen.obtener_jornada_abierta()

        self.almacen.cerrar_jornada_abierta()

        evento = self.almacen.guardar(self.crear_evento())

        nueva_jornada = self.almacen.obtener_jornada_abierta()

        self.assertNotEqual(
            jornada_original["id"],
            nueva_jornada["id"],
        )
        self.assertEqual(
            evento["jornada_id"],
            nueva_jornada["id"],
        )


    def test_no_crea_nueva_jornada_hasta_recibir_otro_evento(self):
        # Registrar un evento en la primera jornada.
        primer_evento = self.almacen.guardar(
            self.crear_evento("Evento de primera jornada")
        )

        jornada_original_id = primer_evento["jornada_id"]

        # Cerrar la jornada actual.
        jornada_cerrada = self.almacen.cerrar_jornada_abierta()

        self.assertEqual(jornada_cerrada["estado"], "cerrada")

        # Comprobar que no se creó otra jornada inmediatamente.
        self.assertIsNone(
            self.almacen.obtener_jornada_abierta()
        )

        jornadas = self.almacen.obtener_jornadas()

        self.assertEqual(len(jornadas), 1)

        # Recibir un nuevo evento.
        segundo_evento = self.almacen.guardar(
            self.crear_evento("Evento de segunda jornada")
        )

        # Comprobar que se creó una nueva jornada.
        nueva_jornada = self.almacen.obtener_jornada_abierta()

        self.assertIsNotNone(nueva_jornada)
        self.assertEqual(nueva_jornada["estado"], "abierta")

        self.assertNotEqual(
            nueva_jornada["id"],
            jornada_original_id,
        )

        # Comprobar que el nuevo evento pertenece a la nueva jornada.
        self.assertEqual(
            segundo_evento["jornada_id"],
            nueva_jornada["id"],
        )

        # Comprobar que el evento anterior sigue en la jornada cerrada.
        eventos_anteriores = (
            self.almacen.obtener_eventos_por_jornada(
                jornada_original_id
            )
        )

        self.assertEqual(len(eventos_anteriores), 1)
        self.assertEqual(
            eventos_anteriores[0]["mensaje"],
            "Evento de primera jornada",
        )

    def test_conserva_eventos_de_jornadas_cerradas(self):
            primer_evento = self.almacen.guardar(
                self.crear_evento("Evento de primera jornada")
            )

            self.almacen.cerrar_jornada_abierta()

            segundo_evento = self.almacen.guardar(
                self.crear_evento("Evento de segunda jornada")
            )

            eventos_primera_jornada = (
                self.almacen.obtener_eventos_por_jornada(
                    primer_evento["jornada_id"]
                )
            )

            self.assertEqual(len(eventos_primera_jornada), 1)
            self.assertEqual(
                eventos_primera_jornada[0]["mensaje"],
                "Evento de primera jornada",
            )
            self.assertNotEqual(
                primer_evento["jornada_id"],
                segundo_evento["jornada_id"],
            )

    def test_cuenta_eventos_de_una_jornada(self):
        jornada = self.almacen.obtener_jornada_abierta()

        self.almacen.guardar(
            self.crear_evento("Primer evento")
        )
        self.almacen.guardar(
            self.crear_evento("Segundo evento")
        )

        cantidad = self.almacen.contar_eventos_por_jornada(
            jornada["id"]
        )

        self.assertEqual(cantidad, 2)

    def test_obtener_jornadas_incluye_total_eventos(self):
        # Primera jornada: dos eventos.
        primera_jornada = self.almacen.obtener_jornada_abierta()

        self.almacen.guardar(
            self.crear_evento("Evento 1")
        )
        self.almacen.guardar(
            self.crear_evento("Evento 2")
        )

        self.almacen.cerrar_jornada_abierta()

        # Segunda jornada: un evento.
        self.almacen.guardar(
            self.crear_evento("Evento 3")
        )

        jornadas = self.almacen.obtener_jornadas()

        self.assertEqual(len(jornadas), 2)

        # Deben aparecer de la más reciente a la más antigua.
        self.assertGreater(
            jornadas[0]["id"],
            jornadas[1]["id"],
        )

        # La segunda jornada debe tener un evento.
        self.assertEqual(jornadas[0]["total_eventos"], 1)
        self.assertEqual(jornadas[0]["estado"], "abierta")

        # La primera jornada debe conservar sus dos eventos.
        self.assertEqual(jornadas[1]["total_eventos"], 2)
        self.assertEqual(jornadas[1]["estado"], "cerrada")

    def test_obtener_jornadas_sin_eventos(self):
        jornadas = self.almacen.obtener_jornadas()

        self.assertEqual(len(jornadas), 1)
        self.assertEqual(jornadas[0]["total_eventos"], 0)
        self.assertEqual(jornadas[0]["estado"], "abierta")

    # --- Pruebas de eliminar una jornada y sus eventos asociados de manera controlada --- #
    def test_elimina_jornada_cerrada_y_sus_eventos(self):
        # Crear una jornada con dos eventos.
        jornada = self.almacen.obtener_jornada_abierta()

        self.almacen.guardar(
            self.crear_evento("Primer evento")
        )
        self.almacen.guardar(
            self.crear_evento("Segundo evento")
        )

        # Cerrar la jornada para permitirsu eliminación
        self.almacen.cerrar_jornada_abierta()

        # Eliminar la jornada.
        resultado = self.almacen.eliminar_jornada(
            jornada["id"]
        )

        # Comprobar el resultado de la operación.
        self.assertEqual(resultado["id"], jornada["id"])
        self.assertEqual(
            resultado["total_eventos_eliminados"],
            2,
        )

        # Comprobar que la jornada ya no existe.
        jornadas = self.almacen.obtener_jornadas()

        self.assertEqual(len(jornadas), 0)

        # Comprobar que tampoco existen sus eventos.
        eventos = self.almacen.obtener_todos()

        self.assertEqual(len(eventos), 0)

    def test_elimina_jornada_cerrada_sin_eventos(self):
        jornada = self.almacen.obtener_jornada_abierta()

        # Cerrar la jornada sin registrar eventos.
        self.almacen.cerrar_jornada_abierta()

        resultado = self.almacen.eliminar_jornada(
            jornada["id"]
        )

        self.assertEqual(resultado["id"], jornada["id"])
        self.assertEqual(
            resultado["total_eventos_eliminados"],
            0,
        )

        self.assertEqual(
            self.almacen.obtener_jornadas(),
            [],
        )

    def test_rechaza_eliminar_jornada_abierta(self):
        jornada = self.almacen.obtener_jornada_abierta()

        self.almacen.guardar(
            self.crear_evento("Evento que debe conservarse")
        )

        # Intentar eliminar una jornada todavía abierta.
        with self.assertRaises(ValueError):
            self.almacen.eliminar_jornada(jornada["id"])

        # Comprobar que la jornada sigue existiendo.
        jornada_actual = self.almacen.obtener_jornada_abierta()

        self.assertIsNotNone(jornada_actual)
        self.assertEqual(jornada_actual["id"], jornada["id"])

        # Comprobar que el evento sigue conservando.
        eventos = self.almacen.obtener_eventos_por_jornada(
            jornada["id"]
        )

        self.assertEqual(len(eventos), 1)



    def test_eliminar_jornada_inexistente_devuelve_none(self):
        resultado = self.almacen.eliminar_jornada(999)

        self.assertIsNone(resultado)



    def test_eliminar_jornada_no_afecta_otras_jornadas(self):
        # Crear la primera jornada con un evento.
        primer_evento = self.almacen.guardar(
            self.crear_evento("Evento de primera jornada")
        )

        primera_jornada_id = primer_evento["jornada_id"]

        self.almacen.cerrar_jornada_abierta()

        # Crear una segunda jornada con otro evento.
        segundo_evento = self.almacen.guardar(
            self.crear_evento("Evento de segunda jornada")
        )

        segunda_jornada_id = segundo_evento["jornada_id"]

        # Cerrar también la segunda jornada.
        self.almacen.cerrar_jornada_abierta()

        # Eliminar únicamente la primera jornada.
        resultado = self.almacen.eliminar_jornada(
            primera_jornada_id
        )

        self.assertEqual(resultado["id"], primera_jornada_id)
        self.assertEqual(
            resultado["total_eventos_eliminados"],
            1,
        )

        # Comprobar que la primera jornada ya no existe.
        jornadas = self.almacen.obtener_jornadas()

        ids_jornadas = [j["id"] for j in jornadas]

        self.assertNotIn(primera_jornada_id, ids_jornadas)

        # Comprobar que la segunda jornada permanece.
        self.assertIn(segunda_jornada_id, ids_jornadas)

        # Comprobar que el evento de la segunda jornada permanece.
        eventos = self.almacen.obtener_eventos_por_jornada(
            segunda_jornada_id
        )

        self.assertEqual(len(eventos), 1)
        self.assertEqual(
            eventos[0]["mensaje"],
            "Evento de segunda jornada",
        )


if __name__ == "__main__":
    unittest.main()