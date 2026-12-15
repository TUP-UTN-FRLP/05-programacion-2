from django.shortcuts import render

# Create your views here.
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.utils.formats import number_format

from canchas.models import Reserva
from core.auth import staff_required

from . import servicios
from .forms import AnularPagoForm, PagoForm
from .models import Pago


def pesos(valor):
    """Formato argentino para mostrar importes: $20.000,00."""
    return f'${number_format(valor, 2, force_grouping=True)}'


@staff_required
def pagos_reserva(request, reserva_id):
    reserva = get_object_or_404(
        Reserva.objects.select_related('cancha', 'cancha__deporte', 'usuario'), pk=reserva_id
    )
    resumen = servicios.resumen_de_reserva(reserva)
    pagos = reserva.pagos.select_related('registrado_por', 'anulado_por')
    return render(request, 'pagos/pagos_reserva.html', {
        'reserva': reserva,
        'resumen': resumen,
        'pagos': pagos,
        'puede_pagar': resumen['saldo'] > 0 and reserva.estado != Reserva.Estado.CANCELADA,
        'estadisticas': [
            {'etiqueta': 'Importe total', 'valor': pesos(resumen['total']), 'clase': ''},
            {'etiqueta': 'Abonado', 'valor': pesos(resumen['abonado']), 'clase': 'enabled'},
            {'etiqueta': 'Saldo pendiente', 'valor': pesos(resumen['saldo']),
             'clase': 'pending' if resumen['saldo'] > 0 else 'enabled'},
            {'etiqueta': 'Estado de pago', 'valor': resumen['estado'], 'clase': ''},
        ],
    })


@staff_required
def registrar_pago(request, reserva_id):
    reserva = get_object_or_404(Reserva.objects.select_related('cancha'), pk=reserva_id)
    resumen = servicios.resumen_de_reserva(reserva)
    form = PagoForm(request.POST or None, initial={'importe': resumen['saldo']})

    if request.method == 'POST' and form.is_valid():
        try:
            servicios.registrar_pago(
                reserva,
                importe=form.cleaned_data['importe'],
                medio_pago=form.cleaned_data['medio_pago'],
                usuario=request.user,
                fecha=form.cleaned_data['fecha'],
                observacion=form.cleaned_data['observacion'],
            )
        except ValueError as error:
            form.add_error('importe', str(error))
        else:
            messages.success(request, 'El pago se registró correctamente.')
            return redirect('pagos:reserva', reserva_id=reserva.pk)

    return render(request, 'pagos/pago_form.html', {
        'form': form,
        'reserva': reserva,
        'resumen': resumen,
    })


@staff_required
def anular_pago(request, pago_id):
    pago = get_object_or_404(Pago.objects.select_related('reserva'), pk=pago_id)
    form = AnularPagoForm(request.POST or None)

    if request.method == 'POST' and form.is_valid():
        try:
            servicios.anular_pago(pago, form.cleaned_data['motivo'], request.user)
        except ValueError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, 'El pago fue anulado. Sigue visible en el historial.')
        return redirect('pagos:reserva', reserva_id=pago.reserva_id)

    return render(request, 'pagos/anular_pago.html', {'pago': pago, 'form': form})


@staff_required
def caja(request):
    fecha = parse_date(request.GET.get('fecha', '')) or timezone.localdate()
    resumen = servicios.resumen_caja(fecha)
    return render(request, 'pagos/caja.html', {
        'resumen': resumen,
        'fecha': fecha,
        'estadisticas': [
            {'etiqueta': 'Total cobrado', 'valor': pesos(resumen['total']), 'clase': 'enabled'},
            {'etiqueta': 'Pagos del día', 'valor': resumen['cantidad'], 'clase': ''},
        ],
    })