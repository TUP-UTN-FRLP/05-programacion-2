from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render
from django.urls import reverse, reverse_lazy

from socios.forms import UsuarioForm
from socios.models import Socio


def inicio(request):
    return render(request, 'inicio.html', {'titulo': 'Bienvenido'})


@staff_member_required
def gestion(request):
    return render(request, 'gestion.html')


def primera_vez(request):
    return render(request, 'primer_inicio.html')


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


@login_required
def cambiar_usuario(request):
    form = UsuarioForm(request.POST or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Tu usuario se guardó correctamente.')
        return redirect('al_ingresar')
    return render(request, 'cambiar_usuario.html', {'form': form})


@login_required
def mi_cuenta(request):
    return render(request, 'mi_cuenta.html')
