from django import forms

from peluqueria.formularios import EstiloBootstrapMixin

from .models import Cliente


class ClienteForm(EstiloBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ['nombre', 'apellido', 'dni', 'telefono', 'email']
        labels = {
            'dni': 'DNI',
            'telefono': 'Teléfono',
            'email': 'Correo electrónico (opcional)',
        }
        widgets = {
            'dni': forms.TextInput(attrs={'inputmode': 'numeric', 'maxlength': 8}),
            'telefono': forms.TextInput(attrs={'placeholder': '221 555-1234'}),
        }
