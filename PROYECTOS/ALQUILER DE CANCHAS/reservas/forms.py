from django import forms
from django.utils import timezone

from canchas.models import Deporte, Cancha, Reserva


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
        super().__init__(*args, **kwargs)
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
            if fin <= inicio:
                raise forms.ValidationError('La hora de fin debe ser posterior a la hora de inicio.')

            solapada = Reserva.objects.filter(
                cancha=cancha,
                fecha=fecha,
                estado__in=[Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA],
                hora_inicio__lt=fin,
                hora_fin__gt=inicio,
            ).exists()
            if solapada:
                raise forms.ValidationError('Ese horario ya está reservado para la cancha seleccionada.')

            if inicio.hour < 8 or fin.hour > 23:
                raise forms.ValidationError('Las reservas se realizan entre las 08:00 y las 23:00.')

        return cleaned
