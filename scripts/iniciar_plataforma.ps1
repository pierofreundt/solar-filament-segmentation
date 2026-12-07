# Inicia Filum en local, sin Docker: API e interfaz en http://127.0.0.1:8000
# Uso, desde la raíz del repositorio:
#   powershell -ExecutionPolicy Bypass -File scripts\iniciar_plataforma.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\iniciar_plataforma.ps1 -Puerto 8010
param([int]$Puerto = 8000)

$raiz = Split-Path -Parent $PSScriptRoot
# src contiene el paquete filamentos; plataforma\backend contiene la aplicación app
$env:PYTHONPATH = "$raiz\src;$raiz\plataforma\backend"

$python = "python"
if (Test-Path "$raiz\.venv\Scripts\python.exe") { $python = "$raiz\.venv\Scripts\python.exe" }

Write-Host "Filum en http://127.0.0.1:$Puerto  (documentación de la API en /api/docs)"
& $python -m uvicorn app.main:app --host 127.0.0.1 --port $Puerto
