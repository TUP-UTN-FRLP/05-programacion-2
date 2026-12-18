from dataclasses import dataclass, field
from decimal import Decimal
from uuid import uuid4

from django.core import signing
from django.core.exceptions import ValidationError
from django.db.models import Prefetch

from platos.models import OpcionPlato, Plato


FIRMA = 'pedidos.borrador'


def abrir(mesa):
    if mesa.ocupada_desde is None:
        raise ValidationError(f'No se pudo identificar la ocupación de la {mesa}.')
    return {
        'id': uuid4().hex,
        'mesa': mesa.pk,
        'ocupada_desde': mesa.ocupada_desde.isoformat(),
        'lineas': [],
    }


def firmar(borrador):
    return signing.dumps(borrador, salt=FIRMA, compress=True)


def recuperar(token, mesa):
    try:
        borrador = signing.loads(token, salt=FIRMA)
    except signing.BadSignature as error:
        raise ValidationError('Volvé a abrir la carta de la mesa para tomar el pedido.') from error
    comprobar_ocupacion(borrador, mesa)
    return borrador


def comprobar_ocupacion(borrador, mesa):
    if (
        borrador['mesa'] != mesa.pk
        or mesa.ocupada_desde is None
        or borrador['ocupada_desde'] != mesa.ocupada_desde.isoformat()
    ):
        raise ValidationError(f'Cambió el grupo de la {mesa}. Abrí un pedido para la ocupación actual.')


def datos_habituales(variantes):
    if not variantes:
        return {'cantidad': 1}
    for opcion in variantes:
        if opcion.habitual and opcion.activa:
            return {'cantidad': 1, 'variante': opcion.pk}
    return None


def revisar(resumen):
    return [
        [str(linea.precio_unitario), linea.nombre, linea.indicaciones, linea.extras]
        for linea in resumen
    ]


@dataclass
class ResumenLinea:
    datos: dict
    plato: Plato | None
    opciones: list[OpcionPlato] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)

    @property
    def nombre(self):
        return self.plato.nombre if self.plato else self.datos['nombre']

    @property
    def precio_unitario(self):
        if self.errores:
            return None
        return self.plato.precio + sum((opcion.recargo for opcion in self.opciones), Decimal('0.00'))

    @property
    def subtotal(self):
        precio = self.precio_unitario
        return precio * self.datos['cantidad'] if precio is not None else None

    @property
    def indicaciones(self):
        nombres = {opcion.pk: opcion.nombre for opcion in self.opciones}
        indicaciones = []
        seleccionadas = self.datos['opciones']
        incluido = self.plato.acompanamiento_incluido if self.plato else ''
        if incluido and not any(opcion['tipo'] == OpcionPlato.Tipo.GUARNICION for opcion in seleccionadas):
            indicaciones.append(f'Incluye {incluido.lower()}')
        prefijos = {
            OpcionPlato.Tipo.INGREDIENTE: 'Sin ',
            OpcionPlato.Tipo.GUARNICION: 'Guarnición · ',
            OpcionPlato.Tipo.SALSA: 'Salsa · ',
            OpcionPlato.Tipo.VARIANTE: 'Variante · ',
            OpcionPlato.Tipo.CAMBIO_VERDURA: 'Cambiar ',
        }
        for opcion in seleccionadas:
            if opcion['tipo'] in prefijos:
                indicaciones.append(prefijos[opcion['tipo']] + nombres.get(opcion['id'], opcion['nombre']))
        return '\n'.join(indicaciones)

    @property
    def extras(self):
        nombres = {opcion.pk: opcion.nombre for opcion in self.opciones}
        return '\n'.join(
            nombres.get(opcion['id'], opcion['nombre'])
            for opcion in self.datos['opciones'] if opcion['tipo'] == OpcionPlato.Tipo.EXTRA
        )


def resumir(lineas, bloquear=False):
    platos = Plato.objects.filter(pk__in={linea['plato_id'] for linea in lineas})
    opciones = OpcionPlato.objects.all()
    if bloquear:
        platos = platos.order_by('pk').select_for_update()
        opciones = opciones.select_for_update()
    platos = platos.prefetch_related(Prefetch('opciones', queryset=opciones, to_attr='opciones_pedido')).in_bulk()

    resumen = []
    for linea in lineas:
        plato = platos.get(linea['plato_id'])
        detalle = ResumenLinea(linea, plato)
        resumen.append(detalle)
        if not plato or not plato.activo or plato.precio is None:
            detalle.errores.append(f'Ya no está disponible: {detalle.nombre}.')
            continue

        opciones_plato = {opcion.pk: opcion for opcion in plato.opciones_pedido}
        tipos_unicos = {
            OpcionPlato.Tipo.VARIANTE, OpcionPlato.Tipo.GUARNICION,
            OpcionPlato.Tipo.SALSA, OpcionPlato.Tipo.CAMBIO_VERDURA,
        }
        ids_vistos = set()
        tipos_vistos = set()
        for elegida in linea['opciones']:
            opcion = opciones_plato.get(elegida['id'])
            if not opcion or not opcion.activa or opcion.recargo is None or opcion.tipo != elegida['tipo']:
                detalle.errores.append(f'Ya no está disponible la opción {elegida["nombre"]} para {plato.nombre}.')
                continue
            if opcion.pk in ids_vistos or (opcion.tipo in tipos_unicos and opcion.tipo in tipos_vistos):
                detalle.errores.append(f'Revisá las opciones repetidas de {plato.nombre}.')
                continue
            detalle.opciones.append(opcion)
            ids_vistos.add(opcion.pk)
            tipos_vistos.add(opcion.tipo)
        if any(opcion.tipo == OpcionPlato.Tipo.VARIANTE for opcion in opciones_plato.values()) and not any(
            opcion.tipo == OpcionPlato.Tipo.VARIANTE for opcion in detalle.opciones
        ):
            detalle.errores.append(f'Elegí una variante disponible para {plato.nombre}.')

    return resumen
