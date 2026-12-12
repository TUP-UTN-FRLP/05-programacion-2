'''Controla quién puede entrar a cada página.'''
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from socios.models import Socio


def staff_requerido(vista):
    '''Sin sesión va a Ingresar; si no es del staff, error 403.'''
    @wraps(vista)
    @login_required
    def revisar(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return vista(request, *args, **kwargs)
    return revisar


def permiso_requerido(permiso):
    '''Sin sesión va a Ingresar; si su grupo no tiene el permiso, error 403.

    Ejemplo: @permiso_requerido('socios.add_socio')'''
    def decorador(vista):
        @wraps(vista)
        @login_required
        def revisar(request, *args, **kwargs):
            if not request.user.has_perm(permiso):
                raise PermissionDenied
            return vista(request, *args, **kwargs)
        return revisar
    return decorador


def cuenta_activada(vista):
    '''Exige iniciar sesión y haber cambiado la contraseña inicial.'''
    @wraps(vista)
    @login_required
    def revisar(request, *args, **kwargs):
        request.socio = Socio.objects.filter(usuario=request.user).first()
        if request.socio and not request.socio.clave_cambiada:
            return redirect('cambiar_clave')
        return vista(request, *args, **kwargs)
    return revisar


def socio_requerido(vista):
    '''Además de la cuenta activada, exige tener ficha de socio.'''
    @wraps(vista)
    @cuenta_activada
    def revisar(request, *args, **kwargs):
        if request.socio is None:
            messages.error(request, 'Esa página es solo para socios.')
            return redirect('inicio')
        return vista(request, *args, **kwargs)
    return revisar


def puede_manejar(user, clase):
    '''El staff maneja todas las clases; el entrenador, solo las suyas.'''
    return (
        user.has_perm('clases.elegir_entrenador')
        or clase.entrenador_id == user.pk
    )
