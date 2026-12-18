from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render

from .forms import AsistenteForm
from .models import Asistente


def lista(request):
    asistentes = Asistente.objects.order_by('apellido', 'nombre')
    return render(request, 'asistentes/lista.html', {'asistentes': asistentes})


def detalle(request, pk):
    asistente = get_object_or_404(Asistente, pk=pk)
    tickets = asistente.ticket_set.select_related('evento')
    return render(request, 'asistentes/detalle.html', {
        'asistente': asistente,
        'tickets': tickets,
    })


def crear(request):
    form = AsistenteForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        asistente = form.save()
        messages.success(request, 'Asistente creado.')
        return redirect('asistentes:detalle', pk=asistente.pk)
    return render(request, 'formulario.html', {
        'form': form,
        'titulo': 'Nuevo asistente',
        'cancelar_url': 'asistentes:lista',
    })


def editar(request, pk):
    asistente = get_object_or_404(Asistente, pk=pk)
    form = AsistenteForm(request.POST or None, instance=asistente)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'Asistente modificado.')
        return redirect('asistentes:detalle', pk=asistente.pk)
    return render(request, 'formulario.html', {
        'form': form,
        'titulo': f'Editar asistente: {asistente.apellido}, {asistente.nombre}',
        'cancelar_url': 'asistentes:lista',
    })


def eliminar(request, pk):
    asistente = get_object_or_404(Asistente, pk=pk)
    if request.method == 'POST':
        try:
            asistente.delete()
        except ProtectedError:
            messages.error(request, 'No se puede eliminar: el asistente tiene entradas.')
            return redirect('asistentes:detalle', pk=pk)
        messages.success(request, 'Asistente eliminado.')
        return redirect('asistentes:lista')
    return render(request, 'confirmar_eliminar.html', {
        'objeto': asistente,
        'cancelar_url': 'asistentes:lista',
    })
