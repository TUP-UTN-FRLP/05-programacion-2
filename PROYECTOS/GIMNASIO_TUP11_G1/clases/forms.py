from django import forms
from datetime import time
from django.core.exceptions import ValidationError

from gimnasio.formularios import EstiloBootstrapMixin, ayudar
from .models import (
    Actividad, Clase, HORA_MIN, HORA_MAX, Dia, DiaSemana, clases_superpuestas,
)
INTERVALO_MINUTOS = 30


def _opciones_horarios(paso_minutos=INTERVALO_MINUTOS):
    '''Genera horarios predefinidos con un intervalo de tiempo fijo.'''
    inicio_min = HORA_MIN.hour * 60 + HORA_MIN.minute
    fin_min = HORA_MAX.hour * 60 + HORA_MAX.minute
    horarios = []

    for total_min in range(inicio_min, fin_min + 1, paso_minutos):
        h, m = divmod(total_min, 60)
        valor = f'{h:02d}:{m:02d}'
        horarios.append((valor, valor))
    return horarios


class ClaseForm(EstiloBootstrapMixin, forms.ModelForm):
    horario = forms.ChoiceField(
        choices=[],
        label='Horario',
        )
    dias = forms.ModelMultipleChoiceField(
        queryset=Dia.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        label='Días de la semana',
        error_messages={'required': 'Seleccioná al menos un día.'},
    )

    fields_order = [
        'actividad', 'dias', 'horario', 'cupo_maximo', 'entrenador',
    ]

    class Meta:
        model = Clase
        fields = ['actividad', 'dias', 'horario', 'cupo_maximo', 'entrenador']
        labels = {
            'actividad': 'Actividad',
            'cupo_maximo': 'Cupo máximo',
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        self.fields['dias'].widget.attrs['class'] = (
            'd-flex flex-wrap gap-3 border rounded p-2 bg-white'
        )
        self.fields['actividad'].choices = [
            ('', 'Elegí una actividad'), *Actividad.choices
        ]
        self.fields['horario'].choices = _opciones_horarios(INTERVALO_MINUTOS)

        ayudar(self, {'cupo_maximo': 'De 1 a 20 lugares'}, {
            'dias': 'Podés marcar varios. Quien se inscribe, va todos '
                    'esos días.',
            'cupo_maximo': 'Cuando se llena, nadie más se puede inscribir.',
        })

        if self.instance.pk and self.instance.horario:
            self.initial['horario'] = f'{self.instance.horario:%H:%M}'
        # El staff elige el entrenador; el entrenador no ve el campo
        puede_elegir = (
            usuario is None or usuario.has_perm('clases.elegir_entrenador')
        )
        if puede_elegir:
            campo = self.fields['entrenador']
            campo.required = True
            campo.empty_label = 'Elegí un entrenador'
            campo.label_from_instance = (
                lambda u: u.get_full_name() or u.username
            )
        else:
            del self.fields['entrenador']

    def clean_horario(self):
        valor = self.cleaned_data['horario']
        h, m = map(int, valor.split(':'))
        return time(h, m)

    def clean(self):
        cleaned_data = super().clean()
        actividad = cleaned_data.get('actividad')
        dias = cleaned_data.get('dias')
        horario = cleaned_data.get('horario')

        if actividad and dias and horario:
            qs = Clase.objects.filter(
                actividad=actividad,
                dias__in=dias,
                horario=horario,
            ).distinct()
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                dias_superpuestos = Dia.objects.filter(
                    clases__in=qs, pk__in=dias
                ).distinct()
                duplicados = ', '.join(str(d) for d in dias_superpuestos)
                raise ValidationError(
                    f'Ya existe {actividad} a las {horario:%H:%M}'
                    f' los días: {duplicados}.'
                )
        # Si el campo no está (es un entrenador), la clase es suya
        entrenador = cleaned_data.get(
            'entrenador', self.instance.entrenador or self.usuario
        )
        if 'entrenador' not in self.fields:
            self.instance.entrenador = entrenador

        if entrenador and dias and horario:
            otras = Clase.objects.filter(entrenador=entrenador)
            if self.instance.pk:
                otras = otras.exclude(pk=self.instance.pk)
            choques = clases_superpuestas(otras, dias, horario)
            if choques:
                otra = choques[0]
                nombre = entrenador.get_full_name() or entrenador.username
                raise ValidationError(
                    f'{nombre} ya tiene {otra.actividad} los '
                    f'{otra.get_dias_display()} a las {otra.horario:%H:%M}. '
                    f'Las clases duran una hora y se superponen.'
                )

        return cleaned_data
