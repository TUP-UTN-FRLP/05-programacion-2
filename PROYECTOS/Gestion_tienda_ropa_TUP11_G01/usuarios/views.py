"""Vistas de la app usuarios (etapa 8: dashboard)."""
from django.core.exceptions import PermissionDenied
from django.shortcuts import render
from django.utils import timezone

from . import indicadores
from .permisos import ADMINISTRADOR, EMPLEADO

# Grupos (roles) que pueden ver el dashboard.
GRUPOS_DASHBOARD = (ADMINISTRADOR, EMPLEADO)

# Permisos de LECTURA que necesita el dashboard, uno por cada modelo que consulta:
#   ventas.view_venta               -> importes, cantidad de ventas y últimas ventas
#   ventas.view_detalleventa        -> unidades vendidas y productos más vendidos
#   productos.view_producto         -> nombres de los productos
#   productos.view_varianteproducto -> variantes con stock bajo
# Administrador y Empleado tienen los cuatro (usuarios/permisos.py), así que
# los dos ven el dashboard completo. El superusuario tiene todos los permisos.
PERMISOS_DASHBOARD = (
    'ventas.view_venta',
    'ventas.view_detalleventa',
    'productos.view_producto',
    'productos.view_varianteproducto',
)


def puede_ver_dashboard(usuario):
    """Regla de acceso al dashboard.

    - El superusuario entra siempre.
    - Los demás tienen que cumplir LAS DOS condiciones:
        1. pertenecer al grupo Administrador o Empleado, y
        2. tener los cuatro permisos de lectura (PERMISOS_DASHBOARD).
      Un usuario sin esos grupos no entra aunque tenga los cuatro permisos
      asignados a mano.
    """
    if not usuario.is_authenticated:
        return False
    if usuario.is_superuser:
        return True
    tiene_rol = usuario.groups.filter(name__in=GRUPOS_DASHBOARD).exists()
    return tiene_rol and usuario.has_perms(PERMISOS_DASHBOARD)


# El middleware de permisos solo controla productos y ventas, así que esta
# vista se protege acá:
#   - sin sesión: LoginRequiredMiddleware redirige al login antes de llegar acá;
#   - con sesión pero sin rol o sin los permisos: 403 con templates/403.html.
def dashboard(request):
    if not puede_ver_dashboard(request.user):
        raise PermissionDenied('No tenés permiso para ver el resumen.')
    # Se toma la hora UNA sola vez: así "hoy", "este mes" y el top 5 se
    # calculan sobre el mismo instante, aunque el pedido pase la medianoche.
    # La plantilla también usa este valor (fecha del subtítulo y filtros de
    # los enlaces a Ventas), para que todo corresponda al mismo día.
    ahora = timezone.now()
    contexto = {
        'ahora': ahora,
        'ventas_hoy': indicadores.ventas_de_hoy(ahora),
        'ventas_mes': indicadores.ventas_del_mes(ahora),
        'productos_mas_vendidos': indicadores.productos_mas_vendidos(ahora),
        'stock_bajo': indicadores.stock_bajo(),
        'ultimas_ventas': indicadores.ultimas_ventas(),
    }
    return render(request, 'usuarios/dashboard.html', contexto)
