"""
Decoradores y Mixins de control de acceso basados en la jerarquía de 3 niveles.

Garantiza en el servidor (Backend-First) que cada vista solo pueda ser ejecutada
por el nivel de usuario autorizado.
"""

from functools import wraps
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.shortcuts import redirect
from .models import CustomUser


def requiere_usuario_autenticado(vista_func):
    """Decorador que verifica sesión activa; redirige al acceso común si no inició sesión."""
    @wraps(vista_func)
    def _envoltura(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(
                request,
                'Debe iniciar sesión para acceder a esta sección del espacio de coworking.'
            )
            return redirect('usuarios:acceso_usuario')
        return vista_func(request, *args, **kwargs)
    return _envoltura


def requiere_nivel_administrador(vista_func):
    """
    Decorador que restringe el acceso exclusivamente a usuarios de
    Nivel 2 (Administrador) y Nivel 3 (Superadministrador).
    """
    @wraps(vista_func)
    def _envoltura(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(
                request,
                'Para ingresar al Espacio de trabajo administrativo debe autenticarse con credenciales de Staff.'
            )
            return redirect('usuarios:acceso_admin')

        if not request.user.tiene_acceso_administrativo:
            messages.error(
                request,
                'Acceso denegado: Su cuenta de Usuario no posee permisos '
                'de administración.'
            )
            return redirect('usuarios:panel_usuario')

        return vista_func(request, *args, **kwargs)
    return _envoltura


def requiere_nivel_superadministrador(vista_func):
    """
    Decorador que restringe el acceso exclusivamente a usuarios de
    Nivel 3 (Superadministrador).
    """
    @wraps(vista_func)
    def _envoltura(request, *args, **kwargs):
        if not request.user.is_authenticated:
            messages.warning(
                request,
                'Debe autenticarse como Superadministrador para realizar esta acción.'
            )
            return redirect('usuarios:acceso_admin')

        if not request.user.es_superadministrador:
            messages.error(
                request,
                'Restricción estricta de jerarquía: Esta operación requiere permisos de '
                'Superadministrador.'
            )
            if request.user.es_administrador:
                return redirect('peticiones:dashboard_admin')
            return redirect('usuarios:panel_usuario')

        return vista_func(request, *args, **kwargs)
    return _envoltura


class NivelAdministradorRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """
    Mixin para Vistas Basadas en Clases (CBV) que exige Nivel 2 (Administrador)
    o Nivel 3 (Superadministrador).
    """

    login_url = 'usuarios:acceso_admin'

    def test_func(self):
        return (
            self.request.user.is_authenticated
            and self.request.user.tiene_acceso_administrativo
        )

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            messages.error(
                self.request,
                'No posee permisos administrativos para ver este Espacio de trabajo.'
            )
            return redirect('usuarios:panel_usuario')
        messages.warning(
            self.request,
            'Inicie sesión mediante el formulario de administradores.'
        )
        return redirect('usuarios:acceso_admin')


class NivelSuperadministradorRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """
    Mixin para Vistas Basadas en Clases (CBV) que exige estrictamente
    Nivel 3 (Superadministrador).
    """

    login_url = 'usuarios:acceso_admin'

    def test_func(self):
        return (
            self.request.user.is_authenticated
            and self.request.user.es_superadministrador
        )

    def handle_no_permission(self):
        messages.error(
            self.request,
            'Restricción estricta: Solo un Superadministrador puede ejecutar esta acción.'
        )
        if self.request.user.is_authenticated and self.request.user.es_administrador:
            return redirect('peticiones:dashboard_admin')
        return redirect('usuarios:acceso_admin')
