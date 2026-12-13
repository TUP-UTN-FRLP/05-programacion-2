from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from .models import Socio, Cuota
from .validaciones import (
    validar_nombre,
    validar_dni,
    validar_monto,
    validar_fecha
)

class SocioForm(forms.ModelForm):
    """
    Formulario para el alta y edicion de socios.
    Aplicando validaciones de nombre, apellido, dni y fecha de nacimiento.    
    """

    class Meta:
        model = Socio
        fields = [
            'dni',
            'nombre',
            'apellido',
            'fecha_nacimiento',
            'email',
            'telefono',
            'activo',
        ]
        widgets = {
            'dni': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: 40123456 (sin puntos, espacios ni guiones)',
            }),
            'nombre': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nombre del socio',
            }),
            'apellido': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Apellido del socio',
            }),
            'fecha_nacimiento': forms.DateInput(format='%Y-%m-%d',
            attrs={
                'class': 'form-control',
                'placeholder': 'Ej: 1990-01-25',
                'type': 'date'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: juan@ejemplo.com'
            }),
            'telefono': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: 11-12345678'
            }),
            'activo': forms.CheckboxInput(attrs={
                'class': 'form-check-input',
            }),
        }

    def clean_dni(self):
        return validar_dni(self.cleaned_data.get('dni'))
    
    def clean_nombre(self):
        return validar_nombre(self.cleaned_data.get('nombre'))

    def clean_apellido(self):
        return validar_nombre(self.cleaned_data.get('apellido'))

    def clean_fecha_nacimiento(self):
        return validar_fecha(self.cleaned_data.get('fecha_nacimiento'))

class CuotaForm(forms.ModelForm):
    """
    Formulario para generar o editar cuotas mensuales de un socio
    """

    class Meta:
        model = Cuota
        fields = [
            'socio',
            'periodo',
            'monto',
            'fecha_vencimiento',
            'pagada',
            'fecha_pago',
        ]
        widgets = {
            'socio': forms.Select(attrs={'class': 'form-select'}),
            'periodo': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: 12/2026 o Diciembre 2026',
            }),
            'monto': forms.NumberInput(attrs={
                'class': 'form-control',
                'step': '0.01',
                'min': '0.01',
                'placeholder': 'Ej: 25000.00',
            }),
            'fecha_vencimiento': forms.DateInput(
                format='%Y-%m-%d',
                attrs={'type': 'date', 'class': 'form-control'},
            ),
            'pagada': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'fecha_pago': forms.DateInput(format='%Y-%m-%d', attrs={
                    'type': 'date',
                    'placeholder': 'Ej: 1990-01-25',
                    'class': 'form-control'
                    },
            ),
        }

    def __init__(self, *args, **kargs):
        super().__init__(*args, **kargs)
        #Muestra solo socios activos en el desplegable; al editar se conserva el socio de la cuota
        activos = Q(activo=True)
        if self.instance.pk:
            activos |= Q(pk=self.instance.socio_id)
        self.fields['socio'].queryset = Socio.objects.filter(activos)

    def clean_monto(self):
        return validar_monto(self.cleaned_data.get('monto'))

    def clean_fecha_pago(self):
        fecha = self.cleaned_data.get('fecha_pago')
        #Como fecha_pago es opcional, solo validamos si el usuario cargó una fecha
        if fecha is not None:
            return validar_fecha(fecha)
        return fecha

    def clean(self):
        """
        Validacion cruzada entre el estado 'pagada' y 'fecha_pago'
        """
        cleaned_data = super().clean()
        pagada = cleaned_data.get('pagada')
        fecha_pago = cleaned_data.get('fecha_pago')

        if pagada and not fecha_pago:
            self.add_error(
                'fecha_pago',
                ValidationError("Si la cuota está pagada, hay que ingresar la fecha de pago")
            )
        if fecha_pago and not pagada:
            self.add_error(
                'pagada',
                ValidationError("Si se ingresa fecha de pago, debe marcarse la cuota como pagada")
            )
        return cleaned_data