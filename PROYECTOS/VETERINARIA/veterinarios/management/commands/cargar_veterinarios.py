"""Carga masiva de veterinarios desde un CSV.

    python manage.py cargar_veterinarios                      # usa veterinarios/data/veterinarios.csv
    python manage.py cargar_veterinarios --archivo otro.csv   # otro archivo
    python manage.py cargar_veterinarios --simular            # muestra qué haría, sin guardar

El CSV tiene las columnas `nombre`, `apellido`, `dni`, `matricula` y `especialidad`
(la especialidad puede quedar vacía). Sirve coma o punto y coma como separador.
La matrícula identifica al veterinario: si ya existe (sin importar mayúsculas) no se
toca ni se duplica, así que se puede correr varias veces.

Al crear cada veterinario se crea también su cuenta de usuario (DNI como username,
is_staff=True) con una contraseña por defecto que se muestra en la salida.
"""
import csv
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accesos.servicios import generar_clave_temporal
from veterinarios.models import Veterinario

ARCHIVO_POR_DEFECTO = Path(__file__).resolve().parents[2] / 'data' / 'veterinarios.csv'
COLUMNAS = ('nombre', 'apellido', 'dni', 'matricula', 'especialidad')
LARGOS = {'nombre': 100, 'apellido': 100, 'dni': 8, 'matricula': 20, 'especialidad': 100}


def _limpiar(texto):
    """Saca espacios de más (también los del medio)."""
    return ' '.join((texto or '').split())


class Command(BaseCommand):
    help = 'Carga veterinarios desde un CSV (por defecto veterinarios/data/veterinarios.csv).'

    def add_arguments(self, parser):
        parser.add_argument('--archivo', default=str(ARCHIVO_POR_DEFECTO), help='Ruta del CSV.')
        parser.add_argument('--simular', action='store_true', help='No guarda nada: solo cuenta lo que se cargaría.')
        parser.add_argument('--clave', default=None, help='Contraseña fija para todos. Si no se da, se genera una por veterinario.')

    def handle(self, *args, archivo, simular, clave, **options):
        filas = self._leer(Path(archivo))

        nuevos = existentes = 0
        creados = []

        with transaction.atomic():
            for fila in filas:
                if Veterinario.objects.filter(matricula__iexact=fila['matricula']).exists():
                    existentes += 1
                    continue
                password = clave or generar_clave_temporal()
                vet = Veterinario(**fila)
                vet._clave_plana = password
                vet.save()
                creados.append((fila['dni'], fila['apellido'], fila['nombre'], password))
                nuevos += 1
            if simular:
                transaction.set_rollback(True)

        prefijo = '[Simulación, no se guardó nada] ' if simular else ''
        self.stdout.write(self.style.SUCCESS(
            f'{prefijo}Veterinarios nuevos: {nuevos}. Ya existían (por matrícula): {existentes}.'
        ))
        if creados:
            self.stdout.write('\nUsuarios creados (is_staff=True):')
            for dni, apellido, nombre, pw in creados:
                self.stdout.write(f'  DNI: {dni}  ({apellido}, {nombre})  Contraseña: {pw}')

    def _leer(self, ruta):
        """Devuelve la lista de filas validadas, o corta con un error claro (sin cargar nada)."""
        if not ruta.is_file():
            raise CommandError(f'No existe el archivo: {ruta}')

        with ruta.open(encoding='utf-8-sig', newline='') as archivo:
            encabezado = archivo.readline()
            archivo.seek(0)
            delimitador = ';' if ';' in encabezado else ','
            lector = csv.DictReader(archivo, delimiter=delimitador)
            columnas = [_limpiar(c).lower() for c in (lector.fieldnames or [])]
            faltan = [c for c in COLUMNAS if c not in columnas]
            if faltan:
                raise CommandError(f'Al CSV le faltan las columnas: {", ".join(faltan)}.')
            lector.fieldnames = columnas

            filas, lineas_por_matricula, lineas_por_dni = [], {}, {}
            for numero, datos in enumerate(lector, start=2):
                fila = {c: _limpiar(datos.get(c)) for c in COLUMNAS}
                if not any(fila.values()):
                    continue  # fila vacía
                for campo in ('nombre', 'apellido', 'dni', 'matricula'):
                    if not fila[campo]:
                        raise CommandError(f'Línea {numero}: falta {campo}.')
                for campo, largo in LARGOS.items():
                    if len(fila[campo]) > largo:
                        raise CommandError(f'Línea {numero}: {campo} puede tener hasta {largo} caracteres.')
                # DNI: 7 u 8 dígitos
                if not (fila['dni'].isdigit() and len(fila['dni']) in (7, 8)):
                    raise CommandError(f'Línea {numero}: el DNI debe tener 7 u 8 dígitos.')
                # Duplicados en el CSV
                clave_mat = fila['matricula'].lower()
                if clave_mat in lineas_por_matricula:
                    raise CommandError(
                        f'Línea {numero}: la matrícula {fila["matricula"]} ya aparece en la línea '
                        f'{lineas_por_matricula[clave_mat]}.'
                    )
                lineas_por_matricula[clave_mat] = numero
                if fila['dni'] in lineas_por_dni:
                    raise CommandError(
                        f'Línea {numero}: el DNI {fila["dni"]} ya aparece en la línea '
                        f'{lineas_por_dni[fila["dni"]]}.'
                    )
                lineas_por_dni[fila['dni']] = numero
                filas.append(fila)
        return filas
