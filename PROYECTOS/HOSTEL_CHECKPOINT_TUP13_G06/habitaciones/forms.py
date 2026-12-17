"""Formularios de habitaciones (clases de Bootstrap en Meta.widgets, D-40)."""

from django import forms

from .models import Comodidad, Habitacion


class HabitacionForm(forms.ModelForm):
    """Alta y edición de habitaciones."""

    class Meta:
        model = Habitacion
        fields = ["numero", "camas", "precio_noche", "descripcion", "comodidades"]
        widgets = {
            "numero": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
            "camas": forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 12}),
            "precio_noche": forms.NumberInput(attrs={"class": "form-control", "step": "0.01"}),
            "descripcion": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
            "comodidades": forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
        }


class ComodidadForm(forms.ModelForm):
    """Alta y edición de comodidades."""

    class Meta:
        model = Comodidad
        fields = ["nombre"]
        widgets = {"nombre": forms.TextInput(attrs={"class": "form-control"})}


class FiltroCatalogoForm(forms.Form):
    """Filtros GET del catálogo público: comodidad y cantidad de personas."""

    comodidad = forms.ModelChoiceField(
        queryset=Comodidad.objects.all(), required=False, empty_label="Todas",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    personas = forms.IntegerField(
        required=False, min_value=1, max_value=12,
        widget=forms.NumberInput(attrs={"class": "form-control", "min": 1, "max": 12}),
    )
