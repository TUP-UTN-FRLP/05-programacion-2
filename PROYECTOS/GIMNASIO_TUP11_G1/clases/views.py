from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required
from django.urls import reverse
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError

from .forms import ClaseForm
from .models import Clase, Actividad, DiaSemana

'''Contiene las vistas para la aplicación de clases.
Permiten listar, crear, editar y eliminar clases.
Todas las vistas requieren que el usuario sea un miembro del
personal (staff) para acceder a ellas.'''


@staff_member_required
def lista(request):
    clases = Clase.objects.all()

    actividad_sel = request.GET.get('actividad', '')
    dia_sel = request.GET.get('dia', '')

    if actividad_sel:
        clases = clases.filter(actividad=actividad_sel)
    if dia_sel:
        clases = clases.filter(dia=dia_sel)

    return render(request, "clases/lista.html", {
        "clases": clases,
        "actividades": Actividad.choices,
        "dias": DiaSemana.choices,
        "actividad_sel": actividad_sel,
        "dia_sel": dia_sel,
    })


@staff_member_required
def crear(request):
    if request.method == "POST":
        form = ClaseForm(request.POST)
        if form.is_valid():
            dias = form.cleaned_data['dias']
            for dia in dias:
                Clase.objects.create(
                    actividad=form.cleaned_data['actividad'],
                    dia=dia,
                    horario=form.cleaned_data['horario'],
                    cupo_maximo=form.cleaned_data['cupo_maximo'],
                )
            if len(dias) > 1:
                messages.success(request, f'Se crearon {len(dias)}'
                                 f' clases correctamente.')
            else:
                messages.success(request, "La clase se creo correctamente.")
            return redirect("clases:lista")
    else:
        form = ClaseForm()
    return render(request, "crud/formulario.html", {
        'titulo': "Registrar nueva clase",
        "form": form,
        'cancelar_url': reverse('clases:lista'),
    })


@staff_member_required
def editar(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    if request.method == "POST":
        form = ClaseForm(request.POST, instance=clase)
        if form.is_valid():
            dias = form.cleaned_data['dias']
            clase = form.save(commit=False)
            clase.dia = dias[0]
            clase.save()

            for dia in dias[1:]:
                Clase.objects.create(
                    actividad=clase.actividad,
                    dia=dia,
                    horario=clase.horario,
                    cupo_maximo=clase.cupo_maximo,
                )
            messages.success(request, "Clase actualizada correctamente.")
            return redirect("clases:lista")
    else:
        form = ClaseForm(instance=clase)
    return render(request, "crud/formulario.html", {
        'titulo': f"Editar clase: {clase}",
        "form": form,
        'cancelar_url': reverse('clases:lista'),
    })


@staff_member_required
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
