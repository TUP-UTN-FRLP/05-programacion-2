from django import forms

from mesaayuda.formularios import BootstrapFormMixin

from .models import Categoria


class CategoriaForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ["nombre", "prioridad", "descripcion"]
        labels = {"descripcion": "Descripción"}
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3})}
