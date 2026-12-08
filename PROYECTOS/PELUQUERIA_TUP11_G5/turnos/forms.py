from django import forms
from django.db.models import Q

from peluqueria.formularios import EstiloBootstrapMixin
from servicios.models import Estilista, Servicio

from .models import Turno


class TurnoForm(EstiloBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Turno
        fields = ['cliente', 'servicio', 'estilista', 'fecha_hora', 'observaciones']
        labels = {'fecha_hora': 'Fecha y hora'}
        help_texts = {'fecha_hora': 'Horario de atención: de 9:00 a 20:00.'}
        widgets = {
            'fecha_hora': forms.DateTimeInput(
                attrs={'type': 'datetime-local', 'step': 900},
                format='%Y-%m-%dT%H:%M',
            ),
            'observaciones': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cliente'].empty_label = 'Seleccioná un cliente'
        self.fields['servicio'].empty_label = 'Seleccioná un servicio'
        self.fields['estilista'].empty_label = 'Seleccioná un estilista'
        # Se ofrecen solo activos (al editar se conserva el que ya tenía el turno).
        self.fields['servicio'].queryset = Servicio.objects.filter(
            Q(activo=True) | Q(pk=self.instance.servicio_id)
        )
        self.fields['estilista'].queryset = Estilista.objects.filter(
            Q(activo=True) | Q(pk=self.instance.estilista_id)
        )
