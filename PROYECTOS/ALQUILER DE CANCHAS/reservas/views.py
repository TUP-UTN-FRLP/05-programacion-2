from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from datetime import datetime, timedelta
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from canchas.models import Cancha, Deporte, Reserva
from usuarios.models import Usuario
from core.auth import staff_required
from .forms import ReservaForm
from .servicios import (
    ESTADOS_OCUPADOS, HORA_APERTURA, HORA_CIERRE,
    crear_reserva as crear_reserva_servicio,
    confirmar_reserva as confirmar_reserva_servicio,
)


def disponibilidad(request):
    deportes = Deporte.objects.all()
    canchas = Cancha.objects.filter(estado=Cancha.Estado.HABILITADA).select_related('deporte')
    reservas = Reserva.objects.filter(estado__in=ESTADOS_OCUPADOS).select_related('usuario')

    deporte_id = request.GET.get('deporte')
    cancha_id = request.GET.get('cancha')
    fecha = request.GET.get('fecha')

    if deporte_id:
        canchas = canchas.filter(deporte_id=deporte_id)
    if cancha_id:
        canchas = canchas.filter(pk=cancha_id)
    try:
        fecha_consulta = datetime.strptime(fecha, '%Y-%m-%d').date() if fecha else timezone.localdate()
    except ValueError:
        fecha_consulta = timezone.localdate()
    reservas = reservas.filter(fecha=fecha_consulta)

    horas = []
    cursor = datetime.combine(fecha_consulta, HORA_APERTURA)
    cierre = datetime.combine(fecha_consulta, HORA_CIERRE)
    while cursor < cierre:
        horas.append(cursor.time())
        cursor += timedelta(hours=1)

    return render(request, 'reservas/disponibilidad.html', {
        'deportes': deportes,
        'canchas': canchas,
        'reservas': reservas,
        'filtros': {'deporte': deporte_id or '', 'cancha': cancha_id or '', 'fecha': fecha_consulta.isoformat()},
        'horas': horas, 'hoy': timezone.localdate(),
        'dia_anterior': fecha_consulta - timedelta(days=1),
        'dia_siguiente': fecha_consulta + timedelta(days=1),
    })


@login_required(login_url='/ingresar/')
def crear_reserva(request):
    datos_seleccion = request.POST if request.method == 'POST' else request.GET
    seleccion = {
        'cancha': datos_seleccion.get('cancha', ''),
        'deporte': datos_seleccion.get('deporte', ''),
        'fecha': datos_seleccion.get('fecha', ''),
        'hora_inicio': datos_seleccion.get('hora_inicio', ''),
        'hora_fin': datos_seleccion.get('hora_fin', ''),
    }
    cancha_seleccionada = None
    if seleccion['cancha']:
        cancha_seleccionada = Cancha.objects.filter(
            pk=seleccion['cancha'], estado=Cancha.Estado.HABILITADA
        ).select_related('deporte').first()
        if cancha_seleccionada and not seleccion['deporte']:
            seleccion['deporte'] = str(cancha_seleccionada.deporte_id)

    resumen = None
    if cancha_seleccionada and seleccion['fecha'] and seleccion['hora_inicio'] and seleccion['hora_fin']:
        try:
            fecha_reserva = datetime.strptime(seleccion['fecha'], '%Y-%m-%d').date()
            inicio = datetime.strptime(seleccion['hora_inicio'], '%H:%M').time()
            fin = datetime.strptime(seleccion['hora_fin'], '%H:%M').time()
            duracion = (datetime.combine(fecha_reserva, fin) - datetime.combine(fecha_reserva, inicio)).seconds // 3600
            if (
                fecha_reserva < timezone.localdate() or inicio < HORA_APERTURA
                or fin > HORA_CIERRE or fin <= inicio or duracion not in (1, 2, 3)
            ):
                raise ValueError
            resumen = {
                'cancha': cancha_seleccionada, 'fecha': fecha_reserva,
                'inicio': inicio, 'fin': fin, 'duracion': duracion,
                'precio_hora': cancha_seleccionada.precio_hora,
                'total': cancha_seleccionada.precio_hora * duracion,
            }
        except ValueError:
            pass

    if request.method == 'GET' and resumen is None:
        messages.info(request, 'Elegí una cancha, fecha y horario en la grilla para continuar.')
        return redirect('reservas:disponibilidad')

    form = ReservaForm(request.POST or None, initial=seleccion, es_staff=request.user.is_staff)
    if request.method == 'POST' and form.is_valid():
        usuario = form.cleaned_data['usuario'] if request.user.is_staff else request.user
        try:
            reserva = crear_reserva_servicio(
                cancha=form.cleaned_data['cancha'], usuario=usuario,
                fecha=form.cleaned_data['fecha'], hora_inicio=form.cleaned_data['hora_inicio'],
                hora_fin=form.cleaned_data['hora_fin'],
                estado=Reserva.Estado.CONFIRMADA if request.user.is_staff else Reserva.Estado.PENDIENTE,
            )
        except ValidationError as exc:
            form.add_error(None, exc)
            return render(request, 'reservas/reserva_form.html', {
                'form': form, 'titulo': 'Confirmar reserva', 'resumen': resumen,
            })
        messages.success(request, 'Tu reserva fue registrada correctamente.')
        return redirect('reservas:todas' if request.user.is_staff else 'reservas:mias')

    return render(request, 'reservas/reserva_form.html', {
        'form': form,
        'titulo': 'Reservá tu cancha',
        'resumen': resumen,
    })


@login_required(login_url='/ingresar/')
def mis_reservas(request):
    reservas = Reserva.objects.select_related('cancha', 'cancha__deporte')
    if not request.user.is_staff:
        reservas = reservas.filter(usuario=request.user)
    hoy = timezone.localdate()
    return render(request, 'reservas/mis_reservas.html', {
        'reservas': reservas,
        'proximas': reservas.filter(fecha__gte=hoy).exclude(estado=Reserva.Estado.CANCELADA),
        'anteriores': reservas.filter(fecha__lt=hoy).exclude(estado=Reserva.Estado.CANCELADA),
        'canceladas': reservas.filter(estado=Reserva.Estado.CANCELADA),
    })


@login_required(login_url='/ingresar/')
def cancelar_reserva(request, pk):
    filtros = {'pk': pk}
    if not request.user.is_staff:
        filtros['usuario'] = request.user
    reserva = get_object_or_404(Reserva, **filtros)
    if request.method == 'POST':
        reserva.estado = Reserva.Estado.CANCELADA
        reserva.save(update_fields=['estado'])
        messages.success(request, 'La reserva fue cancelada.')
        if request.user.is_staff and request.POST.get('next') == 'pendientes':
            return redirect('reservas:pendientes')
        return redirect('reservas:todas' if request.user.is_staff else 'reservas:mias')
    return render(request, 'reservas/cancelar_reserva.html', {'reserva': reserva})


@staff_required
@require_POST
def confirmar_reserva(request, pk):
    try:
        reserva = confirmar_reserva_servicio(reserva_id=pk)
    except Reserva.DoesNotExist:
        messages.error(request, 'La reserva no existe.')
    except ValidationError as exc:
        messages.error(request, exc.messages[0])
    else:
        messages.success(request, f'La reserva #{reserva.pk} fue confirmada.')
    return redirect(
        'reservas:pendientes' if request.POST.get('next') == 'pendientes' else 'reservas:todas'
    )


@staff_required
def pendientes_confirmacion(request):
    reservas = Reserva.objects.filter(estado=Reserva.Estado.PENDIENTE).select_related(
        'usuario', 'cancha', 'cancha__deporte'
    )
    return render(request, 'reservas/pendientes_confirmacion.html', {'reservas': reservas})


@staff_required
def todas_reservas(request):
    reservas = Reserva.objects.select_related('usuario', 'cancha', 'cancha__deporte')
    usuario_id = request.GET.get('usuario', '')
    cancha_id = request.GET.get('cancha', '')
    deporte_id = request.GET.get('deporte', '')
    fecha_desde = request.GET.get('fecha_desde', '')
    fecha_hasta = request.GET.get('fecha_hasta', '')
    estado = request.GET.get('estado', '')
    if usuario_id:
        reservas = reservas.filter(usuario_id=usuario_id)
    if cancha_id:
        reservas = reservas.filter(cancha_id=cancha_id)
    if deporte_id:
        reservas = reservas.filter(cancha__deporte_id=deporte_id)
    if fecha_desde:
        reservas = reservas.filter(fecha__gte=fecha_desde)
    if fecha_hasta:
        reservas = reservas.filter(fecha__lte=fecha_hasta)
    if estado in Reserva.Estado.values:
        reservas = reservas.filter(estado=estado)

    pagina = Paginator(reservas, 10).get_page(request.GET.get('page'))
    return render(request, 'reservas/todas_reservas.html', {
        'reservas': pagina,
        'page_obj': pagina,
        'usuario_filtrado': usuario_id,
        'canchas': Cancha.objects.select_related('deporte'),
        'deportes': Deporte.objects.all(),
        'usuarios': Usuario.objects.order_by('apellido', 'nombre'),
        'estados': Reserva.Estado.choices,
        'filtros': {
            'usuario': usuario_id, 'cancha': cancha_id, 'deporte': deporte_id,
            'fecha_desde': fecha_desde, 'fecha_hasta': fecha_hasta, 'estado': estado,
        },
        'estadisticas': [
            {'etiqueta': 'Total de reservas', 'valor': Reserva.objects.count(), 'clase': ''},
            {'etiqueta': 'Reservas pendientes', 'valor': Reserva.objects.filter(estado=Reserva.Estado.PENDIENTE).count(), 'clase': 'pending'},
            {'etiqueta': 'Reservas confirmadas', 'valor': Reserva.objects.filter(estado=Reserva.Estado.CONFIRMADA).count(), 'clase': 'enabled'},
            {'etiqueta': 'Reservas canceladas', 'valor': Reserva.objects.filter(estado=Reserva.Estado.CANCELADA).count(), 'clase': 'disabled'},
        ],
    })
