from django import forms

from mesas.models import ElementoPlano, Mesa


class MesaForm(forms.ModelForm):
    class Meta:
        model = Mesa
        fields = ['numero', 'capacidad', 'forma', 'abierta']
        widgets = {
            'numero': forms.NumberInput(attrs={'class': 'form-control'}),
            'capacidad': forms.NumberInput(attrs={'class': 'form-control'}),
            'forma': forms.Select(attrs={'class': 'form-select'}),
            'abierta': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def clean(self):
        datos = super().clean()
        forma = datos.get('forma')
        mesa = self.instance
        # Si cambia la forma de una mesa que ya está en el plano, se acomoda para que
        # no se salga del plano ni tape a otra (la posición no está en el formulario).
        if mesa.pk and mesa.en_plano and forma in Mesa.MEDIDAS and forma != mesa.forma:
            lugar = mesa.lugar_libre(forma)
            if lugar is None:
                self.add_error('forma', 'Con esta forma no hay lugar libre en el plano.')
            else:
                mesa.pos_x, mesa.pos_y = lugar
        return datos


class DatosMesaForm(forms.ModelForm):
    """Lo que se cambia de una mesa dentro de Armar salón (la forma va con botones)."""

    class Meta:
        model = Mesa
        fields = ['numero', 'capacidad', 'abierta']
        labels = {'capacidad': 'Sillas', 'abierta': 'Abierta para el servicio'}
        widgets = {
            'numero': forms.NumberInput(attrs={'class': 'form-control'}),
            'capacidad': forms.NumberInput(attrs={'class': 'form-control'}),
            'abierta': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class UbicarForm(forms.Form):
    personas = forms.IntegerField(
        label='¿Cuántas personas llegaron?',
        min_value=1,
        initial=2,
        widget=forms.NumberInput(attrs={'class': 'form-control form-control-lg'}),
    )
    sillas_extra = forms.IntegerField(
        label='Sillas extra',
        min_value=0,
        max_value=Mesa.MAX_SILLAS_EXTRA,
        initial=0,
        widget=forms.NumberInput(attrs={'class': 'form-control form-control-lg'}),
    )


class ElementoForm(forms.Form):
    tipo = forms.ChoiceField(
        label='Agregar al plano',
        choices=ElementoPlano.TIPOS,
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
