from django import forms
from clientes.models import Cliente


class ClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ["nombre", "dni", "telefono"]
        labels = {
            "nombre": "Nombre completo",
            "dni": "DNI",
            "telefono": "Teléfono",
        }
        widgets = {
            "nombre": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ej: Juan Pérez",
                }
            ),
            "dni": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ej: 35123456",
                    "maxlength": "8",
                }
            ),
            "telefono": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Ej: 221-555-1234",
                }
            ),
        }

    def clean_nombre(self):
        nombre = self.cleaned_data.get("nombre", "")
        return " ".join(nombre.split())

    def clean_dni(self):
        dni = self.cleaned_data.get("dni", "")
        return dni.strip()

    def clean_telefono(self):
        telefono = self.cleaned_data.get("telefono", "")
        return telefono.strip()
