"""Comando Django: instalar en geografica/management/commands/."""
import csv
from pathlib import Path
from django.apps import apps
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = 'Carga provincias, departamentos y localidades desde CSV, sin duplicar códigos.'

    def add_arguments(self, parser):
        parser.add_argument('--carpeta', required=True, type=Path, help='Carpeta de los tres CSV.')
        parser.add_argument('--validar', action='store_true', help='Comprueba la carga y revierte todos los cambios.')

    def handle(self, *args, **options):
        folder = options['carpeta'].expanduser().resolve()
        specs = [
            ('provincias', 'Provincia', None, None),
            ('departamentos', 'Departamento', 'provincia', 'provincias'),
            ('localidades', 'Localidad', 'departamento', 'departamentos'),
        ]
        data = {}
        models = {}
        for filename, modelname, relation, parent in specs:
            model = apps.get_model('geografica', modelname)
            models[filename] = model
            path = folder / (filename + '.csv')
            try:
                with path.open(encoding='utf-8-sig', newline='') as f:
                    reader = csv.DictReader(f)
                    required = {'codigo_georef','nombre','categoria'}
                    if relation:
                        required.add(relation + '_codigo_georef')
                    if not required.issubset(reader.fieldnames or []):
                        raise CommandError(f'{path.name}: faltan columnas {sorted(required - set(reader.fieldnames or []))}')
                    rows = list(reader)
            except OSError as exc:
                raise CommandError(str(exc)) from exc
            seen = set()
            if not rows:
                raise CommandError(f'{path.name}: archivo vacío.')
            for line, row in enumerate(rows, 2):
                if None in row or any(value is None for value in row.values()):
                    raise CommandError(f'{path.name}, fila {line}: cantidad de columnas incorrecta.')
                for field in ('codigo_georef','nombre','categoria'):
                    value = row[field]
                    if (field != 'categoria' and not value.strip()) or len(value) > model._meta.get_field(field).max_length:
                        raise CommandError(f'{path.name}, fila {line}: {field} vacío o demasiado largo.')
                code = row['codigo_georef']
                if code in seen:
                    raise CommandError(f'{path.name}: código duplicado {code}.')
                seen.add(code)
            data[filename] = {r['codigo_georef']:r for r in rows}
            if relation:
                for row in rows:
                    code = row[relation + '_codigo_georef']
                    if code not in data[parent]:
                        raise CommandError(f'{path.name}: {row["codigo_georef"]} referencia {relation} inexistente {code}.')

        # Los tres niveles se confirman juntos; cualquier error revierte la carga.
        with transaction.atomic():
            objects = {}
            for filename, modelname, relation, parent in specs:
                model = models[filename]
                current = {o.codigo_georef:o for o in model.objects.all()}
                created, updated, unchanged = [], [], 0
                fields = ['nombre','categoria']
                if relation:
                    fields.append(relation)
                for code, row in data[filename].items():
                    values = {'nombre':row['nombre'],'categoria':row['categoria']}
                    if relation:
                        values[relation + '_id'] = objects[parent][row[relation + '_codigo_georef']].pk
                    # Se conservan coordenadas si el modelo ya declara lat/lon.
                    for coord in ('lat','lon'):
                        if coord in {f.name for f in model._meta.fields} and coord in row:
                            values[coord] = model._meta.get_field(coord).to_python(row[coord]) if row[coord] else None
                            if coord not in fields:
                                fields.append(coord)
                    obj = current.get(code)
                    if obj is None:
                        created.append(model(codigo_georef=code, **values))
                    elif any(getattr(obj,k) != v for k,v in values.items()):
                        for key,value in values.items():
                            setattr(obj,key,value)
                        updated.append(obj)
                    else:
                        unchanged += 1
                model.objects.bulk_create(created, batch_size=500)
                if updated:
                    model.objects.bulk_update(updated, fields, batch_size=500)
                objects[filename] = {o.codigo_georef:o for o in model.objects.all()}
                self.stdout.write(f'{modelname}: {len(created)} nuevos, {len(updated)} actualizados, {unchanged} sin cambios.')
            if options['validar']:
                transaction.set_rollback(True)
                self.stdout.write(self.style.SUCCESS('Validación correcta. No se guardó ningún cambio.'))
            else:
                self.stdout.write(self.style.SUCCESS('Carga completa. No se eliminaron registros existentes.'))
