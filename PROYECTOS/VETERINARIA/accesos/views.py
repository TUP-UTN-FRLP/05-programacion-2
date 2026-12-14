from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.db import IntegrityError
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import FormView

from .forms import RegistroForm, bootstrapear
from .models import PerfilSeguridad


class RegistroView(FormView):
    template_name = 'registration/registro.html'
    form_class = RegistroForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect(settings.LOGIN_REDIRECT_URL)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            user = form.save()
        except IntegrityError:
            # Dos registros simultáneos con el mismo DNI/CUIT: gana el primero.
            form.add_error(None, 'No pudimos crear la cuenta. Probá de nuevo.')
            return self.form_invalid(form)
        login(self.request, user)
        messages.success(self.request, 'Tu cuenta fue creada. ¡Bienvenido/a!')
        return redirect(settings.LOGIN_REDIRECT_URL)


class CambiarClaveView(SuccessMessageMixin, PasswordChangeView):
    template_name = 'accesos/cambiar_clave.html'
    # Se queda en la misma pantalla y muestra el mensaje (el home aún no existe).
    success_url = reverse_lazy('accesos:password_change')
    success_message = 'Tu contraseña fue actualizada.'

    def get_form(self, form_class=None):
        return bootstrapear(super().get_form(form_class), {
            'old_password': 'bi-key',
            'new_password1': 'bi-lock',
            'new_password2': 'bi-shield-lock',
        })

    def form_valid(self, form):
        respuesta = super().form_valid(form)
        # Ya eligió una clave propia: no es la inicial ni está vencida.
        PerfilSeguridad.objects.filter(user=self.request.user).update(debe_cambiar_clave=False)
        return respuesta
