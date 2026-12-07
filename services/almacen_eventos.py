
import json
import sqlite3

from contextlib import closing
from datetime import datetime, timezone, date, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


class AlmacenEventos:
    """Gestiona el almacenamiento persistente de eventos y jornadas de TrafficLab."""

    def __init__(self, ruta_db: str | Path):
        self.ruta_db = Path(ruta_db)
        self.ruta_db.parent.mkdir(parents=True, exist_ok=True)

        self._crear_tabla()

    def _conectar(self):
        """Abre una conexión independiente a la base de datos SQLite."""
        conexion = sqlite3.connect(
            self.ruta_db,
            timeout=10
        )
        conexion.row_factory = sqlite3.Row
        return conexion

    @staticmethod
    def _ahora_utc() -> str:
        """Obtiene la fecha y hora actual en UTC."""
        return datetime.now(timezone.utc).isoformat(timespec="seconds")

    @staticmethod
    def _crear_jornada_en_conexion(conexion, fecha_inicio: str | None = None) -> int:
        """Crea una jornada abierta dentro de una conexión existente."""

        if fecha_inicio is None:
            fecha_inicio = AlmacenEventos._ahora_utc()

        cursor = conexion.execute(
            """
            INSERT INTO jornadas (
                fecha_inicio,
                fecha_cierre,
                estado
            ) VALUES (?, NULL, 'abierta')
            """,
            (fecha_inicio,)
        )

        return cursor.lastrowid

    def _crear_tabla(self):
        """Crea las tablas y migra de forma segura los eventos existentes."""

        with closing(self._conectar()) as conexion:
            with conexion:

                # Crear la tabla de eventos si todavía no existe.
                conexion.execute(
                    """
                    CREATE TABLE IF NOT EXISTS eventos (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        fecha TEXT NOT NULL,
                        equipo_id TEXT NOT NULL,
                        tipo TEXT NOT NULL,
                        severidad TEXT NOT NULL,
                        mensaje TEXT NOT NULL,
                        detalles_json TEXT NOT NULL
                    )
                    """
                )

                # Crear la nueva tabla de jornadas.
                conexion.execute(
                    """
                    CREATE TABLE IF NOT EXISTS jornadas (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        fecha_inicio TEXT NOT NULL,
                        fecha_cierre TEXT,
                        estado TEXT NOT NULL
                            CHECK (estado IN ('abierta', 'cerrada'))
                    )
                    """
                )

                # Comprobar si eventos ya tiene la columna jornada_id.
                columnas = {
                    fila["name"]
                    for fila in conexion.execute(
                        "PRAGMA table_info(eventos)"
                    ).fetchall()
                }

                # Agregar la columna solamente si todavía no existe.
                if "jornada_id" not in columnas:
                    conexion.execute(
                        """
                        ALTER TABLE eventos
                        ADD COLUMN jornada_id INTEGER
                        """
                    )

                # Comprobar si existe una jornada abierta.
                jornada_abierta = conexion.execute(
                    """
                    SELECT id
                    FROM jornadas
                    WHERE estado = 'abierta'
                    ORDER BY id DESC
                    LIMIT 1
                    """
                ).fetchone()

                # Crear una jornada inicial si no existe.
                if jornada_abierta is None:
                    jornada_id = self._crear_jornada_en_conexion(
                        conexion
                    )
                else:
                    jornada_id = jornada_abierta["id"]

                # Asignar los eventos históricos que todavía no
                # tienen jornada a la jornada inicial o abierta.
                conexion.execute(
                    """
                    UPDATE eventos
                    SET jornada_id = ?
                    WHERE jornada_id IS NULL
                    """,
                    (jornada_id,)
                )

                # Ajustar el inicio de cada jornada a la fecha
                # de su primer evento registrado.
                conexion.execute(
                    """
                    UPDATE jornadas
                    SET fecha_inicio = (
                        SELECT MIN(eventos.fecha)
                        FROM eventos
                        WHERE eventos.jornada_id = jornadas.id
                    )
                    WHERE EXISTS (
                        SELECT 1
                        FROM eventos
                        WHERE eventos.jornada_id = jornadas.id
                    )
                    """
                )

                # Índice para acelerar las consultas por jornada.
                conexion.execute(
                    """
                    CREATE INDEX IF NOT EXISTS
                    idx_eventos_jornada_id
                    ON eventos(jornada_id)
                    """
                )

                # Garantizar que solamente exista una jornada abierta.
                conexion.execute(
                    """
                    CREATE UNIQUE INDEX IF NOT EXISTS
                    idx_jornadas_una_abierta
                    ON jornadas(estado)
                    WHERE estado = 'abierta'
                    """
                )

    def guardar(self, evento: dict) -> dict:
        """Guarda un evento y lo asigna a la jornada abierta."""

        campos_requeridos = (
            "fecha",
            "equipo_id",
            "tipo",
            "severidad",
            "mensaje",
        )

        for campo in campos_requeridos:
            if campo not in evento:
                raise ValueError(
                    f"El evento no contiene el campo requerido '{campo}'"
                )

        detalles = evento.get("detalles") or {}

        try:
            detalles_json = json.dumps(
                detalles,
                ensure_ascii=False
            )
        except (TypeError, ValueError) as error:
            raise ValueError(
                "Los detalles del evento no se pueden convertir a JSON."
            ) from error

        with closing(self._conectar()) as conexion:
            with conexion:

                # Recuperar la jornada abierta.
                jornada = conexion.execute(
                    """
                    SELECT id
                    FROM jornadas
                    WHERE estado = 'abierta'
                    ORDER BY id DESC
                    LIMIT 1
                    """
                ).fetchone()

                # Si no hay jornada abierta, crear una nueva.
                if jornada is None:
                    jornada_id = self._crear_jornada_en_conexion(
                        conexion,
                        fecha_inicio=evento["fecha"]
                    )
                else:
                    jornada_id = jornada["id"]

                # Guardar el evento asociado a la jornada.
                cursor = conexion.execute(
                    """
                    INSERT INTO eventos (
                        fecha,
                        equipo_id,
                        tipo,
                        severidad,
                        mensaje,
                        detalles_json,
                        jornada_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        evento["fecha"],
                        evento["equipo_id"],
                        evento["tipo"],
                        evento["severidad"],
                        evento["mensaje"],
                        detalles_json,
                        jornada_id
                    )
                )

                nuevo_id = cursor.lastrowid

        return {
            "id": nuevo_id,
            "fecha": evento["fecha"],
            "equipo_id": evento["equipo_id"],
            "tipo": evento["tipo"],
            "severidad": evento["severidad"],
            "mensaje": evento["mensaje"],
            "detalles": detalles,
            "jornada_id": jornada_id,
        }

    @staticmethod
    def _convertir_fila(fila) -> dict:
        """Convierte una fila de la base de datos en un diccionario."""

        return {
            "id": fila["id"],
            "fecha": fila["fecha"],
            "equipo_id": fila["equipo_id"],
            "tipo": fila["tipo"],
            "severidad": fila["severidad"],
            "mensaje": fila["mensaje"],
            "detalles": json.loads(fila["detalles_json"]),
            "jornada_id": fila["jornada_id"],
        }

    def obtener_recientes(self, limite: int = 50) -> list[dict]:
        """Obtiene los eventos más recientes hasta el límite especificado."""

        if limite < 1:
            return []

        with closing(self._conectar()) as conexion:
            filas = conexion.execute(
                """
                SELECT *
                FROM eventos
                ORDER BY id DESC
                LIMIT ?
                """,
                (limite,)
            ).fetchall()

        return [
            self._convertir_fila(fila)
            for fila in filas
        ]

    def obtener_todos(self) -> list[dict]:
        """Obtiene todos los eventos en orden cronológico."""

        with closing(self._conectar()) as conexion:
            filas = conexion.execute(
                """
                SELECT *
                FROM eventos
                ORDER BY fecha ASC, id ASC
                """
            ).fetchall()

        return [
            self._convertir_fila(fila)
            for fila in filas
        ]

    def obtener_posteriores(
        self,
        ultimo_id: int,
        limite: int = 50,
    ) -> list[dict]:
        """Devuelve eventos posteriores a un ID en orden cronológico."""

        if limite < 1:
            return []

        with closing(self._conectar()) as conexion:
            filas = conexion.execute(
                """
                SELECT *
                FROM eventos
                WHERE id > ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (ultimo_id, limite)
            ).fetchall()

        return [
            self._convertir_fila(fila)
            for fila in filas
        ]

    def obtener_jornada_abierta(self) -> dict | None:
        """Obtiene la jornada que se encuentra abierta."""

        with closing(self._conectar()) as conexion:
            fila = conexion.execute(
                """
                SELECT *
                FROM jornadas
                WHERE estado = 'abierta'
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()

        return dict(fila) if fila else None

    def cerrar_jornada_abierta(self) -> dict | None:
        """Cierra la jornada abierta sin eliminar sus eventos."""

        with closing(self._conectar()) as conexion:
            with conexion:

                jornada = conexion.execute(
                    """
                    SELECT id
                    FROM jornadas
                    WHERE estado = 'abierta'
                    ORDER BY id DESC
                    LIMIT 1
                    """
                ).fetchone()

                if jornada is None:
                    return None

                conexion.execute(
                    """
                    UPDATE jornadas
                    SET fecha_cierre = ?,
                        estado = 'cerrada'
                    WHERE id = ?
                    """,
                    (
                        self._ahora_utc(),
                        jornada["id"]
                    )
                )

                fila_actualizada = conexion.execute(
                    """
                    SELECT *
                    FROM jornadas
                    WHERE id = ?
                    """,
                    (jornada["id"],)
                ).fetchone()

        return dict(fila_actualizada)

    def obtener_jornadas(self) -> list[dict]:
        """Obtiene todas las jornadas y su total de eventos, de la más reciente a la más antigua."""

        with closing(self._conectar()) as conexion:
            filas = conexion.execute(
                """
                SELECT 
                    j.*,
                    COUNT(e.id) AS total_eventos
                FROM jornadas AS j
                LEFT JOIN eventos AS e
                    ON e.jornada_id = j.id
                GROUP BY j.id
                ORDER BY j.id DESC
                """
            ).fetchall()

        return [
            dict(fila)
            for fila in filas
        ]

   
    def buscar_jornadas(self, criterio: str) -> list[dict]:
        """Busca jornadas por ID exacto o por fecha de inicio/cierre.

        Las fechas se interpretan en la zona horaria de Guadalajara.
        Un criterio vacío devuelve todas las jornadas.
        """

        criterio = str(criterio or "").strip()

        # Si el campo está vacío, devolver todas las jornadas.
        if not criterio:
            return self.obtener_jornadas()

        # Preparar la consulta base y sus parámetros.
        consulta = """
            SELECT
                j.*,
                COUNT(e.id) AS total_eventos
            FROM jornadas AS j
            LEFT JOIN eventos AS e
                ON e.jornada_id = j.id
        """

        parametros = ()

        # Si el criterio contiene únicamente dígitos,
        # buscar una coincidencia exacta del ID.
        if criterio.isdigit():
            consulta += """
                WHERE j.id = ?
            """
            parametros = (int(criterio),)

        else:
            # Intentar interpretar el criterio como AAAA-MM-DD.
            try:
                fecha_busqueda = date.fromisoformat(criterio)

                # Exigir el formato exacto AAAA-MM-DD.
                if fecha_busqueda.isoformat() != criterio:
                    return []

            except ValueError:
                return []

            # Definir los límites del día en horario de Guadalajara.
            zona_local = ZoneInfo("America/Mexico_City")

            inicio_local = datetime.combine(
                fecha_busqueda,
                time.min,
                tzinfo=zona_local
            )

            fin_local = datetime.combine(
                fecha_busqueda + timedelta(days=1),
                time.min,
                tzinfo=zona_local
            )

            # Convertir ambos límites a UTC para compararlos
            # con las fechas almacenadas en la base de datos.
            inicio_utc = inicio_local.astimezone(timezone.utc).isoformat()
            fin_utc = fin_local.astimezone(timezone.utc).isoformat()

            consulta += """
                WHERE (
                    (
                        julianday(j.fecha_inicio) >= julianday(?)
                        AND julianday(j.fecha_inicio) < julianday(?)
                    )
                    OR
                    (
                        j.fecha_cierre IS NOT NULL
                        AND julianday(j.fecha_cierre) >= julianday(?)
                        AND julianday(j.fecha_cierre) < julianday(?)
                    )
                )
            """

            parametros = (
                inicio_utc,
                fin_utc,
                inicio_utc,
                fin_utc
            )

        consulta += """
            GROUP BY j.id
            ORDER BY j.id DESC
        """

        with closing(self._conectar()) as conexion:
            filas = conexion.execute(
                consulta,
                parametros
            ).fetchall()

        return [
            dict(fila)
            for fila in filas
        ]



    def obtener_eventos_por_jornada(
        self,
        jornada_id: int,
    ) -> list[dict]:
        """Obtiene los eventos pertenecientes a una jornada específica."""

        with closing(self._conectar()) as conexion:
            filas = conexion.execute(
                """
                SELECT *
                FROM eventos
                WHERE jornada_id = ?
                ORDER BY fecha ASC, id ASC
                """,
                (jornada_id,)
            ).fetchall()

        return [
            self._convertir_fila(fila)
            for fila in filas
        ]

    def contar_eventos_por_jornada(self, jornada_id: int) -> int:
        """Devuelve la cantidad de eventos asociados a una jornada."""

        with closing(self._conectar()) as conexion:
            fila = conexion.execute(
                """
                SELECT COUNT(*)
                FROM eventos
                WHERE jornada_id = ?
                """,
                (jornada_id,)
            ).fetchone()

        return fila[0]

    def eliminar_jornada(self, jornada_id: int) -> dict | None:
        """Elimina una jornada cerrada y todos sus eventos asociados.
        Devuelve None si la jornada no existe.
        Rechaza la eliminación de jornadas abiertas.
        """

        with closing(self._conectar()) as conexion:
            with conexion:

                # Bloquear escrituras concurrentes mientras se valida
                # y elimina la jornada.
                conexion.execute("BEGIN IMMEDIATE")

                # Verificar que la jornada exista.
                jornada = conexion.execute(
                    """
                    SELECT id, estado 
                    FROM jornadas 
                    WHERE id = ?
                    """,
                    (jornada_id,)
                ).fetchone()

                if jornada is None:
                    return None

                # No permitir eliminar una jornada que sigue abierta.
                if jornada["estado"] == "abierta":
                    raise ValueError(
                        "No se puede eliminar una jornada abierta."
                        "Primero debes cerrarla."
                    )

                # Contabilizar los eventos antes de eliminarlos.
                total_eventos = conexion.execute(
                    """
                    SELECT COUNT(*)
                    FROM eventos
                    WHERE jornada_id = ?
                    """,
                    (jornada_id,)
                ).fetchone()[0]

                # Eliminar los eventos asociados.
                conexion.execute(    
                    """
                    DELETE FROM eventos
                    WHERE jornada_id = ?
                    """,
                    (jornada_id,)
                )

                # Eliminar el registro de la jornada.
                conexion.execute(
                    """
                    DELETE FROM jornadas
                    WHERE id = ?
                    """,
                    (jornada_id,)
                )
        return {
            "id": jornada_id,
            "total_eventos_eliminados": total_eventos
        }