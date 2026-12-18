"""Formularios de turnos.

Un formulario hace tres cosas: define qué campos se piden, cómo se ven
y qué datos se aceptan. No guarda nada: eso lo hace el servicio.
"""
from django import forms

from mascotas.models import Mascota
from veterinarios.models import Veterinario

from .models import Turno


class AgendaForm(forms.Form):
    veterinario = forms.ModelChoiceField(
        queryset=Veterinario.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    fecha = forms.DateField(
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )

    def clean_fecha(self):
        fecha = self.cleaned_data['fecha']
        if fecha.weekday() == 6:
            raise forms.ValidationError('Los domingos no hay atención.')
        return fecha



class ReservaForm(forms.Form):
    """Reservar un turno: se elige la mascota y se escribe el motivo.

    El veterinario y el horario no se tipean: vienen de la agenda, donde la
    persona hizo clic en un horario libre. Por eso van como campos ocultos.
    """
    mascota = forms.ModelChoiceField(
        queryset=Mascota.objects.filter(activa=True).order_by('nombre'),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    motivo = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )
    veterinario = forms.ModelChoiceField(
        queryset=Veterinario.objects.all(), widget=forms.HiddenInput,
    )
    fecha_hora = forms.DateTimeField(
        widget=forms.HiddenInput, input_formats=['%Y-%m-%dT%H:%M'],
    )


class FiltroTurnosForm(forms.Form):
    """Filtros opcionales del listado de turnos."""
    estado = forms.ChoiceField(
        required=False,
        choices=[('', 'Todos')] + list(Turno.Estado.choices) + [('URGENCIA', 'Urgencias')],
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    veterinario = forms.ModelChoiceField(
        required=False, queryset=Veterinario.objects.all(),
        empty_label='Todos',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    fecha = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )

    
class GuardiaForm(forms.Form):
    """Registrar una guardia: mascota, veterinario y motivo."""
    mascota = forms.ModelChoiceField(
        queryset=Mascota.objects.filter(activa=True).order_by('nombre'),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    veterinario = forms.ModelChoiceField(
        queryset=Veterinario.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    motivo = forms.CharField(
        max_length=200,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
    )