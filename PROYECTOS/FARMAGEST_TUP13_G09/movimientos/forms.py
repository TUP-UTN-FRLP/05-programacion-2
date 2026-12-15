from django import forms

from medicamentos.models import Medicamento
from proveedores.models import Proveedor

from .models import MovimientoStock


def aplicar_estilos(formulario):
    """Les pone a los campos las clases de Bootstrap."""
    for campo in formulario.fields.values():
        if isinstance(campo.widget, forms.Select):
            campo.widget.attrs["class"] = "form-select"
        else:
            campo.widget.attrs["class"] = "form-control"


class ElegirMovimientoForm(forms.Form):
    """Paso 1: qué tipo de movimiento y de qué medicamento."""

    tipo = forms.ChoiceField(choices=MovimientoStock.Tipo.choices)
    medicamento = forms.ModelChoiceField(
        queryset=Medicamento.objects.order_by("nombre"),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        aplicar_estilos(self)


class MovimientoForm(forms.ModelForm):
    """Paso 2: el formulario completo, armado según el tipo y el medicamento elegidos."""

    class Meta:
        model = MovimientoStock
        fields = ["tipo", "medicamento", "proveedor", "cantidad"]
        widgets = {
            "tipo": forms.HiddenInput(),
            "medicamento": forms.HiddenInput(),
        }
        help_texts = {
            "proveedor": "Se muestran solo los proveedores activos asociados al medicamento.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # El tipo y el medicamento llegan en los datos enviados (POST) o en los iniciales (paso 1).
        self.tipo_elegido = self.data.get("tipo") or self.initial.get("tipo")
        medicamento_id = str(self.data.get("medicamento") or self.initial.get("medicamento") or "")
        self.medicamento_elegido = None
        if medicamento_id.isdecimal():
            self.medicamento_elegido = Medicamento.objects.filter(pk=medicamento_id).first()

        self.sin_proveedores = False

        if self.tipo_elegido == MovimientoStock.Tipo.SALIDA:
            # Las salidas no registran proveedor: el campo directamente no existe.
            del self.fields["proveedor"]
        else:
            if self.medicamento_elegido:
                proveedores = Proveedor.objects.filter(
                    activo=True,
                    medicamentos=self.medicamento_elegido,
                ).order_by("razon_social")
            else:
                proveedores = Proveedor.objects.none()
            self.fields["proveedor"].queryset = proveedores

            if not proveedores.exists():
                self.sin_proveedores = True
            elif proveedores.count() == 1:
                self.initial["proveedor"] = proveedores.first().pk

        aplicar_estilos(self)