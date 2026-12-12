from django import forms

from habitaciones.models import Habitacion
from huespedes.models import Huesped

from .models import Reserva


class ReservaForm(forms.ModelForm):
    """Alta de reserva: solo ofrece huéspedes y habitaciones activos."""

    class Meta:
        model = Reserva
        fields = ["huesped", "habitacion", "ingreso", "egreso", "personas"]
        widgets = {
            "huesped": forms.Select(attrs={"class": "form-select"}),
            "habitacion": forms.Select(attrs={"class": "form-select"}),
            "ingreso": forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d"),
            "egreso": forms.DateInput(attrs={"type": "date", "class": "form-control"}, format="%Y-%m-%d"),
            "personas": forms.NumberInput(attrs={"class": "form-control", "min": 1}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # El form protege al usuario; el modelo protege al sistema (Reserva.clean()).
        self.fields["huesped"].queryset = Huesped.objects.filter(activo=True)
        self.fields["habitacion"].queryset = Habitacion.objects.filter(activo=True)


class FiltroReservasForm(forms.Form):
    """Filtros del listado (GET). Los valores inválidos quedan fuera de cleaned_data."""

    estado = forms.ChoiceField(
        choices=[("", "Todos")] + Reserva.ESTADOS, required=False,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    habitacion = forms.ModelChoiceField(
        queryset=Habitacion.objects.all(), required=False, empty_label="Todas",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    huesped = forms.ModelChoiceField(
        queryset=Huesped.objects.all(), required=False, widget=forms.HiddenInput,
    )
    q = forms.CharField(
        max_length=100, required=False, label="Huésped",
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Nombre o documento"}),
    )
