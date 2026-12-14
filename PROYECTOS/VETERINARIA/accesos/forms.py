from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.db import transaction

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


class RegistroForm(forms.Form):
    """Alta de cuenta (usuario de Django) con DNI y contraseña.

    El nombre de usuario es el DNI. No crea ni vincula ninguna PersonaFisica:
    esa relación (PersonaFisica.user) se carga aparte, desde el admin.
    La clave la elige la persona, así que no hay clave inicial que cambiar
    (debe_cambiar_clave queda en False).
    """

    dni = forms.CharField(
        label='DNI',
        max_length=8,
        validators=[validar_dni],
        help_text='7 u 8 dígitos, sin puntos. Es tu usuario para entrar.',
        widget=forms.TextInput(attrs={'inputmode': 'numeric', 'maxlength': 8}),
    )
    nombre = forms.CharField(max_length=150)
    apellido = forms.CharField(max_length=150)
    password1 = forms.CharField(
        label='Contraseña',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
        help_text=password_validation.password_validators_help_text_html(),
    )
    password2 = forms.CharField(
        label='Repetir contraseña',
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        bootstrapear(self, {
            'dni': 'bi-person-vcard',
            'nombre': 'bi-person',
            'apellido': 'bi-person',
            'password1': 'bi-lock',
            'password2': 'bi-shield-lock',
        })

    def clean_dni(self):
        dni = self.cleaned_data['dni']
        if get_user_model().objects.filter(username=dni).exists():
            raise ValidationError('Ya existe una cuenta con ese DNI. Iniciá sesión.')
        return dni

    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')
        if not password1 or not password2:
            return cleaned_data
        if password1 != password2:
            self.add_error('password2', 'Las contraseñas no coinciden.')
            return cleaned_data
        usuario_temporal = get_user_model()(
            username=cleaned_data.get('dni', ''),
            first_name=cleaned_data.get('nombre', ''),
            last_name=cleaned_data.get('apellido', ''),
        )
        try:
            password_validation.validate_password(password1, usuario_temporal)
        except ValidationError as error:
            self.add_error('password1', error)
        return cleaned_data

    @transaction.atomic
    def save(self):
        datos = self.cleaned_data
        user = get_user_model().objects.create_user(
            username=datos['dni'],
            password=datos['password1'],
            first_name=datos['nombre'],
            last_name=datos['apellido'],
        )
        PerfilSeguridad.objects.create(user=user, debe_cambiar_clave=False)
        return user
