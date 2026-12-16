from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from cliente.models import Cliente
from cliente.validaciones import validar_dni, validar_nombre, validar_telefono


class RegistroForm(UserCreationForm):
    """Crea la cuenta de login (User) y el Cliente asociado en un solo paso."""

    nombre = forms.CharField(max_length=100, validators=[validar_nombre], label='Nombre')
    apellido = forms.CharField(max_length=100, validators=[validar_nombre], label='Apellido')
    telefono = forms.CharField(max_length=20, validators=[validar_telefono], label='Teléfono',
                                help_text='Ej.: 221 555-1234')
    dni = forms.CharField(max_length=8, validators=[validar_dni], label='DNI',
                           help_text='Solo números, sin puntos (7 u 8 dígitos).')

    class Meta(UserCreationForm.Meta):
        model = get_user_model()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Oculta las ayudas por defecto de Django (reglas de contraseña, formato
        # de usuario); las de nombre/apellido/teléfono/DNI de arriba sí se muestran.
        for campo in ('username', 'password1', 'password2'):
            self.fields[campo].help_text = ''

    def clean_dni(self):
        dni = self.cleaned_data['dni']
        if Cliente.objects.filter(dni=dni).exists():
            raise forms.ValidationError('Ya existe un cliente registrado con ese DNI.')
        return dni

    def save(self, commit=True):
        usuario = super().save(commit=True)
        Cliente.objects.create(
            usuario=usuario,
            nombre=self.cleaned_data['nombre'],
            apellido=self.cleaned_data['apellido'],
            telefono=self.cleaned_data['telefono'],
            dni=self.cleaned_data['dni'],
        )
        return usuario
