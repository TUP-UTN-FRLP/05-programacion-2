"""Formularios de consultas.

La pantalla de "registrar consulta" tiene tres partes:
  1. los datos de la consulta (importe y diagnóstico);
  2. una lista de vacunas aplicadas;
  3. una lista de tratamientos.
Las listas son "formsets": varias copias del mismo formulario. Se muestran
filas de sobra y las que quedan vacías se ignoran.
"""
from django import forms
from django.forms import formset_factory

from .models import Medicamento, Vacuna


class ConsultaForm(forms.Form):
    importe = forms.DecimalField(
        min_value=0.01, max_digits=10, decimal_places=2,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        error_messages={'required': 'Falta ingresar el importe.'},
    )
    diagnostico = forms.CharField(
        label='Diagnóstico', required=False,
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
    )


class VacunaForm(forms.Form):
    vacuna = forms.ModelChoiceField(
        queryset=Vacuna.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        error_messages={'required': 'Falta elegir la vacuna.'},
    )
    fecha_refuerzo = forms.DateField(
        label='Fecha de refuerzo', required=False,
        widget=forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
    )


class TratamientoForm(forms.Form):
    medicamento = forms.ModelChoiceField(
        queryset=Medicamento.objects.all(),
        widget=forms.Select(attrs={'class': 'form-select'}),
        error_messages={'required': 'Falta elegir el medicamento.'},
    )
    dosis = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control'}),
        error_messages={'required': 'Falta indicar la dosis.'},
    )
    duracion_dias = forms.IntegerField(
        label='Duración (días)', min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control'}),
        error_messages={'required': 'Falta indicar la duración en días.'},
    )


# extra=3: se muestran 3 filas vacías. Las que no se completan se ignoran.
VacunaFormSet = formset_factory(VacunaForm, extra=3)
TratamientoFormSet = formset_factory(TratamientoForm, extra=3)