
import json

from io import BytesIO
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from openpyxl import Workbook
from openpyxl.styles import (
    Font,
    PatternFill,
    Alignment,
    Border,
    Side,
)


class ExportadorEventos:
    """Genera archivos Excel con el historial de eventos de TrafficLab."""

    @staticmethod
    def _separar_fecha_hora(fecha: str) -> tuple[str, str]:
        """Convierte una fecha ISO 8601 a la hora local de Jalisco."""

        try:
            fecha_convertida = datetime.fromisoformat(
                fecha.replace("Z", "+00:00")
            )

            # Si no tiene zona horaria, asumimos que está en UTC.
            if fecha_convertida.tzinfo is None:
                fecha_convertida = fecha_convertida.replace(
                    tzinfo=timezone.utc
                )

            zona_jalisco = ZoneInfo("America/Mexico_City")

            fecha_local = fecha_convertida.astimezone(zona_jalisco)

            return (
                fecha_local.strftime("%Y-%m-%d"),
                fecha_local.strftime("%H:%M:%S"),
            )

        except (ValueError, AttributeError):
            return str(fecha), ""

    @staticmethod
    def _etiqueta_detalle(clave: str) -> str:
        """Convierte claves técnicas en etiquetas legibles."""

        etiquetas = {
            "fase_anterior": "Fase anterior",
            "fase_nueva": "Fase nueva",
            "estado_anterior": "Estado anterior",
            "estado_nuevo": "Estado nuevo",
            "fallas_anteriores": "Fallas anteriores",
            "fallas_actuales": "Fallas actuales",
            "nuevas_fallas": "Nuevas fallas",
            "fallas_resueltas": "Fallas resueltas",
        }

        if clave in etiquetas:
            return etiquetas[clave]

        return clave.replace("_", " ").capitalize() # Reemplazamos las comillas y los guiones bajos para otorgar una salida más natural

    @staticmethod
    def _formatear_detalles(detalles: dict) -> str:
        """Transformar los detalles de un evento en un texto legible"""

        if not detalles:
            return "Sin detalles adicionales"

        def formatear_campos(campos, nivel=0):
            lineas = []
            sangria = " " * nivel

            for clave, valor in campos.items():
                etiqueta = ExportadorEventos._etiqueta_detalle(
                    str(clave)
                )

                if isinstance(valor, dict):
                    lineas.append(f"{sangria}{etiqueta}:")
                    lineas.extend(
                        formatear_campos(valor, nivel + 1)
                    )

                elif isinstance(valor, list):
                    lineas.append(f"{sangria}{etiqueta}:")

                    if not valor:
                        lineas.append(
                            f"{sangria} Sin registros"
                        )
                    else:
                        for elemento in valor:
                            if isinstance(elemento, dict):
                                lineas.extend(
                                    formatear_campos(
                                        elemento,
                                        nivel + 1
                                    )
                                )
                            else:
                                lineas.append(
                                    f"{sangria} - {elemento}"
                                )

                elif isinstance(valor, bool):
                    texto = "Sí" if valor else "No"
                    lineas.append(
                        f"{sangria}{etiqueta}: {texto}"
                    )

                elif valor is None:
                    lineas.append(
                        f"{sangria}{etiqueta}: No disponible"
                    )

                else:
                    lineas.append(
                        f"{sangria}{etiqueta}: {valor}"
                    )

            return lineas

        return "\n".join(formatear_campos(detalles))


    @staticmethod
    def _proteger_texto(valor) -> str:
        """Evita que textos externos se interpreten como fórmulas de Excel."""

        texto = str(valor if valor is not None else "")

        if texto.startswith(("=", "+", "-", "@", "\t", "\r")):
            texto = "'" + texto

        return texto

    @staticmethod
    def generar_excel(eventos: list[dict]) -> BytesIO:
        """Genera un archivo Excel con los eventos recibidos."""

        libro = Workbook()
        hoja = libro.active
        hoja.title = "Eventos"

        # Encabezados del reporte.
        encabezados = [
            "ID",
            "Día",
            "Hora",
            "Controladora",
            "Tipo",
            "Severidad",
            "Mensaje",
            "Detalles",
        ]

        hoja.append(encabezados)

        # Estilo del encabezado.
        relleno_encabezado = PatternFill(
            fill_type="solid",
            fgColor="1F2937",
        )

        for celda in hoja[1]:
            celda.font = Font(
                bold=True,
                color="FFFFFF",
            )
            celda.fill = relleno_encabezado
            celda.alignment = Alignment(
                horizontal="center",
                vertical="center",
            )

        # Estilos para separar visualmente las jornadas.
        rellenos_dia = [
            PatternFill(fill_type="solid", fgColor="FFFFFF"),
            PatternFill(fill_type="solid", fgColor="F3F4F6"),
        ]

        borde_inicio_dia = Border(
            top=Side(
                style="medium",
                color="64748B",
            )
        )

        dia_anterior = None
        indice_dia = -1

        for evento in eventos:
            dia, hora = ExportadorEventos._separar_fecha_hora(
                evento.get("fecha", "")
            )

            # Cambiar el formato visual al comenzar otro día.
            if dia != dia_anterior:
                indice_dia += 1
                dia_anterior = dia
                nuevo_dia = True
            else:
                nuevo_dia = False

            detalles = ExportadorEventos._formatear_detalles(
                evento.get("detalles") or {}
            )

            detalles = ExportadorEventos._proteger_texto(detalles)

            fila = [
                evento.get("id", ""),
                dia,
                hora,
                ExportadorEventos._proteger_texto(
                    evento.get("equipo_id", "")
                ),
                ExportadorEventos._proteger_texto(
                    evento.get("tipo", "")
                ),
                ExportadorEventos._proteger_texto(
                    evento.get("severidad", "")
                ),
                ExportadorEventos._proteger_texto(
                    evento.get("mensaje", "")
                ),
                detalles,
            ]

            hoja.append(fila)

            # Identificar la fila que acabamos de agregar.
            numero_fila = hoja.max_row

            # Ajustar su altura según la cantidad de detalles.
            hoja.row_dimensions[numero_fila].height = min(
                120,
                max(25, detalles.count("\n") * 15 + 25)
            )

            for celda in hoja[numero_fila]:
                celda.fill = rellenos_dia[indice_dia % 2]
                celda.alignment = Alignment(
                    vertical="top",
                    wrap_text=True,
                )

                if nuevo_dia:
                    celda.border = borde_inicio_dia

            # Resaltar la severidad según su importancia.
            severidad = str(
                evento.get("severidad", "")
            ).lower()

            colores_severidad = {
                "info": "D1FAE5",
                "advertencia": "FEF3C7",
                "warning": "FEF3C7",
                "error": "FEE2E2",
                "critica": "FECACA",
                "crítica": "FECACA",
            }

            color = colores_severidad.get(severidad)

            if color:
                hoja.cell(
                    row=numero_fila,
                    column=6,
                ).fill = PatternFill(
                    fill_type="solid",
                    fgColor=color,
                )

        # Ajustes de presentación.
        anchos = {
            "A": 10,
            "B": 14,
            "C": 13,
            "D": 18,
            "E": 22,
            "F": 15,
            "G": 55,
            "H": 55,
        }

        for columna, ancho in anchos.items():
            hoja.column_dimensions[columna].width = ancho

        hoja.freeze_panes = "A2"
        hoja.auto_filter.ref = hoja.dimensions
        hoja.sheet_view.showGridLines = False

        hoja.row_dimensions[1].height = 25

        # Crear el archivo en memoria.
        archivo = BytesIO()
        libro.save(archivo)
        archivo.seek(0)

        return archivo
