from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render
from django.urls import reverse_lazy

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
    return redirect('inicio')


class CambiarClave(SuccessMessageMixin, PasswordChangeView):
    template_name = 'cambiar_clave.html'
    success_url = reverse_lazy('inicio')
    success_message = 'Tu contraseña se cambió correctamente.'

    def form_valid(self, form):
        Socio.objects.filter(usuario=self.request.user).update(
            clave_cambiada=True
        )
        return super().form_valid(form)
