"""
Comando que carga datos de ejemplo en GymUp.

Uso:
    python manage.py cargar_demo

Se puede correr varias veces: los socios se buscan por DNI y las cuotas por
socio y período, así que no se duplican. Las cuotas se arman para los últimos
tres meses a partir de la fecha de hoy, de modo que siempre haya cuotas
pagadas, vencidas y pendientes para mostrar.
"""
from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from usuarios.models import Cuota, Socio

# (dni, nombre, apellido, email, teléfono, fecha de nacimiento, activo)
SOCIOS = [
    ('40111222', 'Ana', 'Paz', 'ana.paz@ejemplo.com', '221-555-0101', date(2000, 5, 1), True),
    ('38999111', 'Bruno', 'Gil', 'bruno.gil@ejemplo.com', None, date(1995, 1, 12), True),
    ('42333444', 'Carla', 'Ruiz', 'carla.ruiz@ejemplo.com', '221-555-0103', date(2003, 9, 30), True),
    ('35777888', 'Diego', 'Sosa', 'diego.sosa@ejemplo.com', '221-555-0104', date(1990, 3, 3), False),
    ('41555666', 'Elena', 'Vera', 'elena.vera@ejemplo.com', None, date(2001, 7, 21), True),
    ('39888777', 'Federico', 'Luna', 'federico.luna@ejemplo.com', '221-555-0106', date(1996, 11, 2), True),
    ('43222111', 'Gabriela', 'Ríos', 'gabriela.rios@ejemplo.com', '221-555-0107', date(2004, 2, 14), True),
    ('37444555', 'Hernán', 'Acosta', 'hernan.acosta@ejemplo.com', None, date(1993, 6, 8), True),
    ('44666777', 'Inés', 'Molina', 'ines.molina@ejemplo.com', '221-555-0109', date(2005, 10, 19), True),
    ('36555444', 'Julián', 'Benítez', 'julian.benitez@ejemplo.com', '221-555-0110', date(1991, 4, 27), True),
]

# Socios que no pagaron la cuota del mes pasado: quedan como deudores
DEUDORES = {'38999111', '39888777'}

# Socios que ya pagaron la cuota del mes actual
AL_DIA_MES_ACTUAL = {'40111222', '42333444', '43222111'}

MONTO_CUOTA = Decimal('25000.00')
DIA_DE_PAGO = 8
DIA_DE_VENCIMIENTO = 20


def ultimos_meses(hoy, cantidad):
    """Devuelve los últimos meses como tuplas (mes, año), del más viejo al actual."""
    meses = []
    mes, anio = hoy.month, hoy.year
    for _ in range(cantidad):
        meses.append((mes, anio))
        mes -= 1
        if mes == 0:
            mes, anio = 12, anio - 1
    return list(reversed(meses))


class Command(BaseCommand):
    help = 'Carga socios y cuotas de ejemplo para probar y mostrar GymUp'

    def handle(self, *args, **options):
        hoy = timezone.localdate()
        meses = ultimos_meses(hoy, 3)
        primer_mes, primer_anio = meses[0]
        socios_nuevos = 0
        cuotas_nuevas = 0

        for dni, nombre, apellido, email, telefono, nacimiento, activo in SOCIOS:
            socio, creado = Socio.objects.get_or_create(
                dni=dni,
                defaults={
                    'nombre': nombre,
                    'apellido': apellido,
                    'email': email,
                    'telefono': telefono,
                    'fecha_nacimiento': nacimiento,
                    'fecha_alta': date(primer_anio, primer_mes, 1),
                    'activo': activo,
                },
            )
            socios_nuevos += creado

            for mes, anio in meses:
                es_mes_actual = (mes, anio) == (hoy.month, hoy.year)
                if not socio.activo and es_mes_actual:
                    continue

                fecha_pago = date(anio, mes, DIA_DE_PAGO)
                if es_mes_actual:
                    pagada = dni in AL_DIA_MES_ACTUAL and fecha_pago <= hoy
                elif (mes, anio) == meses[1]:
                    pagada = dni not in DEUDORES
                else:
                    pagada = True

                cuota, creada = Cuota.objects.get_or_create(
                    socio=socio,
                    periodo=f'{mes:02d}/{anio}',
                    defaults={
                        'monto': MONTO_CUOTA,
                        'fecha_vencimiento': date(anio, mes, DIA_DE_VENCIMIENTO),
                        'pagada': pagada,
                        'fecha_pago': fecha_pago if pagada else None,
                    },
                )
                cuotas_nuevas += creada

        self.stdout.write(self.style.SUCCESS(
            f'Datos de ejemplo listos: {socios_nuevos} socios y {cuotas_nuevas} cuotas nuevas '
            f'({Socio.objects.count()} socios y {Cuota.objects.count()} cuotas en total).'
        ))
