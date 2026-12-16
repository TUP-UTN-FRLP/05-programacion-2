"""Carga masiva de especies y razas desde CSVs.

    python manage.py cargar_especies_razas                     # usa mascotas/data/
    python manage.py cargar_especies_razas --especies otro.csv # otro archivo de especies
    python manage.py cargar_especies_razas --razas otro.csv    # otro archivo de razas
    python manage.py cargar_especies_razas --simular           # muestra qué haría, sin guardar

Especies: columna `nombre`.
Razas: columnas `especie` y `nombre`.
Se puede correr varias veces: no duplica datos.
"""
import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from mascotas.models import Especie, Raza

DIR_DATOS = Path(__file__).resolve().parents[2] / 'data'


def _limpiar(texto):
    return ' '.join((texto or '').split())


def _leer_csv(ruta, columnas_requeridas):
    if not ruta.is_file():
        raise CommandError(f'No existe el archivo: {ruta}')
    with ruta.open(encoding='utf-8-sig', newline='') as archivo:
        encabezado = archivo.readline()
        archivo.seek(0)
        delimitador = ';' if ';' in encabezado else ','
        lector = csv.DictReader(archivo, delimiter=delimitador)
        cols = [_limpiar(c).lower() for c in (lector.fieldnames or [])]
        faltan = [c for c in columnas_requeridas if c not in cols]
        if faltan:
            raise CommandError(f'{ruta.name}: faltan las columnas: {", ".join(faltan)}.')
        lector.fieldnames = cols
        filas = []
        for numero, datos in enumerate(lector, start=2):
            fila = {c: _limpiar(datos.get(c)) for c in columnas_requeridas}
            if not any(fila.values()):
                continue
            for campo in columnas_requeridas:
                if not fila[campo]:
                    raise CommandError(f'{ruta.name}, línea {numero}: falta {campo}.')
            filas.append(fila)
    return filas


class Command(BaseCommand):
    help = 'Carga especies y razas desde CSVs (por defecto mascotas/data/).'

    def add_arguments(self, parser):
        parser.add_argument('--especies', default=str(DIR_DATOS / 'especies.csv'), help='CSV de especies.')
        parser.add_argument('--razas', default=str(DIR_DATOS / 'razas.csv'), help='CSV de razas.')
        parser.add_argument('--simular', action='store_true', help='No guarda nada.')

    def handle(self, *args, especies, razas, simular, **options):
        filas_especies = _leer_csv(Path(especies), ('nombre',))
        filas_razas = _leer_csv(Path(razas), ('especie', 'nombre'))

        nuevas_esp = existentes_esp = 0
        nuevas_raza = existentes_raza = 0

        with transaction.atomic():
            # Especies
            for fila in filas_especies:
                if Especie.objects.filter(nombre__iexact=fila['nombre']).exists():
                    existentes_esp += 1
                    continue
                Especie.objects.create(nombre=fila['nombre'])
                nuevas_esp += 1

            # Razas
            for fila in filas_razas:
                especie = Especie.objects.filter(nombre__iexact=fila['especie']).first()
                if especie is None:
                    raise CommandError(
                        f'La especie «{fila["especie"]}» del CSV de razas no existe. '
                        f'Cargala primero en el CSV de especies.'
                    )
                if Raza.objects.filter(especie=especie, nombre__iexact=fila['nombre']).exists():
                    existentes_raza += 1
                    continue
                Raza.objects.create(especie=especie, nombre=fila['nombre'])
                nuevas_raza += 1

            if simular:
                transaction.set_rollback(True)

        prefijo = '[Simulación] ' if simular else ''
        self.stdout.write(self.style.SUCCESS(
            f'{prefijo}Especies: {nuevas_esp} nuevas, {existentes_esp} existentes. '
            f'Razas: {nuevas_raza} nuevas, {existentes_raza} existentes.'
        ))
