from django.db import transaction

from .models import Notificacion


@transaction.atomic
def enviar_aviso(aviso, socios):
    '''Guarda el aviso y crea una notificación para cada socio.'''
    aviso.save()
    Notificacion.objects.bulk_create(
        Notificacion(aviso=aviso, socio=socio) for socio in socios
    )
