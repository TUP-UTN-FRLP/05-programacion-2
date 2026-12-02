from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from .forms import DeporteForm
from .models import Deporte


def deporte_lista(request):
    deportes = Deporte.objects.all()
    return render(request, 'canchas/deporte_lista.html', {'deportes': deportes})


def deporte_detalle(request, pk):
    deporte = get_object_or_404(Deporte, pk=pk)
    return render(request, 'canchas/deporte_detalle.html', {'deporte': deporte})


def deporte_crear(request):
    if request.method == 'POST':
        form = DeporteForm(request.POST)
        if form.is_valid():
            deporte = form.save()
            messages.success(request, f'Deporte "{deporte}" creado.')
            return redirect('canchas:deporte_lista')
    else:
        form = DeporteForm()
    return render(request, 'canchas/deporte_form.html', {
        'form': form,
        'titulo': 'Nuevo deporte',
        'boton': 'Registrar deporte',
    })


def deporte_editar(request, pk):
    deporte = get_object_or_404(Deporte, pk=pk)
    if request.method == 'POST':
        form = DeporteForm(request.POST, instance=deporte)
        if form.is_valid():
            form.save()
            messages.success(request, f'Deporte "{deporte}" modificado.')
            return redirect('canchas:deporte_detalle', pk=deporte.pk)
    else:
        form = DeporteForm(instance=deporte)
    return render(request, 'canchas/deporte_form.html', {
        'form': form,
        'titulo': 'Editar deporte',
        'boton': 'Guardar cambios',
    })


def deporte_borrar(request, pk):
    deporte = get_object_or_404(Deporte, pk=pk)
    if request.method == 'POST':
        try:
            deporte.delete()
            messages.success(request, f'Deporte "{deporte}" eliminado.')
        except ProtectedError:
            messages.error(request, f'No se puede eliminar "{deporte}": tiene canchas asociadas.')
        return redirect('canchas:deporte_lista')
    return render(request, 'canchas/deporte_confirmar_borrar.html', {'deporte': deporte})