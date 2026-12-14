from django import forms

from .models import Huesped


class HuespedForm(forms.ModelForm):
    """Alta y edición de un huésped (el estado activo se maneja con baja y reactivar)."""

    class Meta:
        model = Huesped
        fields = ["nombre", "documento", "pais", "email"]
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "documento": forms.TextInput(attrs={"class": "form-control"}),
            "pais": forms.TextInput(attrs={"class": "form-control"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
        }
