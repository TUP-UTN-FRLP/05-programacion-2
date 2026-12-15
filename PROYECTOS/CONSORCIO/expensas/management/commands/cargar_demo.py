from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from expensas.models import CuponPago, Expensa
from inquilinos.models import Inquilino
from propietarios.models import Propietario
from unidades.models import PORCENTAJE_MAXIMO, Unidad

PROPIETARIOS = [
    ('Ana García', '30111222', 'ana.garcia@mail.com'),
    ('Bruno Pérez', '28333444', 'bruno.perez@mail.com'),
    ('Carla Gómez', '35555666', 'carla.gomez@mail.com'),
    ('Diego Fernández', '31777888', 'diego.fernandez@mail.com'),
    ('Elena Martínez', '27999000', 'elena.martinez@mail.com'),
    ('Federico López', '40123456', 'federico.lopez@mail.com'),
]

# (piso, depto, índice del titular en PROPIETARIOS). 8 unidades de 12,50% = 100%
UNIDADES = [
    (0, 'A', 0), (0, 'B', 1),
    (1, 'A', 2), (1, 'B', 3),
    (2, 'A', 4), (2, 'B', 0),
    (3, 'A', 5), (3, 'B', 1),
]
PORCENTAJE = Decimal('12.50')
GASTO_BASE_EDIFICIO = Decimal('800000')
CLAVE_DEMO = 'consorcio123'   # solo para la demo: cada vecino entra a "Mi cuenta" con esta clave
# Inquilino de ejemplo: alquila el 1° B (titular: Diego Fernández)
INQUILINO_DEMO = {
    'username': 'gaston', 'nombre': 'Gastón Ríos', 'dni': '33444555',
    'email': 'gaston.rios@mail.com', 'telefono': '221 555-0101', 'piso': 1, 'depto': 'B',
}


def periodos_recientes(cantidad=3):
    """Devuelve los últimos meses como (mes, anio), del más viejo al actual."""
    hoy = timezone.localdate()
    mes, anio = hoy.month, hoy.year
    periodos = []
    for _ in range(cantidad):
        periodos.append((mes, anio))
        mes -= 1
        if mes == 0:
            mes, anio = 12, anio - 1
    return list(reversed(periodos))


def obtener_o_crear_unidad(piso, depto, porcentaje, titular):
    """
    Como get_or_create, pero la unidad nueva pasa por full_clean():
    así respeta la regla de que los porcentajes no superen el 100%.
    """
    unidad = Unidad.objects.filter(piso=piso, depto=depto).first()
    if unidad:
        return unidad
    unidad = Unidad(piso=piso, depto=depto, porcentaje=porcentaje, titular=titular)
    try:
        unidad.full_clean()
    except ValidationError as error:
        raise CommandError(
            f'No se puede crear la unidad {unidad}: {" ".join(error.messages)} '
            'No se cargó nada. Usá --borrar para empezar de cero.'
        )
    unidad.save()
    return unidad


def usuario_demo(propietario):
    """
    Usuario del portal para un propietario de la demo: el primer nombre en minúscula
    ("Ana García" -> "ana") con la clave CLAVE_DEMO. Idempotente:
    - si el propietario ya tiene usuario, no se toca;
    - si el usuario ya existe, se reusa (no se le cambia la clave).
    Devuelve (usuario, aviso); el aviso explica por qué no se asoció, si pasó.
    """
    if propietario.usuario_id:
        return propietario.usuario, None
    User = get_user_model()
    nombre_usuario = propietario.nombre.split()[0].lower()
    usuario = User.objects.filter(username=nombre_usuario).first()
    if usuario is None:
        usuario = User.objects.create_user(
            nombre_usuario, email=propietario.email, password=CLAVE_DEMO
        )
    elif usuario.is_staff:
        # Nunca convertir una cuenta de la administración en usuario de un vecino.
        return None, f'"{nombre_usuario}" es un usuario staff: no se asocia a {propietario.nombre}.'
    elif getattr(usuario, 'propietario', None) is not None:
        return None, f'"{nombre_usuario}" ya pertenece a otro propietario: no se asocia a {propietario.nombre}.'
    propietario.usuario = usuario
    propietario.save(update_fields=['usuario'])
    return usuario, None


def inquilino_demo(unidades):
    """
    Crea el inquilino de ejemplo sin tocar lo existente. Devuelve un aviso si no lo
    crea. Se saltea si "gaston" ya es inquilino, si es staff o propietario, o si la
    unidad ya tiene otro inquilino activo.
    """
    datos = INQUILINO_DEMO
    unidad = next(u for u in unidades if (u.piso, u.depto) == (datos['piso'], datos['depto']))
    User = get_user_model()
    usuario = User.objects.filter(username=datos['username']).first()
    if usuario is not None and usuario.inquilinos.exists():
        return None                                    # ya estaba cargado
    if usuario is not None and (usuario.is_staff or getattr(usuario, 'propietario', None)):
        return f'"{datos["username"]}" ya es staff o propietario: no se crea el inquilino de ejemplo.'
    if unidad.inquilinos.filter(activo=True).exists():
        return f'La unidad {unidad} ya tiene un inquilino activo: no se crea el de ejemplo.'
    if usuario is None:
        usuario = User.objects.create_user(datos['username'], email=datos['email'], password=CLAVE_DEMO)
    Inquilino.objects.create(
        usuario=usuario, unidad=unidad, nombre=datos['nombre'], dni=datos['dni'],
        email=datos['email'], telefono=datos['telefono'],
    )
    return None


class Command(BaseCommand):
    help = 'Carga propietarios, unidades y expensas de ejemplo.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--borrar',
            action='store_true',
            help='Borra todos los datos antes de cargar la demo.',
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options['borrar']:
            CuponPago.objects.all().delete()   # PROTECT: antes que las expensas
            Expensa.objects.all().delete()
            Inquilino.objects.all().delete()   # PROTECT: antes que las unidades
            Unidad.objects.all().delete()
            Propietario.objects.all().delete()
            self.stdout.write('Datos anteriores borrados.')

        propietarios = [
            Propietario.objects.get_or_create(
                dni=dni, defaults={'nombre': nombre, 'email': email}
            )[0]
            for nombre, dni, email in PROPIETARIOS
        ]

        usuarios = []
        for propietario in propietarios:
            usuario, aviso = usuario_demo(propietario)
            if aviso:
                self.stdout.write(self.style.WARNING(aviso))
            elif usuario:
                usuarios.append(usuario.username)

        unidades = [
            obtener_o_crear_unidad(piso, depto, PORCENTAJE, propietarios[titular])
            for piso, depto, titular in UNIDADES
        ]

        aviso = inquilino_demo(unidades)
        if aviso:
            self.stdout.write(self.style.WARNING(aviso))

        hoy = timezone.localdate()
        periodos = periodos_recientes()
        for indice, (mes, anio) in enumerate(periodos):
            gasto_total = GASTO_BASE_EDIFICIO + Decimal(40000 * indice)
            es_mes_actual = indice == len(periodos) - 1
            for numero, unidad in enumerate(unidades):
                if es_mes_actual:
                    pagada = numero % 2 == 0        # la mitad ya pagó
                else:
                    pagada = numero not in (2, 6)   # dos unidades morosas
                monto = (gasto_total * unidad.porcentaje / 100).quantize(Decimal('0.01'))
                fecha_pago = min(date(anio, mes, 10), hoy) if pagada else None
                Expensa.objects.get_or_create(
                    unidad=unidad,
                    mes=mes,
                    anio=anio,
                    defaults={'monto': monto, 'pagada': pagada, 'fecha_pago': fecha_pago},
                )

        total = Unidad.porcentaje_asignado()
        if total != PORCENTAJE_MAXIMO:
            self.stdout.write(self.style.WARNING(
                f'Atención: las unidades suman {total}% (no 100%), '
                'porque había unidades previas. Usá --borrar para una demo exacta.'
            ))

        self.stdout.write(self.style.SUCCESS(
            f'Demo cargada: {Propietario.objects.count()} propietarios, '
            f'{Unidad.objects.count()} unidades, {Expensa.objects.count()} expensas.'
        ))
        self.stdout.write(
            f'Usuarios del portal: {", ".join(usuarios)} e inquilino '
            f'{INQUILINO_DEMO["username"]} (contraseña: {CLAVE_DEMO}).'
        )