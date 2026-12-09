from django import forms
from django.utils import timezone

from asistentes.models import Asistente
from eventos.models import Evento


class CompraForm(forms.Form):
    asistente = forms.ModelChoiceField(queryset=Asistente.objects.none())
    evento = forms.ModelChoiceField(queryset=Evento.objects.none())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Los querysets se arman acá para que se evalúen en cada request.
        self.fields['asistente'].queryset = Asistente.objects.order_by('apellido', 'nombre')
        self.fields['evento'].queryset = Evento.objects.filter(
            fecha__gte=timezone.localdate()
        ).order_by('fecha')


class ValidacionForm(forms.Form):
    codigo = forms.CharField(max_length=10, label='Código de la entrada')
