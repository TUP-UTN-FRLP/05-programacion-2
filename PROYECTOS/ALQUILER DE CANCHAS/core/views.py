from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from usuarios.models import Usuario


def destino_seguro(request, destino_predeterminado):
    """Conserva el circuito de reserva sin aceptar redirecciones externas."""
    destino = request.POST.get('next') or request.GET.get('next')
    if destino and url_has_allowed_host_and_scheme(
        url=destino, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return destino
    return destino_predeterminado


def inicio(request):
    return render(request, 'core/inicio.html')


def conocenos(request):
    return render(request, 'core/conocenos.html')


def ingresar(request):
    if request.user.is_authenticated:
        return redirect(destino_seguro(request, 'reservas:agenda' if request.user.is_staff else 'reservas:mias'))

    if request.method == 'POST':
        email = request.POST.get('email', '').strip().lower()
        password = request.POST.get('password', '')
        usuario = authenticate(request, email=email, password=password)
        if usuario is not None:
            login(request, usuario)
            return redirect(destino_seguro(request, 'reservas:agenda' if usuario.is_staff else 'reservas:disponibilidad'))

        cuenta_inhabilitada = Usuario.objects.filter(
            email__iexact=email,
            is_active=False,
        ).first()
        if cuenta_inhabilitada and cuenta_inhabilitada.check_password(password):
            messages.error(
                request,
                'Tu cuenta está inhabilitada. Contactate con soporte para solicitar asistencia.',
            )
        else:
            messages.error(request, 'Correo electrónico o contraseña incorrectos.')

    return render(request, 'core/ingresar.html', {'next': request.GET.get('next', '')})


def cerrar_sesion(request):
    logout(request)
    return redirect('inicio')
