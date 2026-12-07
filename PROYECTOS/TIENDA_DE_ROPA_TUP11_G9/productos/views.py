from django.shortcuts import render, get_object_or_404, redirect
from .models import Producto
from .forms import ProductoForm

def listar_productos(request):
    productos = Producto.objects.all()
    return render(request, "productos/listar.html", {"productos": productos})

def detalle_producto(request, pk):
    producto = get_object_or_404(Producto, pk=pk)
    return render (request, "productos/detalle.html", {"producto": producto})

def crear_producto(request):
    if request.method == "POST":
        form = ProductoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("productos:listar")
    else:
            form = ProductoForm()
    return render(request, "productos/form.html", {"form": form})

def editar_producto(request, pk):
     producto = get_object_or_404(Producto, pk=pk)
     if request.method =="POST":
          form = ProductoForm(request.POST, instance=producto)
          if form.is_valid():
               form.save()
               return redirect("productos:detalle", pk=producto.pk)
     else:
          form = ProductoForm(instance=producto)
     return render(request, "productos/form.html", {"form: form"})

def borrar_producto(request, pk):
     producto = get_object_or_404(Producto , pk=pk)
     if request.method == "POST":
          producto.delete()
          return redirect("productos:listar")
     return render(request, "productos/borrar.html", {"producto": producto})
          

