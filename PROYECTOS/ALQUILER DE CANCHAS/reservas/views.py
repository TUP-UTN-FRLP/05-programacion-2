from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render

from canchas.models import Cancha, Deporte, Reserva
from usuarios.models import Usuario
from core.auth import staff_required
from .forms import ReservaForm


def disponibilidad(request):
    deportes = Deporte.objects.all()
    canchas = Cancha.objects.filter(estado=Cancha.Estado.HABILITADA).select_related('deporte')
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

    return render(request, 'reservas/disponibilidad.html', {
        'deportes': deportes,
        'canchas': canchas,
        'reservas': reservas,
        'filtros': {'deporte': deporte_id or '', 'cancha': cancha_id or '', 'fecha': fecha or ''},
    })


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
        reserva.usuario = request.user
        reserva.cliente = str(request.user)
        reserva.save()
        messages.success(request, 'Tu reserva fue registrada correctamente.')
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
