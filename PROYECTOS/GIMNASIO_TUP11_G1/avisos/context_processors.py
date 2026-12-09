from .servicios import resumen_notificaciones


def campanita(request):
    '''Deja las notificaciones del socio disponibles en todas las páginas.'''
    if not request.user.is_authenticated:
        return {}
    # Otro nombre de parámetro, para no mezclarse con las páginas de las tablas
    return resumen_notificaciones(request, 'page_avisos')
