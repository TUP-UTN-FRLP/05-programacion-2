from canchas.models import Reserva


def reservas_pendientes(request):
    """Expone el contador únicamente a las plantillas del personal staff."""
    if request.user.is_authenticated and request.user.is_staff:
        return {
            'cantidad_reservas_pendientes': Reserva.objects.filter(
                estado=Reserva.Estado.PENDIENTE
            ).count()
        }
    return {'cantidad_reservas_pendientes': 0}
