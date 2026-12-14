from django import forms

from .models import Pago


class PagoForm(forms.ModelForm):
    class Meta:
        model = Pago
        fields = ['importe', 'fecha', 'medio_pago', 'observacion']
        widgets = {
            'importe': forms.NumberInput(attrs={'step': '0.01', 'min': '0.01'}),
            'fecha': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'observacion': forms.TextInput(attrs={'placeholder': 'Opcional. Ej.: seña, pagó el resto en el club'}),
        }


class AnularPagoForm(forms.Form):
    motivo = forms.CharField(
        label='Motivo de la anulación',
        max_length=200,
        widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'Ej.: se cargó un importe equivocado'}),
    )