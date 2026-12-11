"""Capa de servicios: reglas de negocio de los turnos.

Las vistas no deciden nada: llaman a estas funciones y muestran el
resultado. Así las reglas se pueden probar con tests sin pasar por la web.

Reglas de negocio:
  1. Horario de atención: el turno empieza y termina entre las 9 y las 20.
  2. Un estilista no atiende dos turnos a la vez (no se superponen).
  3. El estilista tiene que estar activo y realizar el servicio pedido.

(Este archivo se llama servicios.py porque así lo pide la cátedra para la
capa de reglas de negocio. No confundir con la app `servicios`.)
"""
from datetime import time, timedelta

from django.core.exceptions import ValidationError
from django.utils import timezone

from servicios.models import DURACION_MAXIMA

from .models import Turno

HORA_APERTURA = time(9, 0)
HORA_CIERRE = time(20, 0)

# Desde cada estado, a qué estados se puede pasar.
TRANSICIONES = {
    Turno.Estado.PENDIENTE: [Turno.Estado.CONFIRMADO, Turno.Estado.CANCELADO],
    Turno.Estado.CONFIRMADO: [Turno.Estado.COMPLETADO, Turno.Estado.CANCELADO],
    Turno.Estado.COMPLETADO: [],
    Turno.Estado.CANCELADO: [],
}


# ---------- Regla 1: horario de atención ----------

def validar_horario(turno):
    inicio = timezone.localtime(turno.fecha_hora)
    fin = timezone.localtime(turno.fin)
    if inicio.time() < HORA_APERTURA:
        raise ValidationError('La peluquería abre a las 9:00. Elegí un horario posterior.')
    if fin.date() != inicio.date() or fin.time() > HORA_CIERRE:
        raise ValidationError(
            f'El turno terminaría a las {fin:%H:%M} y la peluquería cierra a las 20:00.'
        )


# ---------- Regla 2: el estilista no atiende dos turnos a la vez ----------

def turnos_superpuestos(turno):
    """Turnos activos del mismo estilista que se pisan con `turno`."""
    candidatos = (
        Turno.objects
        .filter(
            estilista=turno.estilista,
            estado__in=Turno.ESTADOS_ACTIVOS,
            fecha_hora__lt=turno.fin,
            fecha_hora__gt=turno.fecha_hora - timedelta(minutes=DURACION_MAXIMA),
        )
        .exclude(pk=turno.pk)
        .select_related('servicio', 'cliente')
    )
    return [otro for otro in candidatos if otro.fin > turno.fecha_hora]


def validar_estilista_disponible(turno):
    superpuestos = turnos_superpuestos(turno)
    if superpuestos:
        otro = superpuestos[0]
        raise ValidationError(
            f'{turno.estilista} ya tiene un turno de '
            f'{timezone.localtime(otro.fecha_hora):%H:%M} a {timezone.localtime(otro.fin):%H:%M}.'
        )


# ---------- Regla 3: el estilista realiza el servicio ----------

def validar_estilista_y_servicio(turno):
    if not turno.estilista.activo:
        raise ValidationError(f'{turno.estilista} no está atendiendo (inactivo).')
    if not turno.servicio.activo:
        raise ValidationError(f'El servicio "{turno.servicio.nombre}" no está disponible.')
    if not turno.estilista.realiza(turno.servicio):
        raise ValidationError(
            f'{turno.estilista} no realiza el servicio "{turno.servicio.nombre}".'
        )


# ---------- Operaciones ----------

def validar_reglas(turno):
    """Aplica las tres reglas de negocio y junta todos los errores en uno solo.

    La usan guardar_turno (formularios del sitio) y el admin, para que
    ningún camino pueda guardar un turno que no cumpla las reglas.
    """
    if not turno.es_activo:
        return  # los turnos completados o cancelados no ocupan la agenda
    errores = []
    for regla in (validar_estilista_y_servicio, validar_horario, validar_estilista_disponible):
        try:
            regla(turno)
        except ValidationError as error:
            errores.extend(error.messages)
    if errores:
        raise ValidationError(errores)


def validar_transicion(turno, estado_actual, nuevo_estado):
    """Controla que el cambio de estado respete el orden y la fecha del turno."""
    if nuevo_estado not in TRANSICIONES[estado_actual]:
        raise ValidationError(
            f'Un turno {Turno.Estado(estado_actual).label.lower()} no puede pasar a '
            f'{Turno.Estado(nuevo_estado).label.lower()}.'
        )
    if nuevo_estado == Turno.Estado.COMPLETADO and turno.fecha_hora > timezone.now():
        raise ValidationError('No se puede completar un turno que todavía no ocurrió.')


def guardar_turno(turno):
    """Valida datos y reglas de negocio; si todo está bien, guarda el turno."""
    turno.full_clean()
    validar_reglas(turno)
    turno.save()
    return turno


def cambiar_estado(turno, nuevo_estado):
    """Avanza el estado respetando el orden: pendiente → confirmado → completado."""
    validar_transicion(turno, turno.estado, nuevo_estado)
    turno.estado = nuevo_estado
    turno.save(update_fields=['estado'])
    return turno


def turnos_del_dia(fecha=None):
    fecha = fecha or timezone.localdate()
    return (
        Turno.objects
        .filter(fecha_hora__date=fecha)
        .select_related('cliente', 'estilista', 'servicio')
    )
