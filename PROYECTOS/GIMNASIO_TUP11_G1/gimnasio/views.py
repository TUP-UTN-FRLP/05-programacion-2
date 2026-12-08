from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy

from socios.forms import UsuarioForm
from socios.models import Socio
from .navegador import nombre_navegador
from .permisos import cuenta_activada, staff_requerido


def inicio(request):
    return render(request, 'inicio.html', {'titulo': 'Bienvenido'})


@staff_requerido
def gestion(request):
    return render(request, 'gestion.html')


def primera_vez(request):
    return render(request, 'primer_inicio.html')


class Ingresar(LoginView):
    template_name = 'login.html'
    # Si ya inició sesión y vuelve atrás, no le muestra el formulario
    redirect_authenticated_user = True

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        self.request.session['navegador'] = nombre_navegador(self.request)
        return respuesta


def formulario_vencido(request, reason=''):
    '''Reemplaza el error 403 de Django cuando el formulario quedó viejo.'''
    messages.error(request, 'La página estaba vencida. Probá de nuevo.')
    return redirect('al_ingresar')


@login_required
def al_ingresar(request):
    if request.user.is_staff:
        return redirect('gestion')
    sin_cambiar = Socio.objects.filter(
        usuario=request.user, clave_cambiada=False
    )
    if sin_cambiar.exists():
        return redirect('cambiar_clave')
    return redirect('clases_disponibles')


class CambiarClave(SuccessMessageMixin, PasswordChangeView):
    template_name = 'cambiar_clave.html'
    success_url = reverse_lazy('al_ingresar')
    success_message = 'Tu contraseña se cambió correctamente.'

    def form_valid(self, form):
        primera_vez = Socio.objects.filter(
            usuario=self.request.user, clave_cambiada=False
        ).update(clave_cambiada=True)
        if primera_vez:
            self.success_url = reverse('cambiar_usuario')
        return super().form_valid(form)


@cuenta_activada
def cambiar_usuario(request):
    form = UsuarioForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Tu usuario se guardó correctamente.')
        return redirect('al_ingresar')
    return render(request, 'cambiar_usuario.html', {'form': form})


@cuenta_activada
def mi_cuenta(request):
    return render(request, 'mi_cuenta.html')
