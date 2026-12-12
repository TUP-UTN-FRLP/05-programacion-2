from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Min, ProtectedError
from django.db.models.functions import Collate, Length

from gimnasio.paginacion import ordenar, paginar
from gimnasio.permisos import permiso_requerido, puede_manejar
from inscripciones.servicios import cancelar_clase
from .servicios import avisar_cambio, describir
from .forms import ClaseForm
from .models import Clase, Actividad, DiaSemana

'''Contiene las vistas para la aplicación de clases.
Permiten listar, crear, editar y eliminar clases.
Todas las vistas requieren que el usuario sea un miembro del
personal (staff) para acceder a ellas.'''


COLUMNAS = {
    'actividad': ['actividad', 'horario'],
    'dias': ['primer_dia', 'horario'],
    'horario': ['horario', 'actividad'],
    'ocupados': ['ocupados'],
}
COLUMNAS_INSCRIPTOS = {
    'socio': [
        Collate('socio__apellido', 'espanol'),
        Collate('socio__nombre', 'espanol'),
    ],
    'dni': [Length('socio__dni'), 'socio__dni'],
    'telefono': ['socio__telefono'],
    'fecha': ['fecha_inscripcion', 'pk'],
}


@permiso_requerido('clases.view_clase')
def lista(request):
    clases = (
        Clase.objects
        .select_related('entrenador')
        .prefetch_related('dias')
        .annotate(
            ocupados=Count('inscripciones', distinct=True),
            primer_dia=Min('dias__numero'),
        )
    )

    actividad_sel = request.GET.get('actividad', '')
    dia_sel = request.GET.get('dias', '')

    if actividad_sel:
        clases = clases.filter(actividad=actividad_sel)
    if dia_sel.isdecimal():
        clases = clases.filter(dias__numero=dia_sel)

    return render(request, "clases/lista.html", {
        "clases": paginar(
            request, ordenar(request, clases, COLUMNAS, 'dias')
        ),
        "actividades": Actividad.choices,
        "dias": DiaSemana.choices,
        "actividad_sel": actividad_sel,
        "dia_sel": dia_sel,
    })


@permiso_requerido('clases.view_clase')
def inscriptos(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    if not puede_manejar(request.user, clase):
        raise PermissionDenied
    return render(request, "clases/inscriptos.html", {
        "clase": clase,
        "inscripciones": paginar(
            request,
            ordenar(
                request, clase.inscripciones.select_related('socio'),
                COLUMNAS_INSCRIPTOS, '-fecha',
            ),
        ),
    })


@permiso_requerido('clases.add_clase')
def crear(request):
    if request.method == "POST":
        form = ClaseForm(request.POST, usuario=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "La clase se creó correctamente.")
            return redirect("clases:lista")
    else:
        form = ClaseForm(usuario=request.user)
    return render(request, "crud/formulario.html", {
        'titulo': "Registrar nueva clase",
        "form": form,
        'cancelar_url': reverse('clases:lista'),
    })


@permiso_requerido('clases.change_clase')
def editar(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    if not puede_manejar(request.user, clase):
        raise PermissionDenied
    antes = describir(clase)
    if request.method == "POST":
        form = ClaseForm(request.POST, instance=clase, usuario=request.user)
        if form.is_valid():
            form.save()
            avisados = avisar_cambio(clase, antes)
            mensaje = "Clase actualizada correctamente."
            if avisados:
                mensaje += f" Se avisó del cambio a {avisados} socio(s)."
            messages.success(request, mensaje)
            return redirect("clases:lista")
    else:
        form = ClaseForm(instance=clase, usuario=request.user)
    return render(request, "crud/formulario.html", {
        'titulo': f"Editar clase: {clase}",
        "form": form,
        'cancelar_url': reverse('clases:lista'),
    })


@permiso_requerido('clases.delete_clase')
def cancelar(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    if not puede_manejar(request.user, clase):
        raise PermissionDenied
    if request.method == "POST":
        motivo = request.POST.get('motivo', '').strip()[:200]
        avisados = cancelar_clase(clase, motivo)
        messages.success(
            request,
            f'Se canceló {clase.actividad}. Se avisó a {avisados} socio(s).'
        )
        return redirect("clases:lista")

    return render(request, 'inscripciones/baja_clase.html', {
        'titulo': f'Cancelar clase: {clase.actividad}',
        'objeto': (
            f'{clase.actividad} - {clase.get_dias_display()} '
            f'{clase.horario:%H:%M} ({clase.inscriptos} inscripto/s)'
        ),
        'advertencia': 'La clase se borra y se avisa a sus inscriptos. '
                       'Esta acción no se puede deshacer.',
        'boton': 'Cancelar clase',
        'cancelar_url': reverse('clases:lista'),
    })
