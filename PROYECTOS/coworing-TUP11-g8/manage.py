#!/usr/bin/env python3
"""Utilidad de línea de comandos de Django para tareas administrativas del sistema de coworking."""
import glob
import os
import sys
from pathlib import Path

# Incorporar automáticamente el entorno virtual local (.venv) si existe
BASE_DIR = Path(__file__).resolve().parent
for ruta_site in glob.glob(str(BASE_DIR / '.venv' / 'lib' / 'python*' / 'site-packages')):
    if ruta_site not in sys.path:
        sys.path.insert(0, ruta_site)


def main():
    """Ejecuta las tareas administrativas del proyecto core_coworking."""
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core_coworking.settings')
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "No se pudo importar Django. Verifique que el entorno virtual .venv esté instalado."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == '__main__':
    main()
