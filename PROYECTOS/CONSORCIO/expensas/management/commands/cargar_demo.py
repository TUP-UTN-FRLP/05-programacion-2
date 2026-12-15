from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from expensas import servicios
from expensas.models import CuponPago, Expensa, Gasto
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

# Gastos del edificio de un mes (categoría, descripción, monto). Suman 800.000; cada
# mes siguiente suben luz y sueldos (+40.000 en total): 800.000, 840.000, 880.000.
# Luz y gas tienen centavos a propósito: al 12,50% el reparto necesita redondear.
GASTOS_BASE = [
    ('agua', '', Decimal('62000')),
    ('luz', '', Decimal('48537.45')),
    ('gas', '', Decimal('34962.55')),
    ('limpieza', 'Productos y empresa de limpieza', Decimal('120000')),
    ('ascensor', 'Abono de mantenimiento', Decimal('55000')),
    ('seguro', 'Seguro integral del edificio', Decimal('42000')),
    ('sueldos', 'Encargado y suplente', Decimal('310000')),
    ('administracion', '', Decimal('85000')),
    ('mantenimiento', 'Matafuegos y bombas de agua', Decimal('30000')),
]
AUMENTO_MENSUAL = {'luz': Decimal('15000'), 'sueldos': Decimal('25000')}
# Un "Otros" distinto por mes (del más viejo al actual), siempre de $12.500.
OTROS_POR_MES = ['Reparación del portón', 'Desinfección y control de plagas', 'Cambio de luminarias del hall']
MONTO_OTROS = Decimal('12500')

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
    elif not usuario.is_active:
        # Caso: se lo había dado de baja (usuario desactivado) y --borrar se llevó su
        # Inquilino. Como acá se vuelve a crear, el usuario se reactiva. (Sin --borrar
        # no se llega acá: si ya tiene un Inquilino, aunque sea dado de baja, se sale antes.)
        usuario.is_active = True
        usuario.save(update_fields=['is_active'])
    Inquilino.objects.create(
        usuario=usuario, unidad=unidad, nombre=datos['nombre'], dni=datos['dni'],
        email=datos['email'], telefono=datos['telefono'],
    )
    return None


def gastos_del_mes(indice):
    """Los gastos del período número `indice` (0 = el más viejo)."""
    gastos = [
        (categoria, descripcion, monto + AUMENTO_MENSUAL.get(categoria, 0) * indice)
        for categoria, descripcion, monto in GASTOS_BASE
    ]
    gastos.append(('otros', OTROS_POR_MES[indice % len(OTROS_POR_MES)], MONTO_OTROS))
    return gastos


def pago_de_la_demo(numero, es_mes_actual):
    """Las mismas pagadas e impagas de siempre (numero = posición de la unidad en UNIDADES)."""
    if es_mes_actual:
        return numero % 2 == 0           # la mitad ya pagó
    return numero not in (2, 6)          # dos unidades morosas


def cargar_periodo(indice, mes, anio, unidades, es_mes_actual):
    """
    Carga los gastos del período (si no tiene) y genera las expensas que falten con
    el servicio de siempre. Devuelve cuántas expensas creó. Idempotente: si ya
    tiene gastos no se agregan (así no falla si el período ya está emitido), y a las
    expensas que ya existían no se les cambia el pago.
    """
    if not Gasto.objects.filter(mes=mes, anio=anio).exists():
        for categoria, descripcion, monto in gastos_del_mes(indice):
            servicios.guardar_gasto(
                Gasto(mes=mes, anio=anio, categoria=categoria, descripcion=descripcion, monto=monto)
            )
    resultado = servicios.generar_expensas_del_mes(mes, anio)

    numero_de = {unidad.pk: numero for numero, unidad in enumerate(unidades)}
    hoy = timezone.localdate()
    for expensa in resultado.creadas:           # solo las nuevas: las viejas no se tocan
        numero = numero_de.get(expensa.unidad_id)
        if numero is not None and pago_de_la_demo(numero, es_mes_actual):
            expensa.pagada = True
            expensa.fecha_pago = min(date(anio, mes, 10), hoy)
            expensa.save(update_fields=['pagada', 'fecha_pago'])
    return len(resultado.creadas)


class Command(BaseCommand):
    help = 'Carga propietarios, unidades, gastos y expensas (con su detalle) de ejemplo.'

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
            Expensa.objects.all().delete()     # y con ellas su detalle (ItemExpensa, CASCADE)
            Gasto.objects.all().delete()       # todos, de cualquier período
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

        periodos = periodos_recientes()
        for indice, (mes, anio) in enumerate(periodos):
            sin_detalle = Expensa.objects.filter(mes=mes, anio=anio, items__isnull=True).count()
            if sin_detalle:
                # Expensas viejas (de antes de los gastos): no se tocan ni se mezclan.
                self.stdout.write(self.style.WARNING(
                    f'{mes:02d}/{anio}: hay {sin_detalle} expensas sin detalle de gastos (cargadas '
                    'antes). No se modificaron. Para ver la demo con detalle, usá --borrar.'
                ))
                continue
            cargar_periodo(indice, mes, anio, unidades, es_mes_actual=indice == len(periodos) - 1)

        total = Unidad.porcentaje_asignado()
        if total != PORCENTAJE_MAXIMO:
            self.stdout.write(self.style.WARNING(
                f'Atención: las unidades suman {total}% (no 100%), '
                'porque había unidades previas. Usá --borrar para una demo exacta.'
            ))

        self.stdout.write(self.style.SUCCESS(
            f'Demo cargada: {Propietario.objects.count()} propietarios, '
            f'{Unidad.objects.count()} unidades, {Gasto.objects.count()} gastos, '
            f'{Expensa.objects.count()} expensas.'
        ))
        self.stdout.write(
            f'Usuarios del portal: {", ".join(usuarios)} e inquilino '
            f'{INQUILINO_DEMO["username"]} (contraseña: {CLAVE_DEMO}).'
        )