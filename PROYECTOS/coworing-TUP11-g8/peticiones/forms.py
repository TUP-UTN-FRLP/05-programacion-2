"""Formularios de la aplicación peticiones."""

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone
from espacios.models import EspacioTrabajo
from usuarios.models import CustomUser
from .models import Peticion

# <input type="date"> solo acepta AAAA-MM-DD; sin esto Django usa el formato
# local (dd/mm/aaaa) y el navegador muestra el campo vacío al precargarlo.
FORMATO_FECHA_HTML = '%Y-%m-%d'


class ReservaEspacioForm(forms.Form):
    """Datos necesarios para pedir el alquiler de un espacio disponible."""

    fecha_solicitada = forms.DateField(
        label='Fecha de uso',
        widget=forms.DateInput(format=FORMATO_FECHA_HTML, attrs={'class': 'form-control', 'type': 'date'}),
    )
    hora_inicio = forms.TimeField(
        label='Hora de inicio',
        widget=forms.TimeInput(attrs={'class': 'form-control', 'type': 'time', 'step': 1800}),
    )
    horas = forms.IntegerField(
        label='Duración (horas)',
        min_value=1,
        max_value=24,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'min': 1,
            'max': 24,
        }),
    )
    cantidad_personas = forms.IntegerField(
        label='Cantidad de personas',
        min_value=1,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'min': 1,
        }),
    )
    descripcion = forms.CharField(
        label='Detalles de la solicitud',
        min_length=15,
        max_length=1450,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 4,
            'placeholder': 'Motivo de la reserva y necesidades especiales.',
        }),
    )

    def __init__(self, *args, espacio, **kwargs):
        self.espacio = espacio
        super().__init__(*args, **kwargs)

    def clean_fecha_solicitada(self):
        fecha = self.cleaned_data['fecha_solicitada']
        if fecha < timezone.localdate():
            raise ValidationError('La fecha de uso no puede ser anterior a hoy.')
        return fecha

    def clean_cantidad_personas(self):
        cantidad = self.cleaned_data['cantidad_personas']
        if cantidad > self.espacio.capacidad:
            raise ValidationError(
                f'Este espacio admite hasta {self.espacio.capacidad} personas.'
            )
        return cantidad


class ReservaAdministrativaForm(forms.Form):
    """Reserva confirmada por Staff a nombre de un Usuario común."""

    solicitante = forms.ModelChoiceField(
        queryset=CustomUser.objects.none(),
        label='Usuario',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    espacio = forms.ModelChoiceField(
        queryset=EspacioTrabajo.objects.none(),
        label='Espacio',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    fecha_solicitada = forms.DateField(
        label='Fecha',
        widget=forms.DateInput(format=FORMATO_FECHA_HTML, attrs={'class': 'form-control', 'type': 'date'}),
    )
    hora_inicio = forms.TimeField(
        label='Hora de inicio',
        widget=forms.TimeInput(attrs={'class': 'form-control', 'type': 'time', 'step': 1800}),
    )
    horas = forms.IntegerField(
        label='Duración (horas)',
        min_value=1,
        max_value=24,
        widget=forms.NumberInput(attrs={
            'class': 'form-control',
            'min': 1,
            'max': 24,
        }),
    )
    cantidad_personas = forms.IntegerField(
        label='Personas',
        min_value=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': 1}),
    )
    descripcion = forms.CharField(
        label='Notas',
        min_length=15,
        max_length=1400,
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 3,
            'placeholder': 'Requerimientos o notas para la reserva.',
        }),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['solicitante'].queryset = CustomUser.objects.filter(
            nivel_jerarquia=CustomUser.NivelJerarquia.NIVEL_1_COMUN,
            is_active=True,
        ).order_by('last_name', 'first_name')
        self.fields['espacio'].queryset = EspacioTrabajo.objects.filter(
            disponible=True,
        )

    def clean_fecha_solicitada(self):
        fecha = self.cleaned_data['fecha_solicitada']
        if fecha < timezone.localdate():
            raise ValidationError('La fecha de reserva no puede ser anterior a hoy.')
        return fecha

    def clean(self):
        cleaned_data = super().clean()
        espacio = cleaned_data.get('espacio')
        cantidad = cleaned_data.get('cantidad_personas')
        if espacio and cantidad and cantidad > espacio.capacidad:
            self.add_error(
                'cantidad_personas',
                f'Este espacio admite hasta {espacio.capacidad} personas.',
            )
        return cleaned_data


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
            'hora_inicio',
            'horas',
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
            'fecha_solicitada': forms.DateInput(format=FORMATO_FECHA_HTML, attrs={
                'class': 'form-control',
                'type': 'date',
            }),
            'hora_inicio': forms.TimeInput(attrs={
                'class': 'form-control',
                'type': 'time',
                'step': 1800,
            }),
            'horas': forms.NumberInput(attrs={
                'class': 'form-control',
                'min': 1,
                'max': 24,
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
        self.fields['hora_inicio'].help_text = 'Obligatoria para reservas de un espacio.'
        self.fields['horas'].help_text = 'Obligatoria para reservas de un espacio.'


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


class FiltroPeticionesForm(forms.Form):
    """Filtros del registro de peticiones del Dashboard Administrativo."""

    estado = forms.ChoiceField(
        required=False,
        label='Estado',
        choices=[('', 'Todos los estados')] + list(Peticion.EstadoPeticion.choices),
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'}),
    )
    espacio = forms.ModelChoiceField(
        required=False,
        label='Espacio',
        queryset=EspacioTrabajo.objects.all(),
        empty_label='Todos los espacios',
        widget=forms.Select(attrs={'class': 'form-select form-select-sm'}),
    )
    desde = forms.DateField(
        required=False,
        label='Desde',
        widget=forms.DateInput(format=FORMATO_FECHA_HTML, attrs={'class': 'form-control form-control-sm', 'type': 'date'}),
    )
    hasta = forms.DateField(
        required=False,
        label='Hasta',
        widget=forms.DateInput(format=FORMATO_FECHA_HTML, attrs={'class': 'form-control form-control-sm', 'type': 'date'}),
    )
    q = forms.CharField(
        required=False,
        max_length=80,
        label='Solicitante o asunto',
        widget=forms.TextInput(attrs={
            'class': 'form-control form-control-sm',
            'placeholder': 'Nombre, usuario, DNI o asunto',
        }),
    )

    def filtrar(self, queryset):
        """Aplica al queryset los filtros válidos enviados por GET."""
        if not self.is_valid():
            return queryset
        datos = self.cleaned_data
        if datos['estado']:
            queryset = queryset.filter(estado=datos['estado'])
        if datos['espacio']:
            queryset = queryset.filter(espacio=datos['espacio'])
        if datos['desde']:
            queryset = queryset.filter(fecha_solicitada__gte=datos['desde'])
        if datos['hasta']:
            queryset = queryset.filter(fecha_solicitada__lte=datos['hasta'])
        if datos['q']:
            termino = datos['q'].strip()
            queryset = queryset.filter(
                Q(asunto__icontains=termino)
                | Q(solicitante__first_name__icontains=termino)
                | Q(solicitante__last_name__icontains=termino)
                | Q(solicitante__username__icontains=termino)
                | Q(solicitante__dni__icontains=termino)
            )
        return queryset
