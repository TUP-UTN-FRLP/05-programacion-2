from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import ClaseForm
from .models import Clase

'''Contiene las vistas para la aplicación de clases.
Permiten listar, crear, editar y eliminar clases.
Todas las vistas requieren que el usuario sea un miembro del
personal (staff) para acceder a ellas.'''


@staff_member_required
def lista(request):
    clases = Clase.objects.all()
    return render(request, "clases/lista.html", {"clases": clases})


@staff_member_required
def crear(request):
    if request.method == "POST":
        form = ClaseForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "La clase se ha creado correctamente.")
            return redirect("clases:lista")
    else:
        form = ClaseForm()
    return render(request, "crud/formulario.html", {
        'titulo': "Reguistrar nueva clase",
        "form": form,
        'cancelar_url': reverse('clases:lista'),
    })


@staff_member_required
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


@staff_member_required
def eliminar(request, pk):
    clase = get_object_or_404(Clase, pk=pk)
    if request.method == "POST":
        clase.delete()
        messages.success(request, "Clase eliminada correctamente.")
        return redirect("clases:lista")
    return render(request, "crud/confirmar_eliminacion.html", {
        'titulo': f"Eliminar clase: {clase}",
        'objeto': clase,
        'advertencia': "Esta acción no se puede deshacer.",
        'boton': 'Eliminar',
        'cancelar_url': reverse('clases:lista'),
    })
