'''Reglas de negocio que siguen las inscripciones'''
from django.core.exceptions import ValidationError
from django.utils import timezone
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
