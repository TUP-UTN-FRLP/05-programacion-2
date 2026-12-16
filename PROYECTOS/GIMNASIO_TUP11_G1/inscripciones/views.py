from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.db.models.functions import Collate, Length
from django.urls import reverse

from gimnasio.paginacion import ordenar, paginar
from gimnasio.permisos import permiso_requerido
from .forms import InscripcionForm
from .models import Inscripcion
from .servicios import (
    inscribir_socio, dar_baja_inscripcion, dar_baja_todos_clase
)
from clases.models import Clase, DiaSemana


COLUMNAS = {
    'socio': [
        Collate('socio__apellido', 'espanol'),
        Collate('socio__nombre', 'espanol'),
    ],
    'dni': [Length('socio__dni'), 'socio__dni'],
    'clase': ['clase__actividad', 'clase__horario'],
    'horario': ['clase__horario', 'clase__actividad'],
    'fecha': ['fecha_inscripcion', 'id'],
}


@permiso_requerido('inscripciones.view_inscripcion')
def lista(request):
    inscripciones = Inscripcion.objects.select_related(
        'socio', 'clase'
    ).prefetch_related('clase__dias')

    clase_sel = request.GET.get('clase', '')
    dia_sel = request.GET.get('dias', '')
    busqueda = request.GET.get('busqueda', '').strip()

    if clase_sel.isdecimal():
        inscripciones = inscripciones.filter(clase_id=clase_sel)

    if dia_sel.isdecimal():
        inscripciones = inscripciones.filter(
            clase__dias__numero=dia_sel
        ).distinct()

    if busqueda:
        inscripciones = inscripciones.filter(
            Q(socio__nombre__icontains=busqueda)
            | Q(socio__apellido__icontains=busqueda)
            | Q(socio__dni__icontains=busqueda)
        )

    clases = Clase.objects.prefetch_related('dias').all()

    return render(request, 'inscripciones/lista.html', {
        'inscripciones': paginar(
            request, ordenar(request, inscripciones, COLUMNAS, '-fecha')
        ),
        'clases': clases,
        'dias': DiaSemana.choices,
        'clase_sel': clase_sel,
        'dia_sel': dia_sel,
        'busqueda': busqueda,
    })


@permiso_requerido('inscripciones.view_inscripcion')
def detalle(request, pk):
    inscripcion = get_object_or_404(
        Inscripcion.objects.select_related('socio', 'clase'), pk=pk)
    return render(request, 'inscripciones/detalle.html', {
        'inscripcion': inscripcion})


@permiso_requerido('inscripciones.add_inscripcion')
def crear(request):
    form = InscripcionForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        try:
            inscripcion = inscribir_socio(
                socio=form.cleaned_data['socio'],
                clase=form.cleaned_data['clase'],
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


@permiso_requerido('inscripciones.delete_inscripcion')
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


@permiso_requerido('inscripciones.delete_inscripcion')
def baja_clase(request, clase_pk):
    clase = get_object_or_404(Clase, pk=clase_pk)
    if clase.inscriptos == 0:
        messages.info(request, 'La clase no tiene socios inscriptos.')
        return redirect('clases:lista')

    if request.method == 'POST':
        try:
            motivo = request.POST.get('motivo', '').strip()[:200]
            cantidad = dar_baja_todos_clase(clase, motivo)
        except ValidationError as error:
            for mensaje in error.messages:
                messages.error(request, mensaje)
        else:
            messages.success(
                request,
                f'Se dieron de baja {cantidad} inscripción(es) '
                f'de {clase.actividad} y se avisó a los socios.'
            )
        return redirect('clases:lista')

    resumen_clase = (
        f'{clase.actividad} - {clase.get_dias_display()} '
        f'{clase.horario:%H:%M} ({clase.inscriptos} inscripto/s)'
    )
    return render(request, 'inscripciones/baja_clase.html', {
        'titulo': f'Dar de baja todos los inscriptos: {clase.actividad}',
        'objeto': resumen_clase,
        'advertencia': 'Se eliminarán todas las inscripciones de esta clase '
                       'y se les va a avisar a los socios. '
                       'Esta acción no se puede deshacer.',
        'boton': 'Dar de baja a todos',
        'cancelar_url': reverse('clases:lista'),
    })
