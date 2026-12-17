from django import forms
from .models import Producto, VarianteProducto, MovimientoStock, Categoria


# Formulario para crear y editar productos
class ProductoForm(forms.ModelForm):

    class Meta:
        model = Producto

        fields = [
            "nombre",
            "descripcion",
            "categoria",
            "precio_compra",
            "precio_venta",
            "activo"
        ]


# Formulario para crear y editar variantes
class VarianteProductoForm(forms.ModelForm):

    class Meta:
        model = VarianteProducto

        fields = [
            "producto",
            "codigo",
            "talle",
            "color"
        ]


# Formulario para registrar ingresos de mercadería
class IngresoStockForm(forms.ModelForm):

    class Meta:
        model = MovimientoStock

        fields = [
            "variante",
            "cantidad",
            "observacion"
        ]

   # FILTRAR VARIANTES ARCHIVADAS

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["variante"].queryset = (
            VarianteProducto.objects.filter(
                archivada=False,
                producto__activo=True
            )
        )

class AjusteStockForm(forms.Form):

    variante = forms.ModelChoiceField(
        queryset=VarianteProducto.objects.filter(
            producto__activo=True
        ),
        label="Variante"
    )

    stock_real = forms.IntegerField(
        min_value=0,
        label="Stock real contado"
    )

    motivo = forms.CharField(
        max_length=500,
        label="Motivo del ajuste",
        widget=forms.Textarea(attrs={"rows": 3})
    )

    # FILTRAR VARIANTES ARCHIVADAS

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["variante"].queryset = VarianteProducto.objects.filter(
            archivada=False,
            producto__activo=True
        )
class CategoriaForm(forms.ModelForm):

    class Meta:
        model = Categoria

        fields = [
            "nombre",
            "descripcion"
        ]