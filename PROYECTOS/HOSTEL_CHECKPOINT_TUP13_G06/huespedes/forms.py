from django import forms

from .models import Huesped


class HuespedForm(forms.ModelForm):
    """Alta y edición de un huésped (el estado activo se maneja con baja y reactivar)."""

    class Meta:
        model = Huesped
        fields = ["nombre", "documento", "pais", "telefono", "email", "tiene_alergias", "alergias"]
        widgets = {
            "nombre": forms.TextInput(attrs={"class": "form-control"}),
            "documento": forms.TextInput(attrs={"class": "form-control"}),
            "pais": forms.TextInput(attrs={"class": "form-control"}),
            "telefono": forms.TextInput(attrs={"class": "form-control", "inputmode": "tel"}),
            "email": forms.EmailInput(attrs={"class": "form-control"}),
            "tiene_alergias": forms.CheckboxInput(attrs={"class": "form-check-input"}),
            "alergias": forms.TextInput(attrs={"class": "form-control", "maxlength": 30}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Sin teléfono el modelo los exige; en este formulario completo siempre.
        self.fields["documento"].required = True
        self.fields["pais"].required = True
