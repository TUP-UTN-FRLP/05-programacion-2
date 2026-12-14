'''Reglas de negocio que siguen las inscripciones'''
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.db import transaction

from avisos.models import Aviso, Tipo
from avisos.servicios import enviar_aviso
from socios.models import Socio
from .models import Inscripcion


def inscribir_socio(socio, clase, fecha_inscripcion=None):
    '''Anota al socio en la clase, si cumple con las reglas de negocio.'''
    if fecha_inscripcion is None:
        fecha_inscripcion = timezone.localdate()

    if Inscripcion.objects.filter(socio=socio, clase=clase).exists():
        raise ValidationError(
            f'El socio {socio.nombre} ya está inscripto en esta clase.'
            )

    if clase.inscripciones.count() >= clase.cupo_maximo:
        raise ValidationError(
            f'La clase {clase.actividad} no tiene cupos disponibles.'
            )

    inscripcion = Inscripcion(
                socio=socio,
                clase=clase,
                fecha_inscripcion=fecha_inscripcion
        )
    inscripcion.full_clean()
    inscripcion.save()
    return inscripcion


def dar_baja_inscripcion(inscripcion):
    '''Elimina la inscripción de un socio a una clase.'''
    inscripcion.delete()


@transaction.atomic
def dar_baja_todos_clase(clase, motivo=''):
    '''Elimina todas las inscripciones de una clase y avisa a los socios.

    Devuelve la cantidad de inscripciones dadas de baja.'''
    cantidad = clase.inscripciones.count()
    if cantidad == 0:
        raise ValidationError(
            f'La clase {clase.actividad} no tiene socios inscriptos.'
        )
    cuando = f'{clase.get_dias_display()} {clase.horario:%H:%M}'.strip()
    mensaje = f'Se canceló tu clase de {clase.actividad} ({cuando}).'
    if motivo:
        mensaje += f' Motivo: {motivo}'
    aviso = Aviso(
        tipo=Tipo.CANCELACION,
        titulo=f'Clase cancelada: {clase.actividad}',
        mensaje=mensaje,
    )
    enviar_aviso(aviso, Socio.objects.filter(inscripciones__clase=clase))
    clase.inscripciones.all().delete()
    return cantidad


@transaction.atomic
def cancelar_clase(clase, motivo=''):
    '''Avisa a los inscriptos (si hay), borra sus inscripciones y la clase.

    Devuelve la cantidad de socios avisados.'''
    cantidad = clase.inscriptos
    if cantidad:
        dar_baja_todos_clase(clase, motivo)
    clase.delete()
    return cantidad
