from django import forms
from django.db.models import Q

from peluqueria.formularios import EstiloBootstrapMixin

from .models import Estilista, Servicio


class ServicioForm(EstiloBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Servicio
        fields = ['nombre', 'descripcion', 'duracion', 'precio', 'activo']
        labels = {
            'descripcion': 'Descripción',
            'duracion': 'Duración (minutos)',
            'precio': 'Precio ($)',
        }
        widgets = {
            'descripcion': forms.Textarea(attrs={'rows': 3}),
            'duracion': forms.NumberInput(attrs={'min': 10, 'max': 240, 'step': 5}),
            'precio': forms.NumberInput(attrs={'min': '0.01', 'step': '0.01'}),
        }


class EstilistaForm(EstiloBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Estilista
        fields = ['nombre', 'apellido', 'telefono', 'servicios', 'activo']
        labels = {'telefono': 'Teléfono', 'servicios': 'Servicios que realiza'}
        widgets = {'servicios': forms.CheckboxSelectMultiple}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Solo se ofrecen servicios activos, salvo los que el estilista ya tenía.
        activos = Q(activo=True)
        if self.instance.pk:
            activos |= Q(estilistas=self.instance)
        self.fields['servicios'].queryset = Servicio.objects.filter(activos).distinct()
