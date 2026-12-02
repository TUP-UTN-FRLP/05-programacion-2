from django import forms

from consorcio.formularios import EstiloBootstrapMixin

from .models import Unidad


class UnidadForm(EstiloBootstrapMixin, forms.ModelForm):
    class Meta:
        model = Unidad
        fields = ['piso', 'depto', 'porcentaje', 'titular']
        labels = {
            'piso': 'Piso',
            'depto': 'Departamento',
            'porcentaje': 'Porcentaje de expensas (%)',
            'titular': 'Titular',
        }
        widgets = {
            'depto': forms.TextInput(attrs={'maxlength': 5}),
            'porcentaje': forms.NumberInput(attrs={'step': '0.01', 'min': 0, 'max': 100}),
        }

    def clean_depto(self):
        return self.cleaned_data['depto'].strip().upper()