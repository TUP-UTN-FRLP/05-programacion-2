from django import forms
from .models import Medicamento
from proveedores.models import Proveedor


class MedicamentoForm(forms.ModelForm):

    proveedores = forms.ModelMultipleChoiceField(
        queryset=Proveedor.objects.filter(activo=True).order_by("razon_social"),
        widget=forms.CheckboxSelectMultiple,
        required=False,
        label="Proveedores asociados"
    )
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance.pk:
            self.fields["stock"].disabled = True
            self.fields["stock"].help_text = (
                "El stock solo puede modificarse mediante movimientos."
            )

    def clean_proveedores(self):
        proveedores = self.cleaned_data["proveedores"]

        if self.instance.pk:
            proveedores_inactivos = self.instance.proveedores.filter(
                activo=False
            )

            return proveedores | proveedores_inactivos

        return proveedores

    class Meta:
        model = Medicamento

        fields = [
            "nombre",
            "laboratorio",
            "stock",
            "stock_minimo",
            "stock_objetivo",
            "proveedores",
        ]

        widgets = {
            "nombre": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "laboratorio": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "stock": forms.NumberInput(
                attrs={"class": "form-control"}
            ),
            "stock_minimo": forms.NumberInput(
                attrs={"class": "form-control"}
            ),
            "stock_objetivo": forms.NumberInput(
                attrs={"class": "form-control"}
            ),
        }

        labels = {
            "stock_minimo": "Stock mínimo",
            "stock_objetivo": "Stock objetivo",
        }

        help_texts = {
            "stock_objetivo": (
                "Cantidad de unidades que se desea alcanzar "
                "después de una reposición."
            )
        }

        error_messages = {
            "stock_minimo": {
                "min_value": "El stock mínimo debe ser mayor a cero."
            }
        }