from django import forms
from django.utils import timezone

from clases.models import Clase
from socios.models import Socio
from .models import Inscripcion
from gimnasio.formularios import EstiloBootstrapMixin


class InscripcionForm(EstiloBootstrapMixin, forms.Form):
    socio = forms.ModelChoiceField(
        queryset=Socio.objects.filter(activo=True),
        empty_label='Seleccione un socio',
        label='Socio',
    )
    clase = forms.ModelChoiceField(
        queryset=Clase.objects.all(),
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
