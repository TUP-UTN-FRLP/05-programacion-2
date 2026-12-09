from datetime import date
from django import forms
from django.core.exceptions import ValidationError
from usuarios.models import Comprador
from .models import Edificio, Unidad


class EdificioForm(forms.ModelForm):
    """
    Formulario para dar de alta o editar un Edificio.
    Usa `required_css_class = 'required'` para marcar los campos obligatorios con (*).
    """
    required_css_class = 'required'

    class Meta:
        model = Edificio
        fields = ['nombre', 'ubicacion', 'entrega_estimada']
        widgets = {
            'nombre': forms.TextInput(attrs={'placeholder': 'Ej. Edificio Confluencia'}),
            'ubicacion': forms.TextInput(attrs={'placeholder': 'Ej. Santa Fe 640, Neuquén'}),
            'entrega_estimada': forms.TextInput(attrs={'placeholder': 'Ej. Diciembre 2027'}),
        }

    def clean(self):
        cleaned = super().clean()
        if self.instance.pk and self.instance.es_archivado:
            raise ValidationError('No se puede editar un edificio Archivado.')
        return cleaned


class UnidadForm(forms.ModelForm):
    """
    Formulario para dar de alta o editar una Unidad funcional.
    - Excluye edificios archivados del selector.
    - Si la unidad ya tiene contrato cerrado, bloquea sus datos estructurales y financieros.
    """
    required_css_class = 'required'

    class Meta:
        model = Unidad
        fields = [
            'edificio', 'piso', 'depto', 'tipologia',
            'superficie_cubierta', 'superficie_balcon', 'plano_imagen',
            'precio_usd', 'anticipo_pct', 'cuotas_totales', 'fecha_inicio_pagos',
        ]
        widgets = {
            'piso': forms.NumberInput(attrs={'placeholder': 'Ej. 4', 'min': 0}),
            'depto': forms.TextInput(attrs={'placeholder': 'Ej. B'}),
            'tipologia': forms.TextInput(attrs={'placeholder': 'Ej. 2 ambientes con balcón'}),
            'superficie_cubierta': forms.NumberInput(attrs={'placeholder': 'Ej. 60', 'min': 1}),
            'superficie_balcon': forms.NumberInput(attrs={'placeholder': 'Ej. 5 (opcional)', 'min': 0}),
            'precio_usd': forms.NumberInput(attrs={'placeholder': 'Ej. 96000', 'min': 1000}),
            'anticipo_pct': forms.NumberInput(attrs={'placeholder': 'Ej. 30', 'min': 0, 'max': 90}),
            'cuotas_totales': forms.NumberInput(attrs={'placeholder': 'Ej. 48', 'min': 1}),
            'fecha_inicio_pagos': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['edificio'].queryset = Edificio.objects.exclude(estado=Edificio.ESTADO_ARCHIVADO)
        if self.instance.pk and self.instance.tiene_contrato:
            campos_bloqueados = (
                'edificio', 'piso', 'depto', 'superficie_cubierta', 'superficie_balcon',
                'precio_usd', 'anticipo_pct', 'cuotas_totales', 'fecha_inicio_pagos',
            )
            for campo in campos_bloqueados:
                self.fields[campo].disabled = True

    def clean_depto(self):
        return self.cleaned_data['depto'].strip().upper()


class ContratoForm(forms.ModelForm):
    """
    Formulario para adjudicar una unidad disponible a un Comprador y cerrar el contrato.
    Exige `fecha_inicio_pagos` en formato calendario sin fecha precargada.
    """
    required_css_class = 'required'

    comprador = forms.ModelChoiceField(
        queryset=Comprador.objects.all(),
        label='Comprador titular',
        empty_label='Seleccioná un comprador...',
    )

    class Meta:
        model = Unidad
        fields = ['comprador', 'precio_usd', 'anticipo_pct', 'cuotas_totales', 'fecha_inicio_pagos']
        widgets = {
            'precio_usd': forms.NumberInput(attrs={'placeholder': 'Ej. 96000', 'min': 1000}),
            'anticipo_pct': forms.NumberInput(attrs={'placeholder': 'Ej. 30', 'min': 0, 'max': 90}),
            'cuotas_totales': forms.NumberInput(attrs={'placeholder': 'Ej. 48', 'min': 1}),
            'fecha_inicio_pagos': forms.DateInput(attrs={'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._ya_tiene_contrato = bool(self.instance.pk and self.instance.tiene_contrato)
        self.fields['fecha_inicio_pagos'].required = True

    def clean(self):
        cleaned = super().clean()
        if self.instance.edificio.es_archivado:
            raise ValidationError('No se puede cerrar contrato en un edificio Archivado.')
        if self._ya_tiene_contrato:
            raise ValidationError('Esta unidad ya posee un contrato cerrado e inmutable.')
        return cleaned


class AvanceUnidadForm(forms.ModelForm):
    """
    Formulario para certificar el avance físico de una unidad en sus 4 rubros.
    Impide bajar porcentajes ya certificados y exige fecha de certificado.
    """
    required_css_class = 'required'
    fecha_certificado = forms.DateField(
        label='Fecha del certificado',
        initial=date.today,
        widget=forms.DateInput(attrs={'type': 'date'}),
    )

    class Meta:
        model = Unidad
        fields = ['av_obra_gris', 'av_instalaciones', 'av_interior', 'av_terminaciones']

    def clean(self):
        cleaned = super().clean()
        if self.instance.edificio.es_archivado:
            raise ValidationError('No se puede certificar avance en un edificio Archivado.')
        for campo, etiqueta in [
            ('av_obra_gris', 'Obra gris'),
            ('av_instalaciones', 'Instalaciones'),
            ('av_interior', 'Interior'),
            ('av_terminaciones', 'Terminaciones'),
        ]:
            nuevo, actual = cleaned.get(campo), getattr(self.instance, campo)
            if nuevo is not None and nuevo < actual:
                self.add_error(campo, f'{etiqueta} no puede bajar del {actual}% ya certificado.')
        return cleaned