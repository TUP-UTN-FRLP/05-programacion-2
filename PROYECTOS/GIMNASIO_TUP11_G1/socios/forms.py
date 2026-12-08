from django import forms
from django.contrib.auth.models import User
from .models import Socio


class SocioForm(forms.ModelForm):
    class Meta:
        model = Socio
        fields = ['nombre', 'apellido', 'dni', 'sexo', 'telefono', 'mail']


class UsuarioForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['username']

    def clean_username(self):
        nuevo = self.cleaned_data['username']
        actual = User.objects.get(pk=self.instance.pk).username
        if nuevo.isdigit() and nuevo != actual:
            raise forms.ValidationError('Tiene que incluir alguna letra.')
        return nuevo
