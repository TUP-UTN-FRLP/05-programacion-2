"""
Vistas de la aplicación espacios.

- Gestión (alta, edición, habilitación y baja) de espacios para Administradores
  y Superadministradores.
- Grilla de disponibilidad por espacio y franja horaria para un día dado.
"""

from datetime import date, datetime, time, timedelta
from django.contrib import messages
from django.db.models import Count, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from base.models import ConfiguracionEmpresa
from peticiones.models import Peticion
from usuarios.decorators import requiere_nivel_administrador
from .forms import EspacioTrabajoForm
from .models import EspacioTrabajo

HORA_APERTURA_POR_DEFECTO = time(8, 0)
HORA_CIERRE_POR_DEFECTO = time(20, 0)


# ---------------------------------------------------------------------------
# Gestión de espacios (Nivel 2 y Nivel 3)
# ---------------------------------------------------------------------------

@requiere_nivel_administrador
def gestion_espacios(request):
    """Listado administrativo de todos los espacios, incluidos los deshabilitados."""
    espacios = EspacioTrabajo.objects.annotate(
        total_peticiones=Count('peticiones_asociadas')
    )
    return render(request, 'espacios/gestion_espacios.html', {'espacios': espacios})


@requiere_nivel_administrador
@require_http_methods(['GET', 'POST'])
def crear_espacio(request):
    """Alta de un nuevo espacio de trabajo."""
    form = EspacioTrabajoForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        espacio = form.save()
        messages.success(request, f'El espacio {espacio.codigo} fue creado correctamente.')
        return redirect('espacios:gestion')
    return render(request, 'espacios/form_espacio.html', {'form': form, 'espacio': None})


@requiere_nivel_administrador
@require_http_methods(['GET', 'POST'])
def editar_espacio(request, espacio_id):
    """Edición de los datos de un espacio existente."""
    espacio = get_object_or_404(EspacioTrabajo, pk=espacio_id)
    form = EspacioTrabajoForm(request.POST or None, instance=espacio)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'El espacio {espacio.codigo} fue actualizado.')
        return redirect('espacios:gestion')
    return render(request, 'espacios/form_espacio.html', {'form': form, 'espacio': espacio})


@requiere_nivel_administrador
@require_http_methods(['POST'])
def alternar_disponibilidad(request, espacio_id):
    """Habilita o deshabilita un espacio para nuevas solicitudes."""
    espacio = get_object_or_404(EspacioTrabajo, pk=espacio_id)
    espacio.disponible = not espacio.disponible
    espacio.save()
    estado = 'habilitado' if espacio.disponible else 'deshabilitado'
    messages.success(request, f'El espacio {espacio.codigo} fue {estado}.')
    if not espacio.disponible:
        futuras = Peticion.reservas_futuras_activas(espacio=espacio)
        aceptadas = futuras.filter(estado=Peticion.EstadoPeticion.ACEPTADA).count()
        pendientes = futuras.filter(estado=Peticion.EstadoPeticion.PENDIENTE).count()
        if aceptadas or pendientes:
            messages.warning(
                request,
                f'El espacio {espacio.codigo} tiene {aceptadas} reserva(s) aceptada(s) y '
                f'{pendientes} pendiente(s) de hoy en adelante. Siguen vigentes: no recibirá '
                'nuevas solicitudes, pero revise esas reservas con los usuarios.'
            )
    return redirect('espacios:gestion')


@requiere_nivel_administrador
@require_http_methods(['GET', 'POST'])
def eliminar_espacio(request, espacio_id):
    """
    Elimina un espacio sin peticiones asociadas. Si tiene historial, se sugiere
    deshabilitarlo para conservar los registros.
    """
    espacio = get_object_or_404(EspacioTrabajo, pk=espacio_id)
    tiene_historial = espacio.peticiones_asociadas.exists()

    if request.method == 'POST':
        try:
            codigo = espacio.codigo
            espacio.delete()
        except ProtectedError:
            messages.error(
                request,
                f'El espacio {espacio.codigo} tiene peticiones registradas y no puede '
                'eliminarse. Puede deshabilitarlo para que no reciba nuevas solicitudes.',
            )
        else:
            messages.success(request, f'El espacio {codigo} fue eliminado.')
        return redirect('espacios:gestion')

    return render(request, 'espacios/confirmar_eliminar_espacio.html', {
        'espacio': espacio,
        'tiene_historial': tiene_historial,
    })


# ---------------------------------------------------------------------------
# Disponibilidad
# ---------------------------------------------------------------------------

def _franjas_horarias(apertura, cierre):
    """Genera las horas de inicio de cada franja de 1 hora entre apertura y cierre."""
    franjas = []
    actual = datetime.combine(date.today(), apertura)
    fin = datetime.combine(date.today(), cierre)
    while actual + timedelta(hours=1) <= fin:
        franjas.append(actual.time())
        actual += timedelta(hours=1)
    return franjas


def _fecha_consultada(request):
    """Lee ?fecha=AAAA-MM-DD; si falta o es inválida usa el día de hoy."""
    try:
        return date.fromisoformat(request.GET.get('fecha', ''))
    except ValueError:
        return timezone.localdate()


def disponibilidad(request):
    """
    Grilla de ocupación por espacio y hora para un día. Las franjas ocupadas por
    reservas aceptadas se marcan como ocupadas; las solicitadas, como pendientes.
    """
    fecha = _fecha_consultada(request)
    hoy = timezone.localdate()
    configuracion = ConfiguracionEmpresa.vigente()
    apertura = configuracion.hora_apertura if configuracion else HORA_APERTURA_POR_DEFECTO
    cierre = configuracion.hora_cierre if configuracion else HORA_CIERRE_POR_DEFECTO
    franjas = _franjas_horarias(apertura, cierre)

    espacios = list(EspacioTrabajo.objects.filter(disponible=True))
    reservas = Peticion.objects.filter(
        fecha_solicitada=fecha,
        espacio__in=espacios,
        estado__in=(Peticion.EstadoPeticion.ACEPTADA, Peticion.EstadoPeticion.PENDIENTE),
        hora_inicio__isnull=False,
        horas__isnull=False,
    ).select_related('espacio', 'solicitante')

    reservas_por_espacio = {}
    for reserva in reservas:
        reservas_por_espacio.setdefault(reserva.espacio_id, []).append(reserva)

    ahora = timezone.localtime().time()
    puede_reservar = request.user.is_authenticated and request.user.es_usuario_comun
    filas = []
    for espacio in espacios:
        celdas = []
        for inicio in franjas:
            fin = (datetime.combine(fecha, inicio) + timedelta(hours=1)).time()
            estado = 'libre'
            reserva_celda = None
            for reserva in reservas_por_espacio.get(espacio.pk, []):
                fin_reserva = reserva.hora_fin or time.max
                if reserva.hora_inicio < fin and inicio < fin_reserva:
                    if reserva.estado == Peticion.EstadoPeticion.ACEPTADA:
                        estado, reserva_celda = 'ocupado', reserva
                        break
                    estado, reserva_celda = 'pendiente', reserva
            pasado = fecha < hoy or (fecha == hoy and inicio < ahora)
            celdas.append({
                'inicio': inicio,
                'estado': estado,
                'reserva': reserva_celda,
                'pasado': pasado,
            })
        filas.append({'espacio': espacio, 'celdas': celdas})

    return render(request, 'espacios/disponibilidad.html', {
        'fecha': fecha,
        'dia_anterior': fecha - timedelta(days=1),
        'dia_siguiente': fecha + timedelta(days=1),
        'franjas': franjas,
        'filas': filas,
        'puede_reservar': puede_reservar,
        'apertura': apertura,
        'cierre': cierre,
    })
