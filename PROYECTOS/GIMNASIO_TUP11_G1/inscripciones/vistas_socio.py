from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from clases.models import Actividad, Clase, DiaSemana
from gimnasio.paginacion import paginar
from gimnasio.permisos import socio_requerido
from .models import Inscripcion
from .servicios import inscribir_socio


@socio_requerido
def clases_disponibles(request):
    clases = Clase.objects.prefetch_related('dias').order_by(
        'actividad', 'horario', 'pk'
    )
    disponibles = clases.exclude(inscripciones__socio=request.socio)
    actividad = request.GET.get('actividad', '')
    dia = request.GET.get('dia', '')
    if actividad:
        disponibles = disponibles.filter(actividad=actividad)
    if dia.isdecimal():
        disponibles = disponibles.filter(dias__numero=dia)
    return render(request, 'inscripciones/clases_disponibles.html', {
        'mis_clases': clases.filter(inscripciones__socio=request.socio),
        'disponibles': paginar(request, disponibles),
        'actividades': Actividad.choices,
        'dias': DiaSemana.choices,
        'actividad_sel': actividad,
        'dia_sel': dia,
    })


@require_POST
@socio_requerido
def anotarme(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    try:
        inscribir_socio(request.socio, clase)
    except ValidationError as error:
        for mensaje in error.messages:
            messages.error(request, mensaje)
    else:
        messages.success(request, f'Te inscribiste a {clase.actividad}.')
    return redirect('clases_disponibles')


@require_POST
@socio_requerido
def cancelar(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    Inscripcion.objects.filter(socio=request.socio, clase=clase).delete()
    messages.success(request, f'Cancelaste {clase.actividad}.')
    return redirect('clases_disponibles')
