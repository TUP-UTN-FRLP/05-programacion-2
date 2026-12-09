from django.db import transaction

from gimnasio.paginacion import paginar
from .models import Notificacion


@transaction.atomic
def enviar_aviso(aviso, socios):
    '''Guarda el aviso y crea una notificación para cada socio.'''
    aviso.save()
    Notificacion.objects.bulk_create(
        Notificacion(aviso=aviso, socio=socio) for socio in socios
    )


def resumen_notificaciones(request, parametro='page'):
    '''Notificaciones del socio, de a 4, y cuántas no leyó.'''
    todas = Notificacion.objects.filter(
        socio__usuario=request.user, oculta=False
    ).select_related('aviso')
    ultima = todas.first()
    return {
        'notificaciones': paginar(request, todas, 4, parametro),
        'sin_leer': todas.filter(leida=False).count(),
        'ultima_notificacion': ultima.pk if ultima else 0,
        'ultimo_titulo': ultima.aviso.titulo if ultima else '',
    }
