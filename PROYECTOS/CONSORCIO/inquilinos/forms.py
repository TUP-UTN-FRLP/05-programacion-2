from django import forms
from django.core.exceptions import ValidationError
from django.contrib.auth.forms import UserCreationForm

from consorcio.formularios import EstiloBootstrapMixin
from propietarios.validadores import validar_dni

from . import servicios


class RegistroInquilinoForm(EstiloBootstrapMixin, UserCreationForm):
    """
    UserCreationForm ya valida que el usuario no exista, que las dos contraseñas
    coincidan y que la contraseña pase los validadores de settings. Acá se suman
    el código de invitación y los datos del inquilino.
    """
    codigo = forms.CharField(
        label='Código de invitación', max_length=20,
        help_text='Te lo pasa el propietario de la unidad. Vence a los 7 días.',
        widget=forms.TextInput(attrs={'autocomplete': 'off', 'autocapitalize': 'characters'}),
    )
    nombre = forms.CharField(label='Nombre y apellido', max_length=100)
    dni = forms.CharField(
        label='DNI', max_length=8, validators=[validar_dni],
        widget=forms.TextInput(attrs={'inputmode': 'numeric'}),
    )
    email = forms.EmailField(label='Correo electrónico')
    telefono = forms.CharField(label='Teléfono', max_length=30, required=False)

    field_order = ['codigo', 'nombre', 'dni', 'email', 'telefono', 'username', 'password1', 'password2']

    class Meta(UserCreationForm.Meta):
        fields = ['username']

    def clean_username(self):
        # Sin el chequeo de "ya existe" de UserCreationForm: un ex inquilino puede
        # volver a usar su usuario. Lo decide el servicio en clean().
        return self.cleaned_data.get('username')

    def validate_unique(self):
        # Ídem para la validación de unicidad del modelo User sobre username.
        exclusiones = self._get_validation_exclusions()
        exclusiones.add('username')
        try:
            self.instance.validate_unique(exclude=exclusiones)
        except ValidationError as error:
            self._update_errors(error)

    def clean(self):
        datos = super().clean()
        username, dni = datos.get('username'), datos.get('dni')
        if username and dni:
            try:
                servicios.usuario_para_registro(username, dni.strip())
            except ValidationError as error:
                self.add_error(None, error)
        return datos

    def datos_inquilino(self):
        datos = self.cleaned_data
        return {
            'nombre': datos['nombre'].strip(),
            'dni': datos['dni'].strip(),
            'email': datos['email'],
            'telefono': datos.get('telefono', '').strip(),
            'username': datos['username'],
            'password': datos['password1'],
        }
