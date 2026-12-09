from django import forms
from django.contrib.auth.models import User

from gimnasio.formularios import ayudar
from .models import Sexo, Socio


class SocioForm(forms.ModelForm):
    class Meta:
        model = Socio
        fields = ['nombre', 'apellido', 'dni', 'sexo', 'telefono', 'mail']
        labels = {'dni': 'DNI', 'telefono': 'Teléfono'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['sexo'].choices = [('', 'Sin especificar'), *Sexo.choices]
        ayudar(self, {
            'nombre': 'Ej.: Susana',
            'apellido': 'Ej.: Álvarez',
            'dni': 'Ej.: 30111222, sin puntos',
            'telefono': 'Ej.: 2215551234, sin espacios',
            'mail': 'Ej.: susana@correo.com',
        }, {
            'dni': 'Con el DNI se crea su cuenta: es su usuario y su '
                   'primera contraseña.',
        })


class UsuarioForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['username']
        labels = {'username': 'Usuario'}
        help_texts = {
            'username': 'Letras, números y @ . + - _, sin espacios.'
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ayudar(self, {'username': 'Ej.: susana.alvarez'}, {
            'username': 'Es el que usás para ingresar. Tiene que incluir '
                        'alguna letra.',
        })

    def clean_username(self):
        nuevo = self.cleaned_data['username']
        actual = User.objects.get(pk=self.instance.pk).username
        if nuevo.isdigit() and nuevo != actual:
            raise forms.ValidationError('Tiene que incluir alguna letra.')
        return nuevo
