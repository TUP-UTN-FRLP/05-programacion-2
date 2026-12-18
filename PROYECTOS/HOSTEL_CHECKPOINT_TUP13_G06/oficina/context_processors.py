"""Datos de oficina disponibles en todos los templates."""
from . import servicios
from .models import Empleado


def empleado_actual(request):
    """El empleado del usuario con sesión, o None. Sin usuario con sesión no consulta nada."""
    usuario = getattr(request, "user", None)
    if usuario is None or not usuario.is_authenticated:
        return {"empleado_actual": None}
    return {"empleado_actual": Empleado.objects.filter(usuario=usuario).first()}


def actividades(request):
    """Pasa las funciones (no el resultado): la consulta solo se hace si el template las usa."""
    return {
        "proximas_actividades": servicios.proximas_actividades,
        "promociones_vigentes": servicios.promociones_vigentes,
        "portada_de_hoy": servicios.portada_de_hoy,
        "fechas_especiales": servicios.fechas_especiales,
    }
