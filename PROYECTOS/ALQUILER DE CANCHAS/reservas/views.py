from datetime import time, timedelta

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date

from canchas.models import Cancha, Deporte, Reserva
from usuarios.models import Usuario
from core.auth import staff_required
from .forms import ReservaForm


HORA_APERTURA = 8
HORA_CIERRE = 23


def _franjas_horarias():
    return [
        {'inicio': time(hour=hora), 'fin': time(hour=hora + 1)}
        for hora in range(HORA_APERTURA, HORA_CIERRE)
    ]


def _estado_visual_reserva(reserva, fecha, ahora):
    if fecha < ahora.date() or (fecha == ahora.date() and reserva.hora_fin <= ahora.time()):
        return 'finalizada', 'Finalizada'
    if fecha == ahora.date() and reserva.hora_inicio <= ahora.time() < reserva.hora_fin:
        return 'en-juego', 'En juego'
    return 'reservada', 'Reservada'


def disponibilidad(request):
    deportes = Deporte.objects.all()
    canchas_habilitadas = Cancha.objects.filter(
        estado=Cancha.Estado.HABILITADA
    ).select_related('deporte')
    canchas = canchas_habilitadas
    reservas = Reserva.objects.filter(estado__in=[Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA])

    deporte_id = request.GET.get('deporte')
    cancha_id = request.GET.get('cancha')
    fecha = request.GET.get('fecha')

    if deporte_id:
        canchas = canchas.filter(deporte_id=deporte_id)
    if cancha_id:
        canchas = canchas.filter(pk=cancha_id)
    if fecha:
        reservas = reservas.filter(fecha=fecha)

    disponibilidad = []
    if fecha:
        reservas_por_cancha = {}
        for reserva in reservas:
            reservas_por_cancha.setdefault(reserva.cancha_id, []).append(reserva)

        for cancha in canchas:
            franjas = []
            for franja in _franjas_horarias():
                inicio = franja['inicio']
                fin = franja['fin']
                ocupada = any(
                    reserva.hora_inicio < fin and reserva.hora_fin > inicio
                    for reserva in reservas_por_cancha.get(cancha.pk, [])
                )
                franjas.append({
                    'inicio': inicio,
                    'fin': fin,
                    'ocupada': ocupada,
                })
            disponibilidad.append({'cancha': cancha, 'franjas': franjas})

    return render(request, 'reservas/disponibilidad.html', {
        'deportes': deportes,
        'canchas': canchas,
        # El selector necesita conocer todas las canchas habilitadas para poder
        # limitar sus opciones al deporte elegido antes de enviar el formulario.
        'canchas_habilitadas': canchas_habilitadas,
        'reservas': reservas,
        'disponibilidad': disponibilidad,
        'filtros': {'deporte': deporte_id or '', 'cancha': cancha_id or '', 'fecha': fecha or ''},
    })


@staff_required
def agenda(request):
    fecha = parse_date(request.GET.get('fecha', '')) or timezone.localdate()
    deporte_id = request.GET.get('deporte', '')
    cancha_id = request.GET.get('cancha', '')
    busqueda_cliente = request.GET.get('cliente', '').strip()
    franjas = _franjas_horarias()

    canchas = Cancha.objects.select_related('deporte').order_by('nombre')
    if deporte_id:
        canchas = canchas.filter(deporte_id=deporte_id)
    if cancha_id:
        canchas = canchas.filter(pk=cancha_id)

    reservas = Reserva.objects.filter(
        fecha=fecha,
        estado__in=[Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA],
    ).select_related('cancha', 'cancha__deporte', 'usuario')

    if busqueda_cliente:
        reservas_del_cliente = reservas.filter(
            Q(cliente__icontains=busqueda_cliente)
            | Q(usuario__nombre__icontains=busqueda_cliente)
            | Q(usuario__apellido__icontains=busqueda_cliente)
            | Q(usuario__email__icontains=busqueda_cliente)
        )
        canchas = canchas.filter(pk__in=reservas_del_cliente.values('cancha_id'))

    reservas_por_cancha = {}
    for reserva in reservas:
        reservas_por_cancha.setdefault(reserva.cancha_id, []).append(reserva)

    ahora = timezone.localtime()
    agenda_filas = []
    for cancha in canchas:
        if cancha.estado != Cancha.Estado.HABILITADA:
            agenda_filas.append({
                'cancha': cancha,
                'bloques': [{'tipo': 'no-habilitada', 'etiqueta': 'Cancha no habilitada', 'span': len(franjas)}],
            })
            continue

        bloques = []
        indice = 0
        reservas_cancha = reservas_por_cancha.get(cancha.pk, [])
        while indice < len(franjas):
            franja = franjas[indice]
            reserva = next(
                (
                    item for item in reservas_cancha
                    if item.hora_inicio < franja['fin'] and item.hora_fin > franja['inicio']
                ),
                None,
            )
            if reserva:
                span = 1
                while indice + span < len(franjas):
                    siguiente = franjas[indice + span]
                    if not (reserva.hora_inicio < siguiente['fin'] and reserva.hora_fin > siguiente['inicio']):
                        break
                    span += 1
                tipo, etiqueta = _estado_visual_reserva(reserva, fecha, ahora)
                duracion_minutos = (
                    (reserva.hora_fin.hour * 60 + reserva.hora_fin.minute)
                    - (reserva.hora_inicio.hour * 60 + reserva.hora_inicio.minute)
                )
                bloques.append({
                    'tipo': tipo,
                    'etiqueta': etiqueta,
                    'span': span,
                    'reserva': reserva,
                    'importe': cancha.precio_hora * duracion_minutos / 60,
                })
                indice += span
                continue

            vencida = fecha < ahora.date() or (
                fecha == ahora.date() and franja['fin'] <= ahora.time()
            )
            bloques.append({
                'tipo': 'vencida' if vencida else 'disponible',
                'etiqueta': 'Horario vencido' if vencida else 'Disponible',
                'span': 1,
                'inicio': franja['inicio'],
                'fin': franja['fin'],
            })
            indice += 1
        agenda_filas.append({'cancha': cancha, 'bloques': bloques})

    contexto = {
        'agenda_filas': agenda_filas,
        'franjas': franjas,
        'deportes': Deporte.objects.all(),
        'canchas_filtro': Cancha.objects.select_related('deporte').order_by('nombre'),
        'filtros': {
            'fecha': fecha.isoformat(),
            'deporte': deporte_id,
            'cancha': cancha_id,
            'cliente': busqueda_cliente,
        },
        'fecha_anterior': (fecha - timedelta(days=1)).isoformat(),
        'fecha_siguiente': (fecha + timedelta(days=1)).isoformat(),
        'fecha_hoy': timezone.localdate().isoformat(),
        'fecha_consulta': fecha,
    }
    if fecha == ahora.date() and HORA_APERTURA <= ahora.hour < HORA_CIERRE:
        minutos_desde_apertura = (ahora.hour - HORA_APERTURA) * 60 + ahora.minute
        # La matriz tiene una primera columna fija de 170 px y quince columnas
        # horarias de 86 px como mínimo.
        contexto['posicion_hora_actual'] = (
            (170 + minutos_desde_apertura / 60 * 86) / (170 + 15 * 86) * 100
        )

    return render(request, 'reservas/agenda.html', contexto)


@login_required(login_url='/ingresar/')
def crear_reserva(request):
    seleccion = {
        'cancha': request.GET.get('cancha', ''),
        'deporte': request.GET.get('deporte', ''),
        'fecha': request.GET.get('fecha', ''),
        'hora_inicio': request.GET.get('hora_inicio', ''),
        'hora_fin': request.GET.get('hora_fin', ''),
    }
    form = ReservaForm(request.POST or None, initial=seleccion)
    if request.method == 'POST' and form.is_valid():
        reserva = form.save(commit=False)

        # Bloquea la cancha durante la comprobación final: evita que dos
        # solicitudes simultáneas creen reservas superpuestas.
        with transaction.atomic():
            Cancha.objects.select_for_update().get(pk=reserva.cancha_id)
            existe_solapamiento = Reserva.objects.filter(
                cancha_id=reserva.cancha_id,
                fecha=reserva.fecha,
                estado__in=[Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA],
                hora_inicio__lt=reserva.hora_fin,
                hora_fin__gt=reserva.hora_inicio,
            ).exists()

            if existe_solapamiento:
                form.add_error(
                    None,
                    'Ese horario acaba de ser reservado. Elegí otra franja disponible.',
                )
            else:
                reserva.usuario = request.user
                reserva.cliente = str(request.user)
                reserva.estado = Reserva.Estado.CONFIRMADA
                reserva.save()
                messages.success(request, 'Tu reserva fue confirmada correctamente.')
                return redirect('reservas:mias')

    return render(request, 'reservas/reserva_form.html', {
        'form': form,
        'titulo': 'Reservá tu cancha',
    })


@login_required(login_url='/ingresar/')
def mis_reservas(request):
    reservas = Reserva.objects.select_related('cancha', 'cancha__deporte')
    if not request.user.is_staff:
        reservas = reservas.filter(usuario=request.user)
    return render(request, 'reservas/mis_reservas.html', {'reservas': reservas})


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
        return redirect('reservas:mias')
    return render(request, 'reservas/cancelar_reserva.html', {'reserva': reserva})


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
