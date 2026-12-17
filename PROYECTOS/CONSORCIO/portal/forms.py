from django.contrib.auth.forms import PasswordChangeForm

from consorcio.formularios import ChecklistContrasenaMixin, EstiloBootstrapMixin
from consorcio.permisos import inquilino_de, propietario_de


class CambioContrasenaForm(ChecklistContrasenaMixin, EstiloBootstrapMixin, PasswordChangeForm):
    """
    El PasswordChangeForm de Django (pide la actual y valida la nueva con
    AUTH_PASSWORD_VALIDATORS) con el estilo del sitio, el ojito y el checklist.
    """
    campo_checklist = 'new_password1'
    campo_confirmacion = 'new_password2'
    campos_datos_usuario = ()      # el usuario y el email no son campos: ya se conocen

    error_messages = {
        **PasswordChangeForm.error_messages,
        'password_incorrect': 'La contraseña actual no es correcta.',
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].label = 'Contraseña actual'
        self.fields['new_password1'].label = 'Contraseña nueva'
        self.fields['new_password2'].label = 'Repetí la contraseña nueva'

    def datos_usuario_conocidos(self):
        persona = propietario_de(self.user) or inquilino_de(self.user)
        return [self.user.username, self.user.email, persona.nombre if persona else '']
