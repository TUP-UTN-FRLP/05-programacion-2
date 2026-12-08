from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.exceptions import ValidationError
from django.urls import reverse

from .forms import InscripcionForm
from .models import Inscripcion
from .servicios import (
    inscribir_socio, dar_baja_inscripcion, dar_baja_todos_clase
)
from clases.models import Clase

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


@staff_member_required
def baja(request, pk):
    inscripcion = get_object_or_404(
        Inscripcion.objects.select_related('socio', 'clase'), pk=pk
    )
    if request.method == 'POST':
        socio = inscripcion.socio
        clase = inscripcion.clase
        dar_baja_inscripcion(inscripcion)
        messages.success(
            request,
            f'Se dio de baja a {socio} de {clase.actividad} '
            f'({clase.horario:%H:%M}).'
        )
        return redirect('inscripciones:lista')

    return render(request, 'crud/confirmar_eliminacion.html', {
        'titulo': 'Dar de baja inscripción',
        'objeto': inscripcion,
        'advertencia': 'Se liberará el cupo de esta clase.',
        'boton': 'Dar de baja',
        'cancelar_url': reverse('inscripciones:lista'),
    })


@staff_member_required
def baja_clase(request, clase_pk):
    clase = get_object_or_404(Clase, pk=clase_pk)
    if clase.inscriptos == 0:
        messages.info(request, 'La clase no tiene socios inscriptos.')
        return redirect('clases:lista')

    if request.method == 'POST':
        try:
            cantidad = dar_baja_todos_clase(clase)
        except ValidationError as error:
            for mensaje in error.messages:
                messages.error(request, mensaje)
        else:
            messages.success(
                request,
                f'Se dieron de baja {cantidad} inscripción(es) '
                f'de {clase.actividad}.'
            )
        return redirect('clases:lista')

    resumen_clase = (
        f'{clase.actividad} - {clase.get_dias_display()} '
        f'{clase.horario:%H:%M} ({clase.inscriptos} inscripto/s)'
    )
    return render(request, 'crud/confirmar_eliminacion.html', {
        'titulo': f'Dar de baja todos los inscriptos: {clase.actividad}',
        'objeto': resumen_clase,
        'advertencia': 'Se eliminarán todas las inscripciones de esta clase '
                       'y esta acción no se puede deshacer.',
        'boton': 'Dar de baja a todos',
        'cancelar_url': reverse('clases:lista'),
    })
