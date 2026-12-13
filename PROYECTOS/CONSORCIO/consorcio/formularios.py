from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .permisos import es_usuario_portal


class EstiloBootstrapMixin:
    """Aplica las clases de Bootstrap a todos los campos del formulario."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            widget = campo.widget
            if isinstance(widget, forms.CheckboxInput):
                clase = 'form-check-input'
            elif isinstance(widget, forms.Select):
                clase = 'form-select'
            else:
                clase = 'form-control'
            widget.attrs['class'] = clase


class FormularioLogin(EstiloBootstrapMixin, AuthenticationForm):
    """
    El login de Django con el estilo del sitio y una regla más: solo entran usuarios
    staff, propietarios e inquilinos activos. Un usuario sin rol no llega a iniciar sesión.
    """

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)  # rechaza usuarios inactivos
        if not user.is_staff and not es_usuario_portal(user):
            raise forms.ValidationError(
                'Tu usuario no tiene acceso al sistema. Consultá con la administración.',
                code='sin_acceso',
            )
