from django.contrib import messages
from django.contrib.auth import login
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.views.generic import FormView

from . import servicios
from .forms import RegistroInquilinoForm


class RegistroInquilinoView(FormView):
    """Registro público (sin login): solo funciona con un código de invitación válido."""
    template_name = 'registration/registro.html'
    form_class = RegistroInquilinoForm

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect('inicio')     # ya tiene sesión: a su pantalla según el rol
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        try:
            inquilino = servicios.registrar_inquilino(
                form.cleaned_data['codigo'], form.datos_inquilino()
            )
        except ValidationError as error:
            # Los errores del código van en ese campo; el de usuario en uso viene
            # como {'username': ...} y add_error(None, ...) lo ubica en su campo.
            form.add_error(None if hasattr(error, 'error_dict') else 'codigo', error)
            return self.form_invalid(form)
        login(self.request, inquilino.usuario)
        messages.success(
            self.request,
            f'¡Bienvenido/a, {inquilino.nombre}! Ya podés ver las expensas de la unidad {inquilino.unidad}.',
        )
        return redirect('portal:mi_cuenta')
