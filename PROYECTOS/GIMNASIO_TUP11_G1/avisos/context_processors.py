from .models import Notificacion


def campanita(request):
    '''Deja las notificaciones del socio disponibles en todas las páginas.'''
    if not request.user.is_authenticated:
        return {}
    notificaciones = Notificacion.objects.filter(
        socio__usuario=request.user
    ).select_related('aviso')
    return {
        'notificaciones': notificaciones[:10],
        'sin_leer': notificaciones.filter(leida=False).count(),
    }
