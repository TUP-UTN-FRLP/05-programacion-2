from django import forms
from django.utils import timezone

from clases.models import Clase
from socios.models import Socio
from gimnasio.formularios import EstiloBootstrapMixin, ayudar


class SocioChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f'{obj} - DNI {obj.dni}'


class InscripcionForm(EstiloBootstrapMixin, forms.Form):
    socio = SocioChoiceField(
        queryset=Socio.objects.filter(activo=True).order_by(
            'apellido', 'nombre', 'dni'
        ),
        empty_label='Seleccione un socio',
        label='Socio',
    )
    clase = forms.ModelChoiceField(
        queryset=Clase.objects.prefetch_related('dias').order_by(
            'actividad', 'horario'
            ),
        empty_label='Seleccione una clase',
        label='Clase',
    )
    fecha_inscripcion = forms.DateField(
        label='Fecha de inscripción',
        initial=timezone.localdate,
        disabled=True,
        required=False,
        widget=forms.DateInput(
            format='%Y-%m-%d',
            attrs={'type': 'date', 'class': 'form-control'},
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['socio'].widget.attrs['data-buscador'] = (
            'Escribí apellido, nombre o DNI'
        )
        self.fields['clase'].widget.attrs['data-buscador'] = (
            'Escribí actividad, día u horario'
        )
        ayudar(self, {}, {
            'socio': 'Escribí unas letras y elegí de la lista. Solo aparecen '
                     'los socios activos.',
            'clase': 'La lista muestra cuántos cupos le quedan a cada clase.',
        })
