
from django import forms

from geografia.models import Ciudad

from .models import Cliente


class ClienteForm(forms.ModelForm):
    """Alta y edición de clientes.

    Las reglas de validación (DNI, teléfono, textos obligatorios) NO están acá:
    viven en cliente/validaciones.py y en el modelo. El formulario solo decide
    qué campos se muestran y cómo se ven; al hacer is_valid() Django ejecuta
    igualmente las validaciones del modelo.
    """

    class Meta:
        model = Cliente
        fields = ['nombre', 'apellido', 'telefono', 'dni', 'ciudad', 'ciudad_actual']
        labels = {
            'nombre': 'Nombre',
            'apellido': 'Apellido',
            'telefono': 'Teléfono',
            'dni': 'DNI',
            'ciudad': 'Ciudad donde vive',
            'ciudad_actual': 'Ciudad donde está ahora',
        }
        help_texts = {
            'dni': 'Solo números, sin puntos (7 u 8 dígitos).',
            'telefono': 'Ej.: 221 555-1234',
            'ciudad_actual': 'Dejala vacía si está en la misma ciudad donde vive.',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej.: Juan'}),
            'apellido': forms.TextInput(attrs={'placeholder': 'Ej.: Pérez'}),
            'telefono': forms.TextInput(attrs={'placeholder': 'Ej.: 221 555-1234'}),
            'dni': forms.TextInput(attrs={'placeholder': 'Ej.: 30123456', 'inputmode': 'numeric'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Un solo query para listar las ciudades con su provincia y país
        # (el __str__ de Ciudad los usa) y un texto claro en la opción vacía.
        ciudades = Ciudad.objects.select_related('provincia__pais')
        for campo in ('ciudad', 'ciudad_actual'):
            self.fields[campo].queryset = ciudades
            self.fields[campo].empty_label = '--- Sin especificar ---'
