"""Datos para el menú del personal: pedidos y opiniones que esperan respuesta."""
from .servicios import opiniones_sin_revisar, pedidos_sin_responder


def pedidos_nuevos(request):
    """Cantidad de pedidos y de opiniones sin revisar; solo se calcula con login (el visitante no ve ese menú)."""
    if not request.user.is_authenticated:
        return {}
    return {
        "pedidos_nuevos": pedidos_sin_responder().count(),
        "opiniones_nuevas": opiniones_sin_revisar().count(),
    }
