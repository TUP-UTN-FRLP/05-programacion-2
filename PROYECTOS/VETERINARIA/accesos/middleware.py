from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import Resolver404, resolve

from .models import PerfilSeguridad


class CambioDeClaveObligatorioMiddleware:
    """Quien entra con una clave temporal tiene que cambiarla antes de seguir.

    Aplica a usuarios cuyo PerfilSeguridad tiene `debe_cambiar_clave=True`
    (las cuentas creadas por el personal). Solo se puede cambiar la clave o
    cerrar sesión; todo lo demás redirige a cambiar la clave.
    """

    PERMITIDAS = {'accesos:password_change', 'accesos:logout'}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and self._debe_cambiar(request.user) and not self._permitida(request):
            messages.warning(request, 'Por seguridad, elegí una contraseña nueva antes de continuar.')
            return redirect('accesos:password_change')
        return self.get_response(request)

    @staticmethod
    def _debe_cambiar(user):
        return PerfilSeguridad.objects.filter(user=user, debe_cambiar_clave=True).exists()

    def _permitida(self, request):
        try:
            return resolve(request.path_info).view_name in self.PERMITIDAS
        except Resolver404:
            return False


class SoloPersonalMiddleware:
    """Las pantallas de gestión son solo para el personal (is_staff).

    Se controla por app (el namespace de la URL): una vista nueva queda protegida sola.
    """

    APPS = {'duenios', 'mascotas', 'consultas', 'veterinarios'}

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if request.resolver_match.app_name not in self.APPS or request.user.is_staff:
            return None
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        raise PermissionDenied
