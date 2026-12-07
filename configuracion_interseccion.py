import json 
from pathlib import Path

# Ruta del proyecto: no depende de desde dónde ejecutemos Python
ruta_configuracion = (
    Path(__file__).resolve().parent
    / "data"
    / "interseccion_referencia.json"
)

direcciones_validas = {"N", "S", "E", "W"}
tipos_validos = {"vehicular", "peatonal"}

def validar_interseccion(datos: dict) -> None:
    """ Valida la estructura básica de una intersección. """

    if not isinstance(datos, dict):
        raise ValueError("")