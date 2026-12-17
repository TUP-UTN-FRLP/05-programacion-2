from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm

from duenios.validators import validar_dni

from .models import PerfilSeguridad


def bootstrapear(form, iconos=None):
    """Agrega las clases de Bootstrap a los campos de un form.

    `iconos` es un dict {campo: clase de Bootstrap Icons} para el ícono que
    se dibuja a la izquierda del campo (ver accesos/_campo.html).
    """
    for nombre, campo in form.fields.items():
        campo.widget.attrs.setdefault('class', 'form-control')
        if iconos and nombre in iconos:
            campo.icono = iconos[nombre]
    return form


class LoginDNIForm(AuthenticationForm):
    """Login con DNI y contraseña.

    Las cuentas de clientes usan el DNI como nombre de usuario. Una cuenta con otro
    nombre de usuario entra con el DNI de la ficha a la que está vinculada.
    """

    error_messages = {
        **AuthenticationForm.error_messages,
        # Mismo mensaje para DNI inexistente y clave incorrecta: no se revela
        # cuál de los dos falló.
        'invalid_login': 'DNI o contraseña incorrectos.',
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        campo = self.fields['username']
        campo.label = 'DNI'
        campo.validators.append(validar_dni)
        campo.widget.attrs.update({
            'inputmode': 'numeric',
            'maxlength': 8,
            'placeholder': '12345678',
        })
        campo.help_text = '7 u 8 dígitos, sin puntos.'
        bootstrapear(self, {'username': 'bi-person-vcard', 'password': 'bi-lock'})

    def clean_username(self):
        dni = self.cleaned_data['username'].strip()
        User = get_user_model()
        if not User.objects.filter(username=dni).exists():
            # Cuenta con otro nombre de usuario, vinculada a la ficha de ese DNI.
            usuario = User.objects.filter(persona_fisica__dni=dni).first()
            if usuario:
                return usuario.username
        return dni

    def clean(self):
        try:
            cleaned_data = super().clean()
        except forms.ValidationError:
            self._sumar_intento_fallido()
            raise
        self._reiniciar_intentos()
        return cleaned_data

    def _sumar_intento_fallido(self):
        """Suma un intento fallido si el DNI existe (si no existe, no hay a quién)."""
        user = self._buscar_usuario()
        if user is None:
            return
        # Si no tenía perfil, no es una cuenta con clave temporal: no se le exige cambiarla.
        perfil, _ = PerfilSeguridad.objects.get_or_create(
            user=user, defaults={'debe_cambiar_clave': False},
        )
        perfil.intentos_fallidos += 1
        perfil.save(update_fields=['intentos_fallidos'])

    def _reiniciar_intentos(self):
        if self.user_cache is None:
            return
        PerfilSeguridad.objects.filter(user=self.user_cache).update(intentos_fallidos=0)

    def _buscar_usuario(self):
        dni = self.cleaned_data.get('username')
        if not dni:
            return None
        return get_user_model().objects.filter(username=dni).first()
