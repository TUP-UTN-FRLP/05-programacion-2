from django import forms
from .models import Cancha, Deporte


class CanchaForm(forms.ModelForm):
    class Meta:
        model = Cancha
        fields = ["deporte", "tipo", "nombre", "imagen", "precio_hora", "estado"]
        labels = {
            "deporte": "Deporte",
            "tipo": "Tipo de cancha",
            "nombre": "Nombre",
            "imagen": "Fotografía",
            "precio_hora": "Precio por hora",
            "estado": "Estado",
        }
        widgets = {
            "precio_hora": forms.NumberInput(
                attrs={"step": "0.01", "min": "0.01"}
            ),
        }


class DeporteForm(forms.ModelForm):
    class Meta:
        model = Deporte
        fields = ["nombre"]
        labels = {"nombre": "Nombre del deporte"}
        error_messages = {
            "nombre": {"required": "El nombre del deporte es obligatorio."},
        }
