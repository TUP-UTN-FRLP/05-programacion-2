from django import forms
from django.utils import timezone

from canchas.models import Deporte, Cancha, Reserva
from usuarios.models import Usuario
from .servicios import HORA_APERTURA, HORA_CIERRE, ESTADOS_OCUPADOS


class ClienteChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, usuario):
        return f'{usuario.apellido}, {usuario.nombre} — DNI {usuario.dni}'


class ReservaForm(forms.ModelForm):
    deporte = forms.ModelChoiceField(
        queryset=Deporte.objects.all(),
        label='Deporte',
    )

    class Meta:
        model = Reserva
        fields = ('deporte', 'cancha', 'fecha', 'hora_inicio', 'hora_fin')
        widgets = {
            'fecha': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'hora_inicio': forms.TimeInput(attrs={'type': 'time', 'step': '3600'}),
            'hora_fin': forms.TimeInput(attrs={'type': 'time', 'step': '3600'}),
        }

    def __init__(self, *args, **kwargs):
        es_staff = kwargs.pop('es_staff', False)
        super().__init__(*args, **kwargs)
        if es_staff:
            self.fields['usuario'] = ClienteChoiceField(
                queryset=Usuario.objects.filter(is_staff=False, is_active=True).order_by('apellido', 'nombre'),
                label='Cliente',
            )
        self.fields['cancha'].queryset = Cancha.objects.filter(
            estado=Cancha.Estado.HABILITADA
        ).select_related('deporte')

        deporte_id = None
        if self.is_bound:
            deporte_id = self.data.get('deporte')
        elif self.initial:
            deporte_id = self.initial.get('deporte')

        if deporte_id:
            self.fields['cancha'].queryset = self.fields['cancha'].queryset.filter(deporte_id=deporte_id)

    def clean_fecha(self):
        fecha = self.cleaned_data['fecha']
        if fecha < timezone.localdate():
            raise forms.ValidationError('La fecha debe ser hoy o posterior.')
        return fecha

    def clean(self):
        cleaned = super().clean()
        cancha = cleaned.get('cancha')
        fecha = cleaned.get('fecha')
        inicio = cleaned.get('hora_inicio')
        fin = cleaned.get('hora_fin')

        if cancha and fecha and inicio and fin:
            deporte = cleaned.get('deporte')
            if deporte and cancha.deporte_id != deporte.pk:
                self.add_error('cancha', 'La cancha no corresponde al deporte seleccionado.')
                return cleaned
            if fin <= inicio:
                raise forms.ValidationError('La hora de fin debe ser posterior a la hora de inicio.')

            ahora = timezone.localtime()
            if fecha == ahora.date() and inicio < ahora.time():
                raise forms.ValidationError('Ese horario ya pasó. Elegí un turno que todavía no haya empezado.')

            if inicio.minute or fin.minute or (fin.hour - inicio.hour) not in (1, 2, 3):
                raise forms.ValidationError('Elegí entre una y tres horas completas consecutivas.')
            solapada = Reserva.objects.filter(
                cancha=cancha,
                fecha=fecha,
                estado__in=ESTADOS_OCUPADOS,
                hora_inicio__lt=fin,
                hora_fin__gt=inicio,
            ).exists()
            if solapada:
                raise forms.ValidationError('Ese horario ya está reservado para la cancha seleccionada.')

            if inicio < HORA_APERTURA or fin > HORA_CIERRE:
                raise forms.ValidationError('Las reservas se realizan entre las 08:00 y las 23:00.')

        return cleaned
