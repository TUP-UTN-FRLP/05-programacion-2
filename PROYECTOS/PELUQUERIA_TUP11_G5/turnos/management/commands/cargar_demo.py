"""Carga datos de ejemplo para probar el sistema.

Uso:
    python manage.py cargar_demo           # agrega los datos (si no existen)
    python manage.py cargar_demo --borrar  # borra todo y vuelve a cargar
"""
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from clientes.models import Cliente
from servicios.models import Estilista, Servicio
from turnos import servicios as reglas
from turnos.models import Turno

# Usuario de prueba para entrar al sistema y al admin (solo para desarrollo).
USUARIO_DEMO = 'recepcion'
CLAVE_DEMO = 'peluqueria2026'

SERVICIOS = [
    ('Corte de dama', 'Lavado, corte y secado.', 45, '9500'),
    ('Corte de caballero', 'Corte a máquina y tijera.', 30, '7000'),
    ('Arreglo de barba', 'Perfilado y toalla caliente.', 20, '4500'),
    ('Coloración', 'Tintura completa con producto incluido.', 90, '25000'),
    ('Mechas', 'Mechas o balayage.', 120, '38000'),
    ('Peinado', 'Peinado para eventos.', 40, '12000'),
    ('Alisado', 'Alisado con keratina.', 150, '45000'),
]

ESTILISTAS = [
    ('Laura', 'Méndez', '221 555-0101', ['Corte de dama', 'Coloración', 'Mechas', 'Peinado']),
    ('Martín', 'Ríos', '221 555-0102', ['Corte de caballero', 'Arreglo de barba']),
    ('Sofía', 'Paz', '221 555-0103', ['Corte de dama', 'Peinado', 'Alisado', 'Coloración']),
]

CLIENTES = [
    ('Ana', 'García', '30111222', '221 444-1001', 'ana.garcia@example.com'),
    ('Bruno', 'López', '32123456', '221 444-1002', ''),
    ('Carla', 'Fernández', '35987654', '221 444-1003', 'carla.f@example.com'),
    ('Diego', 'Martínez', '28765432', '221 444-1004', ''),
    ('Elena', 'Sosa', '40123987', '221 444-1005', 'elena.sosa@example.com'),
    ('Federico', 'Torres', '38456123', '221 444-1006', ''),
]

# (días desde hoy, hora, minutos, DNI del cliente, apellido estilista, servicio)
TURNOS = [
    (-3, 10, 0, '30111222', 'Méndez', 'Coloración'),
    (-2, 11, 0, '32123456', 'Ríos', 'Corte de caballero'),
    (-1, 16, 30, '35987654', 'Paz', 'Peinado'),
    (0, 9, 30, '28765432', 'Ríos', 'Arreglo de barba'),
    (0, 12, 0, '40123987', 'Méndez', 'Corte de dama'),
    (0, 17, 0, '38456123', 'Ríos', 'Corte de caballero'),
    (0, 15, 0, '35987654', 'Paz', 'Alisado'),
    (1, 10, 0, '30111222', 'Paz', 'Corte de dama'),
    (1, 15, 0, '32123456', 'Ríos', 'Arreglo de barba'),
    (2, 9, 0, '40123987', 'Méndez', 'Mechas'),
    (3, 14, 0, '28765432', 'Ríos', 'Corte de caballero'),
    (5, 11, 30, '38456123', 'Paz', 'Peinado'),
]


class Command(BaseCommand):
    help = 'Carga servicios, estilistas, clientes y turnos de ejemplo.'

    def add_arguments(self, parser):
        parser.add_argument('--borrar', action='store_true', help='Borra los datos antes de cargar.')

    @transaction.atomic
    def handle(self, *args, **opciones):
        if opciones['borrar']:
            Turno.objects.all().delete()
            Estilista.objects.all().delete()
            Servicio.objects.all().delete()
            Cliente.objects.all().delete()
            self.stdout.write('Datos anteriores borrados.')

        servicios = self._cargar_servicios()
        estilistas = self._cargar_estilistas(servicios)
        clientes = self._cargar_clientes()
        creados = self._cargar_turnos(clientes, estilistas, servicios)
        self._crear_usuario()

        self.stdout.write(self.style.SUCCESS(
            f'Listo: {len(servicios)} servicios, {len(estilistas)} estilistas, '
            f'{len(clientes)} clientes y {creados} turnos nuevos.'
        ))
        self.stdout.write(f'Usuario de prueba: {USUARIO_DEMO} / clave: {CLAVE_DEMO}')

    def _cargar_servicios(self):
        servicios = {}
        for nombre, descripcion, duracion, precio in SERVICIOS:
            servicio, _ = Servicio.objects.get_or_create(
                nombre=nombre,
                defaults={'descripcion': descripcion, 'duracion': duracion, 'precio': Decimal(precio)},
            )
            servicios[nombre] = servicio
        return servicios

    def _cargar_estilistas(self, servicios):
        estilistas = {}
        for nombre, apellido, telefono, que_hace in ESTILISTAS:
            estilista, _ = Estilista.objects.get_or_create(
                nombre=nombre, apellido=apellido, defaults={'telefono': telefono},
            )
            estilista.servicios.add(*(servicios[s] for s in que_hace))
            estilistas[apellido] = estilista
        return estilistas

    def _cargar_clientes(self):
        clientes = {}
        for nombre, apellido, dni, telefono, email in CLIENTES:
            cliente, _ = Cliente.objects.get_or_create(
                dni=dni,
                defaults={'nombre': nombre, 'apellido': apellido, 'telefono': telefono, 'email': email},
            )
            clientes[dni] = cliente
        return clientes

    def _cargar_turnos(self, clientes, estilistas, servicios):
        hoy = timezone.localdate()
        creados = 0
        for dias, hora, minutos, dni, apellido, nombre_servicio in TURNOS:
            momento = timezone.make_aware(datetime.combine(hoy + timedelta(days=dias), time(hora, minutos)))
            datos = {
                'cliente': clientes[dni],
                'estilista': estilistas[apellido],
                'servicio': servicios[nombre_servicio],
                'fecha_hora': momento,
            }
            if Turno.objects.filter(**datos).exists():
                continue
            if momento < timezone.now():
                # Turnos del pasado: se cargan directo como historial ya atendido.
                Turno.objects.create(**datos, estado=Turno.Estado.COMPLETADO)
            else:
                # Turnos futuros: pasan por las reglas de negocio como cualquier alta.
                reglas.guardar_turno(Turno(**datos))
            creados += 1
        return creados

    def _crear_usuario(self):
        Usuario = get_user_model()
        if not Usuario.objects.filter(username=USUARIO_DEMO).exists():
            Usuario.objects.create_superuser(USUARIO_DEMO, '', CLAVE_DEMO)
