from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError

from gimnasio.paginacion import paginar
from gimnasio.permisos import staff_requerido
from .forms import ClaseForm
from .models import Clase, Actividad, DiaSemana

'''Contiene las vistas para la aplicación de clases.
Permiten listar, crear, editar y eliminar clases.
Todas las vistas requieren que el usuario sea un miembro del
personal (staff) para acceder a ellas.'''


@staff_requerido
def lista(request):
    clases = Clase.objects.prefetch_related('dias').order_by(
        'actividad', 'horario', 'pk'
    )

    actividad_sel = request.GET.get('actividad', '')
    dia_sel = request.GET.get('dias', '')

    if actividad_sel:
        clases = clases.filter(actividad=actividad_sel)
    if dia_sel.isdecimal():
        clases = clases.filter(dias__numero=dia_sel)

    return render(request, "clases/lista.html", {
        "clases": paginar(request, clases),
        "actividades": Actividad.choices,
        "dias": DiaSemana.choices,
        "actividad_sel": actividad_sel,
        "dia_sel": dia_sel,
    })


@staff_requerido
def inscriptos(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    return render(request, "clases/inscriptos.html", {
        "clase": clase,
        "inscripciones": paginar(
            request,
            clase.inscripciones.select_related('socio').order_by(
                'socio__apellido', 'socio__nombre', 'pk'
            ),
        ),
    })


@staff_requerido
def crear(request):
    if request.method == "POST":
        form = ClaseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "La clase se creó correctamente.")
            return redirect("clases:lista")
    else:
        form = ClaseForm()
    return render(request, "crud/formulario.html", {
        'titulo': "Registrar nueva clase",
        "form": form,
        'cancelar_url': reverse('clases:lista'),
    })


@staff_requerido
def editar(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    if request.method == "POST":
        form = ClaseForm(request.POST, instance=clase)
        if form.is_valid():
            form.save()
            messages.success(request, "Clase actualizada correctamente.")
            return redirect("clases:lista")
    else:
        form = ClaseForm(instance=clase)
    return render(request, "crud/formulario.html", {
        'titulo': f"Editar clase: {clase}",
        "form": form,
        'cancelar_url': reverse('clases:lista'),
    })


@staff_requerido
def eliminar(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    if request.method == "POST":
        try:
            clase.delete()
            messages.success(request, "Clase eliminada correctamente.")
        except (ValidationError, ProtectedError):
            messages.error(request, f'No se puede eliminar la clase, '
                           f'tiene {clase.inscriptos} inscripto(s). '
                           f'Primero debés dar de baja sus inscripciones.')
        return redirect("clases:lista")

    return render(request, "crud/confirmar_eliminacion.html", {
        'titulo': f"Eliminar clase: {clase}",
        'objeto': clase,
        'advertencia': "Esta acción no se puede deshacer.",
        'boton': 'Eliminar',
        'cancelar_url': reverse('clases:lista'),
    })
