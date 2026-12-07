from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import ValidationError

from .forms import InscripcionForm
from .models import Inscripcion
from .servicios import inscribir_socio


@staff_member_required
def lista(request):
    inscripciones = Inscripcion.objects.all()
    return render(request, 'inscripciones/lista.html', {
        'inscripciones': inscripciones})


@staff_member_required
def detalle(request, pk):
    inscripcion = get_object_or_404(
        Inscripcion.objects.select_related('socio', 'clase'), pk=pk)
    return render(request, 'inscripciones/detalle.html', {
        'inscripcion': inscripcion})


@staff_member_required
def crear(request):
    form = InscripcionForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            inscripcion = inscribir_socio(
                socio=form.cleaned_data['socio'],
                clase=form.cleaned_data['clase'],
                fecha_inscripcion=form.cleaned_data['fecha_inscripcion']
            )
        except ValidationError as error:
            for mensaje in error.messages:
                messages.error(request, mensaje)
        else:
            messages.success(
                request,
                f'El socio {inscripcion.socio} fue inscripto '
                f'en la clase {inscripcion.clase}.'
            )
            return redirect('inscripciones:detalle', pk=inscripcion.pk)
    return render(request, 'inscripciones/crear.html', {
        'titulo': 'Nueva inscripción',
        'form': form,
        'cancelar_url': 'inscripciones:lista',
    })
