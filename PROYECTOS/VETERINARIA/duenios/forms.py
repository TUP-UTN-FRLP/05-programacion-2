import re
from django import forms
from .models import PersonaFisica, PersonaJuridica


class PersonaFisicaForm(forms.ModelForm):
    class Meta:
        model = PersonaFisica
        fields = ['nombre', 'apellido', 'dni', 'telefono', 'email']
        labels = {
            'nombre' : 'Nombre',
            'apellido' : 'Apellido',
            'dni' : 'DNI',
            'telefono' : 'Teléfono',
            'email' : 'Correo Electrónico',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'apellido': forms.TextInput(attrs={'class': 'form-control'}),
            'dni': forms.TextInput(attrs={'class': 'form-control', 'inputmode': 'numeric', 'maxlength': '8'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }

    def clean_dni(self):
        dni = self.cleaned_data.get('dni', '').strip()
        if not re.fullmatch(r'\d{7.8}', dni):
            raise forms.ValidationError('El DNI debe contener entre 7 y 8 dígitos numéricos, sin puntos ni espacios')
        return dni 


class PersonaJuridicaForm(forms.ModelForm):
    class Meta:
        model = PersonaJuridica
        fields = ['nombre', 'cuit', 'telefono', 'email']
        labels = {
            'nombre': 'Razón Social / Nombre',
            'cuit': 'CUIT',
            'telefono': 'Teléfono',
            'email': 'Correo Electrónico',
        }     
        widgets = {
             'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'cuit': forms.TextInput(attrs={'class': 'form-control', 'inputmode': 'numeric', 'maxlength': '11'}),
            'telefono': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
        }

    def clean_cuit(self):
        cuit = self.cleaned_data.get('cuit', '').strip()
        if not re.fullmatch(r'\d{11}', cuit):
            raise forms.ValidationError("El CUIT debe contener exactamente 11 dígitos numéricos, sin guiones ni espacios.")
        return cuit    