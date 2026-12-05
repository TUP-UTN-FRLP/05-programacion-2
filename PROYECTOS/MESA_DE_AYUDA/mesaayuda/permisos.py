"""Decoradores de acceso para las vistas.

Cada cuenta que ingresa tiene un perfil de Mesa de ayuda (``request.user.usuario``).
Estos decoradores lo dejan disponible como ``request.perfil``.
"""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render


def perfil_requerido(vista):
    """Exige haber ingresado y tener perfil (Usuario) en la Mesa de ayuda."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        perfil = getattr(request.user, "usuario", None)
        if perfil is None:
            # Por ejemplo, un superusuario creado con createsuperuser.
            return render(request, "sin_perfil.html", status=403)
        request.perfil = perfil
        return vista(request, *args, **kwargs)

    return envoltura


def solo_internos(vista):
    """Exige que el perfil sea de un usuario interno (soporte)."""

    @perfil_requerido
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.perfil.es_interno:
            messages.error(request, "Esa sección es solo para el personal de soporte.")
            return redirect("inicio")
        return vista(request, *args, **kwargs)

    return envoltura
