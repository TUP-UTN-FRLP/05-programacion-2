from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy

from .forms import bootstrapear
from .models import PerfilSeguridad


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
