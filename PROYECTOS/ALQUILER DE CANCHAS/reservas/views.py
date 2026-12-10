from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from canchas.models import Cancha, Deporte, Reserva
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
    reservas = Reserva.objects.select_related('usuario', 'cancha', 'cancha__deporte').all()
    usuario_id = request.GET.get('usuario')
    if usuario_id:
        reservas = reservas.filter(usuario_id=usuario_id)
    return render(request, 'reservas/todas_reservas.html', {
        'reservas': reservas,
        'usuario_filtrado': usuario_id,
    })
