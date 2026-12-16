
from django import forms
from .models import Proveedor


class ProveedorForm(forms.ModelForm):
    class Meta:
        model = Proveedor

        fields = [
            "razon_social",
            "nombre_fantasia",
            "cuit",
            "telefono",
            "email",
            "direccion",
            "activo",
        ]

        widgets = {
            "razon_social": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Razón social",
            }),
            "cuit": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "CUIT sin guiones",
            }),
            "telefono": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Teléfono",
            }),
            "email": forms.EmailInput(attrs={
                "class": "form-control",
                "placeholder": "Correo electrónico",
            }),
            "direccion": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Dirección",
            }),
            "activo": forms.CheckboxInput(attrs={
                "class": "form-check-input",
            }),

            "nombre_fantasia": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Nombre comercial o de fantasía",
            }),

        }
