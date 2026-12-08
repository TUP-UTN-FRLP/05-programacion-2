from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from clases.models import Actividad, Clase, DiaSemana
from socios.models import Socio
from .models import Inscripcion
from .servicios import inscribir_socio


def socio_requerido(vista):
    @wraps(vista)
    @login_required
    def revisar(request, *args, **kwargs):
        socio = Socio.objects.filter(usuario=request.user).first()
        if socio is None:
            messages.error(request, 'Esa página es solo para socios.')
            return redirect('inicio')
        if not socio.clave_cambiada:
            return redirect('cambiar_clave')
        request.socio = socio
        return vista(request, *args, **kwargs)
    return revisar


@socio_requerido
def clases_disponibles(request):
    clases = Clase.objects.prefetch_related('dias')
    disponibles = clases.exclude(inscripciones__socio=request.socio)
    actividad = request.GET.get('actividad', '')
    dia = request.GET.get('dia', '')
    if actividad:
        disponibles = disponibles.filter(actividad=actividad)
    if dia.isdigit():
        disponibles = disponibles.filter(dias__numero=dia)
    return render(request, 'inscripciones/clases_disponibles.html', {
        'mis_clases': clases.filter(inscripciones__socio=request.socio),
        'disponibles': disponibles,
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
