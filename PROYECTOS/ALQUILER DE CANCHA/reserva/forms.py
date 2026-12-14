from django import forms

from .models import Reserva


class ReservaForm(forms.ModelForm):
    class Meta:
        model = Reserva
        fields = [
            "cliente",
            "cancha",
            "fecha",
            "hora_inicio",
            "hora_fin",
            "estado",
        ]
        widgets = {
            "cliente": forms.Select(attrs={"class": "form-select"}),
            "cancha": forms.Select(attrs={"class": "form-select"}),
            "fecha": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "hora_inicio": forms.TimeInput(attrs={"type": "time", "class": "form-control"}),
            "hora_fin": forms.TimeInput(attrs={"type": "time", "class": "form-control"}),
            "estado": forms.Select(attrs={"class": "form-select"}),
        }
        labels = {
            "cliente": "Cliente",
            "cancha": "Cancha",
            "fecha": "Fecha",
            "hora_inicio": "Hora de inicio",
            "hora_fin": "Hora de finalización",
            "estado": "Estado",
        }


class ReservaClienteForm(forms.ModelForm):
    """Para que un cliente reserve para sí mismo: sin elegir cliente ni estado."""

    class Meta:
        model = Reserva
        fields = ["cancha", "fecha", "hora_inicio", "hora_fin"]
        widgets = {
            "cancha": forms.Select(attrs={"class": "form-select"}),
            "fecha": forms.DateInput(attrs={"type": "date", "class": "form-control"}),
            "hora_inicio": forms.TimeInput(attrs={"type": "time", "class": "form-control"}),
            "hora_fin": forms.TimeInput(attrs={"type": "time", "class": "form-control"}),
        }
        labels = {
            "cancha": "Cancha",
            "fecha": "Fecha",
            "hora_inicio": "Hora de inicio",
            "hora_fin": "Hora de finalización",
        }
