from django import forms
from django.utils import timezone

from clases.models import Clase
from socios.models import Socio
from gimnasio.formularios import EstiloBootstrapMixin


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
