"""Formularios de la aplicación peticiones."""

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.utils import timezone
from espacios.models import EspacioTrabajo
from usuarios.models import CustomUser
from base.models import ConfiguracionEmpresa
from .models import Peticion
from .validadores import validar_horario_dentro_de_atencion

# <input type="date"> solo acepta AAAA-MM-DD; sin esto Django usa el formato
# local (dd/mm/aaaa) y el navegador muestra el campo vacío al precargarlo.
FORMATO_FECHA_HTML = '%Y-%m-%d'

MENSAJE_HORA_PASADA = 'La hora de inicio ya pasó para el día de hoy.'


def horario_ya_paso(fecha, hora_inicio):
    """True si la fecha es hoy y la hora de inicio ya pasó (o es anterior a hoy)."""
    ahora = timezone.localtime()
    if fecha != ahora.date():
        return fecha < ahora.date()
    return hora_inicio <= ahora.time().replace(second=0, microsecond=0)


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

    def clean(self):
        cleaned_data = super().clean()
        fecha = cleaned_data.get('fecha_solicitada')
        hora_inicio = cleaned_data.get('hora_inicio')
        if fecha and hora_inicio and horario_ya_paso(fecha, hora_inicio):
            self.add_error('hora_inicio', MENSAJE_HORA_PASADA)
        return cleaned_data


class BusquedaEspaciosForm(forms.Form):
    """
    Primer paso de la reserva (regla 6 de cátedra): fecha, horario y cantidad
    de personas. Con estos datos se listan solo los espacios que sirven.
    """

    fecha_solicitada = forms.DateField(
        label='Fecha de uso',
        widget=forms.DateInput(format=FORMATO_FECHA_HTML, attrs={'class': 'form-control', 'type': 'date'}),
    )
    hora_inicio = forms.TimeField(
        label='Hora de inicio',
        widget=forms.TimeInput(format='%H:%M', attrs={'class': 'form-control', 'type': 'time', 'step': 1800}),
    )
    horas = forms.IntegerField(
        label='Duración (horas)',
        min_value=1,
        max_value=24,
        initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 24}),
    )
    cantidad_personas = forms.IntegerField(
        label='Cantidad de personas',
        min_value=1,
        max_value=150,
        initial=1,
        widget=forms.NumberInput(attrs={'class': 'form-control', 'min': 1, 'max': 150}),
    )

    def clean_fecha_solicitada(self):
        fecha = self.cleaned_data['fecha_solicitada']
        if fecha < timezone.localdate():
            raise ValidationError('La fecha de uso no puede ser anterior a hoy.')
        return fecha

    def clean(self):
        cleaned_data = super().clean()
        fecha = cleaned_data.get('fecha_solicitada')
        hora_inicio = cleaned_data.get('hora_inicio')
        horas = cleaned_data.get('horas')
        if not (fecha and hora_inicio and horas):
            return cleaned_data

        if horario_ya_paso(fecha, hora_inicio):
            self.add_error('hora_inicio', MENSAJE_HORA_PASADA)
            return cleaned_data
        franja = Peticion(fecha_solicitada=fecha, hora_inicio=hora_inicio, horas=horas)
        try:
            validar_horario_dentro_de_atencion(
                hora_inicio, franja.hora_fin, ConfiguracionEmpresa.vigente()
            )
        except ValidationError as exc:
            self.add_error(None, exc)
        return cleaned_data

    def buscar(self):
        """Espacios libres para los datos validados del formulario."""
        datos = self.cleaned_data
        return Peticion.buscar_espacios_libres(
            datos['fecha_solicitada'],
            datos['hora_inicio'],
            datos['horas'],
            datos['cantidad_personas'],
        )


class ReservaAdministrativaForm(forms.Form):
    """Reserva confirmada por Staff a nombre de un Usuario común."""

    solicitante = forms.ModelChoiceField(
        queryset=CustomUser.objects.none(),
        label='Usuario',
        empty_label='Seleccione un usuario',
        widget=forms.Select(attrs={'class': 'form-select'}),
    )
    espacio = forms.ModelChoiceField(
        queryset=EspacioTrabajo.objects.none(),
        label='Espacio',
        empty_label='Seleccione un espacio',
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
        fecha = cleaned_data.get('fecha_solicitada')
        hora_inicio = cleaned_data.get('hora_inicio')
        if fecha and hora_inicio and horario_ya_paso(fecha, hora_inicio):
            self.add_error('hora_inicio', MENSAJE_HORA_PASADA)
        return cleaned_data


class ConsultaUsuarioForm(forms.ModelForm):
    """
    Formulario del panel del Usuario para enviar una consulta a la administración.

    Regla 6 de cátedra: no hay categorías de petición. Las reservas de espacios
    se piden por su propio flujo (`peticiones:solicitar_reserva`), así que este
    formulario genera siempre una Consulta, sin espacio ni horario.
    """

    class Meta:
        model = Peticion
        fields = ['asunto', 'descripcion']
        labels = {
            'asunto': 'Asunto',
            'descripcion': 'Detalle de la consulta',
        }
        widgets = {
            'asunto': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Planes mensuales para un equipo de 6 personas',
            }),
            'descripcion': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 5,
                'placeholder': 'Escriba su consulta para la administración del coworking.',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Se fija antes de validar: el modelo valida la coherencia según el tipo
        # y el tipo por defecto del campo es Reserva de espacio.
        self.instance.tipo = Peticion.TipoPeticion.CONSULTA_GENERAL
        self.instance.espacio = None
        self.instance.hora_inicio = None
        self.instance.horas = None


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


class RespuestaConsultaForm(forms.Form):
    """Respuesta de un Administrador o Superadministrador a una consulta de un usuario."""

    respuesta = forms.CharField(
        label='Respuesta',
        min_length=5,
        max_length=1500,
        widget=forms.Textarea(attrs={
            'class': 'form-control form-control-sm',
            'rows': 3,
            'placeholder': 'Escriba la respuesta para el usuario...',
        }),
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
