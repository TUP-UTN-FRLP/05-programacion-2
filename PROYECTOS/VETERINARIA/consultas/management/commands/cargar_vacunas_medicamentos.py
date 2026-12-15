"""Carga masiva de vacunas y medicamentos desde CSVs.

    python manage.py cargar_vacunas_medicamentos                           # usa consultas/data/
    python manage.py cargar_vacunas_medicamentos --vacunas otro.csv        # otro archivo de vacunas
    python manage.py cargar_vacunas_medicamentos --medicamentos otro.csv   # otro archivo de medicamentos
    python manage.py cargar_vacunas_medicamentos --simular                 # muestra qué haría, sin guardar

Ambos CSVs: columna `nombre`.
Se puede correr varias veces: no duplica datos.
"""
import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from consultas.models import Vacuna, Medicamento

DIR_DATOS = Path(__file__).resolve().parents[2] / 'data'


def _limpiar(texto):
    return ' '.join((texto or '').split())


def _leer_csv(ruta):
    if not ruta.is_file():
        raise CommandError(f'No existe el archivo: {ruta}')
    with ruta.open(encoding='utf-8-sig', newline='') as archivo:
        encabezado = archivo.readline()
        archivo.seek(0)
        delimitador = ';' if ';' in encabezado else ','
        lector = csv.DictReader(archivo, delimiter=delimitador)
        cols = [_limpiar(c).lower() for c in (lector.fieldnames or [])]
        if 'nombre' not in cols:
            raise CommandError(f'{ruta.name}: falta la columna «nombre».')
        lector.fieldnames = cols
        filas = []
        for numero, datos in enumerate(lector, start=2):
            nombre = _limpiar(datos.get('nombre'))
            if not nombre:
                continue
            filas.append(nombre)
    return filas


def _cargar(modelo, nombres, simular):
    nuevos = existentes = 0
    for nombre in nombres:
        if modelo.objects.filter(nombre__iexact=nombre).exists():
            existentes += 1
            continue
        modelo.objects.create(nombre=nombre)
        nuevos += 1
    return nuevos, existentes


class Command(BaseCommand):
    help = 'Carga vacunas y medicamentos desde CSVs (por defecto consultas/data/).'

    def add_arguments(self, parser):
        parser.add_argument('--vacunas', default=str(DIR_DATOS / 'vacunas.csv'), help='CSV de vacunas.')
        parser.add_argument('--medicamentos', default=str(DIR_DATOS / 'medicamentos.csv'), help='CSV de medicamentos.')
        parser.add_argument('--simular', action='store_true', help='No guarda nada.')

    def handle(self, *args, vacunas, medicamentos, simular, **options):
        nombres_vacunas = _leer_csv(Path(vacunas))
        nombres_medicamentos = _leer_csv(Path(medicamentos))

        with transaction.atomic():
            nuevas_v, existentes_v = _cargar(Vacuna, nombres_vacunas, simular)
            nuevos_m, existentes_m = _cargar(Medicamento, nombres_medicamentos, simular)

            if simular:
                transaction.set_rollback(True)

        prefijo = '[Simulación] ' if simular else ''
        self.stdout.write(self.style.SUCCESS(
            f'{prefijo}Vacunas: {nuevas_v} nuevas, {existentes_v} existentes. '
            f'Medicamentos: {nuevos_m} nuevos, {existentes_m} existentes.'
        ))
