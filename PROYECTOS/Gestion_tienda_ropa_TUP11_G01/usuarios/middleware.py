"""Middleware de permisos por rol (etapa 7).

Revisa CADA pedido a una vista de productos o ventas y comprueba que el usuario
tenga los permisos que esa vista exige (usuarios/permisos.py). Si no los tiene,
responde 403 "Prohibido" con la plantilla templates/403.html.

Como el control está acá y no en la plantilla, no alcanza con ocultar un botón:
aunque alguien escriba la URL a mano o envíe un POST, la vista no se ejecuta.
"""
from django.core.exceptions import PermissionDenied

from .permisos import APPS_CONTROLADAS, PERMISOS_POR_VISTA


def es_vista_controlada(request, view_func):
    """Indica si el pedido va a una vista de productos o ventas.

    Se usan DOS criterios y alcanza con que se cumpla uno:

    1. Dónde está escrita la vista: su módulo empieza con 'productos' o
       'ventas' (por ejemplo productos.views).
    2. Qué dirección se pidió: la ruta empieza con 'productos/' o 'ventas/'
       (los prefijos de config/urls.py). Así una ruta futura bajo /productos/
       o /ventas/ queda protegida aunque su vista venga de otro módulo, por
       ejemplo una vista genérica de Django como TemplateView.

    Login, logout y el Django Admin no cumplen ninguno de los dos: quedan afuera.
    """
    modulo = getattr(view_func, '__module__', None) or ''
    if modulo.split('.')[0] in APPS_CONTROLADAS:
        return True

    # route es el patrón completo que coincidió, por ejemplo
    # 'productos/editar/<int:id>/'. Se quita un '^' inicial por si la ruta
    # se definió con re_path (expresión regular).
    ruta = (request.resolver_match.route or '').lstrip('^')
    return ruta.split('/', 1)[0] in APPS_CONTROLADAS


class PermisosPorRolMiddleware:

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        """Django lo llama justo antes de ejecutar la vista elegida por la URL.

        Devolver None significa "seguir normalmente"; lanzar PermissionDenied
        hace que Django responda 403 con templates/403.html.
        """
        # Solo controlamos productos y ventas (ver es_vista_controlada).
        # Login, logout y el Django Admin quedan afuera (el Admin tiene su
        # propio control).
        if not es_vista_controlada(request, view_func):
            return None

        # Sin sesión: de eso ya se ocupa LoginRequiredMiddleware (redirige al
        # login), que corre antes que este middleware.
        if not request.user.is_authenticated:
            return None

        # El superusuario tiene acceso completo.
        if request.user.is_superuser:
            return None

        nombre_ruta = request.resolver_match.url_name
        permisos = PERMISOS_POR_VISTA.get(nombre_ruta)

        # Vista sin permisos definidos: se bloquea (para no dejarla abierta).
        if permisos is None:
            raise PermissionDenied('Esta sección no tiene permisos configurados.')

        # has_perms() junta los permisos del usuario y los de sus grupos.
        if not request.user.has_perms(permisos):
            raise PermissionDenied('No tenés permiso para realizar esta acción.')

        return None
