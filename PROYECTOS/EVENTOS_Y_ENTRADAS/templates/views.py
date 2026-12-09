from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CompraForm, ValidacionForm
from .models import Ticket
from .servicios import validar_entrada, vender_entrada


def lista(request):
    tickets = Ticket.objects.select_related('asistente', 'evento').order_by('-id')
    return render(request, 'tickets/lista.html', {'tickets': tickets})


def detalle(request, pk):
    ticket = get_object_or_404(
        Ticket.objects.select_related('asistente', 'evento'), pk=pk
    )
    return render(request, 'tickets/detalle.html', {'ticket': ticket})


def comprar(request):
    form = CompraForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            ticket = vender_entrada(
                form.cleaned_data['asistente'],
                form.cleaned_data['evento'],
            )
        except ValidationError as e:
            messages.error(request, ' '.join(e.messages))
        else:
            messages.success(request, f'Entrada vendida. Código: {ticket.codigo}')
            return redirect('tickets:detalle', pk=ticket.pk)
    return render(request, 'formulario.html', {
        'form': form,
        'titulo': 'Comprar entrada',
        'boton': 'Comprar',
        'cancelar_url': 'tickets:lista',
    })
