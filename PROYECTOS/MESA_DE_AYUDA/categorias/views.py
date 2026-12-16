from django.contrib import messages
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render

from mesaayuda.permisos import solo_internos

from .forms import CategoriaForm
from .models import Categoria


@solo_internos
def listado(request):
    categorias = Categoria.objects.all()
    return render(request, "categorias/listado.html", {"categorias": categorias})


@solo_internos
def detalle(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    return render(request, "categorias/detalle.html", {"categoria": categoria})


@solo_internos
def alta(request):
    if request.method == "POST":
        form = CategoriaForm(request.POST)
        if form.is_valid():
            categoria = form.save()
            messages.success(request, f"Se dio de alta: {categoria}.")
            return redirect(categoria)
    else:
        form = CategoriaForm()
    return render(request, "categorias/form.html", {"form": form, "titulo": "Nueva categoría"})


@solo_internos
def editar(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    if request.method == "POST":
        form = CategoriaForm(request.POST, instance=categoria)
        if form.is_valid():
            form.save()
            messages.success(request, f"Se modificó: {categoria}.")
            return redirect(categoria)
    else:
        form = CategoriaForm(instance=categoria)
    return render(request, "categorias/form.html", {"form": form, "titulo": f"Editar {categoria}"})


@solo_internos
def baja(request, pk):
    categoria = get_object_or_404(Categoria, pk=pk)
    if request.method == "POST":
        try:
            categoria.delete()
            messages.success(request, f"Se eliminó: {categoria}.")
            return redirect("categorias:listado")
        except ProtectedError:
            messages.error(request, "No se puede eliminar porque tiene tickets asociados.")
            return redirect(categoria)
    return render(request, "confirmar_baja.html", {"objeto": categoria, "volver": categoria.get_absolute_url()})
