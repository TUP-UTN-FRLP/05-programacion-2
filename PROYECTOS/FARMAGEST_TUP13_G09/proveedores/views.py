from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db.models import Sum

from .models import Proveedor
from .forms import ProveedorForm


def lista_proveedores(request):
    proveedores = Proveedor.objects.all().order_by("razon_social")

    return render(
        request,
        "proveedores/lista.html",
        {"proveedores": proveedores}
    )


def crear_proveedor(request):
    if request.method == "POST":
        form = ProveedorForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, "Proveedor registrado correctamente.")
            return redirect("proveedores:lista")
    else:
        form = ProveedorForm()

    return render(
        request,
        "proveedores/formulario.html",
        {"form": form, "titulo": "Registrar proveedor"}
    )


def detalle_proveedor(request, pk):
    proveedor = get_object_or_404(Proveedor, pk=pk)

    medicamentos = proveedor.medicamentos.all().order_by("nombre")

    # Suma de las unidades disponibles en la farmacia
    # de los medicamentos que ofrece este proveedor
    stock_total = medicamentos.aggregate(
        total=Sum("stock")
    )["total"] or 0

    return render(
        request,
        "proveedores/detalle.html",
        {
            "proveedor": proveedor,
            "medicamentos": medicamentos,
            "stock_total": stock_total,
        }
    )


def editar_proveedor(request, pk):
    proveedor = get_object_or_404(Proveedor, pk=pk)

    if request.method == "POST":
        form = ProveedorForm(request.POST, instance=proveedor)

        if form.is_valid():
            form.save()
            messages.success(request, "Proveedor actualizado correctamente.")
            return redirect("proveedores:lista")
    else:
        form = ProveedorForm(instance=proveedor)

    return render(
        request,
        "proveedores/formulario.html",
        {"form": form, "titulo": "Editar proveedor"}
    )


def dar_de_baja_proveedor(request, pk):
    proveedor = get_object_or_404(Proveedor, pk=pk)

    if request.method == "POST":
        proveedor.activo = False
        proveedor.save()
        messages.success(request, "Proveedor dado de baja correctamente.")
        return redirect("proveedores:lista")

    return render(
        request,
        "proveedores/confirmar_baja.html",
        {"proveedor": proveedor}
    )