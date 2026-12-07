# Laboratorio semafórico V0.1

Simulador local educativo. No se conecta a controladoras reales ni envía órdenes a hardware.

## Requisitos
- Windows
- Python 3.11 o posterior
- VS Code

## Instalación (PowerShell)
```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Si PowerShell bloquea la activación, puedes ejecutar:
```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
y luego usar `.\.venv\Scripts\python.exe` en lugar de `python`.

## Ejecutar pruebas
```powershell
python -m unittest discover -s tests -v
```

## Ejecutar el panel
```powershell
python app.py
```
Abre la dirección local que Flask muestre en la terminal (normalmente http://127.0.0.1:5000).

## Modelo de esta versión
- Fase 1: movimientos Norte-Sur reciben verde; Este-Oeste permanece en rojo.
- Fase 2: movimientos Este-Oeste reciben verde; Norte-Sur permanece en rojo.
- Cada fase se modela con verde, amarillo y despeje todo-rojo.
- Los giros se consideran parte de cada eje para simplificar el laboratorio. No es un plan de tiempos para instalar en vía pública.
