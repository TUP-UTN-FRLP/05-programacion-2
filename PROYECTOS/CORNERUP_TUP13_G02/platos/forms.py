from django import forms
from .models import Plato


class PlatoForm(forms.ModelForm):
    class Meta:
        model = Plato
        fields = ['nombre', 'categoria', 'precio', 'descripcion', 'acompanamiento_incluido', 'activo']
        help_texts = {
            'precio': 'Ingresá el precio en pesos argentinos. Podés dejarlo pendiente si el plato está desactivado.',
        }
        widgets = {
            'nombre': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Milanesa napolitana',
            }),
            'categoria': forms.Select(attrs={
                'class': 'form-select',
            }),
            'precio': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'placeholder': '0.00',
            }),
            'descripcion': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': 'Ingredientes principales o detalle del plato (opcional)',
            }),
            'acompanamiento_incluido': forms.TextInput(attrs={'class': 'form-control'}),
            'activo': forms.CheckboxInput(attrs={
                'class': 'form-check-input',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['categoria'].empty_label = 'Elegí una categoría'
        if self.is_bound:
            for name, field in self.fields.items():
                if self.errors.get(name):
                    css = field.widget.attrs.get('class', '')
                    field.widget.attrs['class'] = f'{css} is-invalid'.strip()
