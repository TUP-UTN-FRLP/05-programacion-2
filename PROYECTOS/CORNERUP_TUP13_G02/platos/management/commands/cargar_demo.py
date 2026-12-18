from django.core.management.base import BaseCommand
from django.db import transaction

from platos.carta_demo import CARTA
from platos.models import OpcionPlato, Plato
from platos.precios_demo import PRECIOS, opciones_de


CORRECCIONES_PENDIENTES = {
    'rabas': ('categoria', 'guarniciones', 'platos_calientes'),
    'papas-noissette': ('nombre', 'Papas fritas noissette', 'Papas fritas noisette'),
    'pechuga-artesanal': ('acompanamiento_incluido', 'Papas noissette', 'Papas noisette'),
    'lomo-artesanal': ('acompanamiento_incluido', 'Papas noissette', 'Papas noisette'),
    'matambre-artesanal': ('acompanamiento_incluido', 'Papas noissette', 'Papas noisette'),
}


class Command(BaseCommand):
    help = 'Carga la carta del restaurante y los precios de diciembre de 2026.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--completar-pendientes',
            action='store_true',
            help='Aplica los precios a los platos de la carta que se importaron con precio pendiente.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        creados = 0
        completados = 0
        omitidos = 0

        for categoria, entradas in CARTA.items():
            for entrada in entradas:
                precio = PRECIOS[entrada.codigo]
                disponible = precio is not None and categoria != 'salsas'
                plato = Plato.objects.filter(codigo_carta=entrada.codigo).first()
                if plato:
                    if options['completar_pendientes'] and plato.precio is None and precio is not None:
                        self.completar_plato(plato, entrada, categoria, precio, disponible)
                        completados += 1
                    else:
                        omitidos += 1
                    continue
                if Plato.objects.filter(nombre__iexact=entrada.nombre).exists():
                    self.stdout.write(self.style.WARNING(f'Ya existe un plato llamado {entrada.nombre}.'))
                    omitidos += 1
                    continue

                plato, creado = Plato.objects.get_or_create(
                    codigo_carta=entrada.codigo,
                    defaults={
                        'nombre': entrada.nombre,
                        'categoria': categoria,
                        'descripcion': entrada.descripcion,
                        'acompanamiento_incluido': entrada.acompanamiento,
                        'precio': precio,
                        'activo': disponible,
                    },
                )
                if not creado:
                    omitidos += 1
                    continue

                OpcionPlato.objects.bulk_create(
                    OpcionPlato(
                        plato=plato, tipo=tipo, nombre=nombre, recargo=recargo,
                        activa=True, habitual=tipo == OpcionPlato.Tipo.VARIANTE and nombre == entrada.habitual,
                    )
                    for tipo, nombre, recargo in opciones_de(entrada, categoria)
                )
                creados += 1

        self.stdout.write(self.style.SUCCESS(
            f'Platos creados: {creados}. Precios pendientes completados: {completados}. '
            f'Platos existentes conservados: {omitidos}.'
        ))

    def completar_plato(self, plato, entrada, categoria, precio, disponible):
        campos = ['precio', 'activo']
        plato.precio = precio
        plato.activo = disponible
        correccion = CORRECCIONES_PENDIENTES.get(entrada.codigo)
        if correccion:
            campo, anterior, actual = correccion
            if getattr(plato, campo) == anterior and (
                campo != 'nombre' or not Plato.objects.filter(nombre__iexact=actual).exists()
            ):
                setattr(plato, campo, actual)
                campos.append(campo)
        plato.save(update_fields=campos)

        for tipo, nombre, recargo in opciones_de(entrada, categoria):
            opcion, creada = OpcionPlato.objects.get_or_create(
                plato=plato, tipo=tipo, nombre=nombre,
                defaults={
                    'recargo': recargo,
                    'activa': True,
                    'habitual': tipo == OpcionPlato.Tipo.VARIANTE and nombre == entrada.habitual,
                },
            )
            if not creada and opcion.recargo is None:
                opcion.recargo = recargo
                opcion.activa = True
                opcion.save(update_fields=['recargo', 'activa'])
