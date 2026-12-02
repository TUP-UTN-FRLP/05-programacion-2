"""Formularios de la aplicación peticiones."""

from django import forms
from espacios.models import EspacioTrabajo
from .models import Peticion


class PeticionUsuarioForm(forms.ModelForm):
    """
    Formulario disponible en el Panel de Usuario Común (Nivel 1) para generar
    una nueva petición o consulta dirigida a la administración del coworking.
    """

    class Meta:
        model = Peticion
        fields = [
            'tipo',
            'espacio',
            'asunto',
            'fecha_solicitada',
            'cantidad_personas',
            'descripcion',
        ]
        widgets = {
            'tipo': forms.Select(attrs={'class': 'form-select'}),
            'espacio': forms.Select(attrs={'class': 'form-select'}),
            'asunto': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Reserva de Sala de Directorio para presentación trimestral',
            }),
            'fecha_solicitada': forms.DateInput(attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'cantidad_personas': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
                'max': 150,
            }),
            'descripcion': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': (
                    'Detalle los requerimientos de su petición o consulta '
                    '(horario estimado, equipamiento necesario, dudas sobre membresía, etc.)...'
                ),
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['espacio'].queryset = EspacioTrabajo.objects.filter(disponible=True)
        self.fields['espacio'].empty_label = '--- Sin espacio específico (Consulta general) ---'


class ResolucionPeticionForm(forms.Form):
    """Formulario para que un Administrador (Nivel 2) o Superadministrador (Nivel 3) acepte o deniegue una petición."""

    decision = forms.ChoiceField(
        choices=[
            (Peticion.EstadoPeticion.ACEPTADA, 'Aceptar Petición'),
            (Peticion.EstadoPeticion.DENEGADA, 'Denegar Petición'),
        ],
        label='Decisión administrativa',
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'})
    )
    observacion_resolucion = forms.CharField(
        max_length=300,
        required=False,
        label='Observación de resolución',
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-sm',
            'placeholder': 'Nota opcional para el solicitante...',
        })
    )
