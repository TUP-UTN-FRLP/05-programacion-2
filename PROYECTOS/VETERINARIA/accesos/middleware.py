from django.contrib import messages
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
