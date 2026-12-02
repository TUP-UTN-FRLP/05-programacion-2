from django import forms

from consorcio.formularios import EstiloBootstrapMixin

from .models import Propietario


class PropietarioForm(EstiloBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Propietario
        fields = ['nombre', 'dni', 'email']
        labels = {
            'nombre': 'Nombre y apellido',
            'dni': 'DNI',
            'email': 'Correo electrónico',
        }
        widgets = {
            'dni': forms.TextInput(attrs={'inputmode': 'numeric', 'maxlength': 8}),
        }

    def clean_dni(self):
        dni = self.cleaned_data['dni'].strip()
        return dni