"""Vistas de habitaciones: portada y catálogo públicos, gestión y comodidades."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .forms import ComodidadForm, FiltroCatalogoForm, HabitacionForm
from .models import Comodidad, Habitacion


def portada(request):
    """Portada pública: habitaciones destacadas y cifras del hostel."""
    activas = Habitacion.objects.filter(activo=True)
    return render(request, "habitaciones/portada.html", {
        "destacadas": activas.prefetch_related("comodidades")[:3],
        "cantidad_habitaciones": activas.count(),
        "cantidad_camas": activas.aggregate(total=Sum("camas"))["total"] or 0,
        "cantidad_comodidades": Comodidad.objects.count(),
        "filtro": FiltroCatalogoForm(),  # buscador de la portada: el mismo form del catálogo (GET)
    })


def catalogo(request):
    """Catálogo público de habitaciones activas, filtrable por comodidad y personas."""
    habitaciones = Habitacion.objects.filter(activo=True).prefetch_related("comodidades")
    form = FiltroCatalogoForm(request.GET)
    form.is_valid()  # los campos inválidos quedan fuera de cleaned_data
    datos = form.cleaned_data
    filtrando = False
    if datos.get("comodidad"):
        habitaciones = habitaciones.filter(comodidades=datos["comodidad"])
        filtrando = True
    if datos.get("personas"):
        # Filtro de búsqueda del catálogo; la regla RN-03 vive en reservas/servicios.py (validar_capacidad)
        habitaciones = habitaciones.filter(camas__gte=datos["personas"])
        filtrando = True
    return render(request, "habitaciones/catalogo.html", {
        "habitaciones": habitaciones, "form": form, "filtrando": filtrando,
    })


def detalle_habitacion(request, pk):
    """Detalle público; una habitación inactiva solo la ve el personal."""
    habitacion = get_object_or_404(Habitacion.objects.prefetch_related("comodidades"), pk=pk)
    if not habitacion.activo and not request.user.is_authenticated:
        raise Http404
    return render(request, "habitaciones/detalle_habitacion.html", {"habitacion": habitacion})


@login_required
def listar_habitaciones(request):
    """Listado de gestión; ?estado=activos|inactivos|todos (otro valor = activos)."""
    estado = request.GET.get("estado")
    if estado not in ("inactivos", "todos"):
        estado = "activos"
    habitaciones = Habitacion.objects.prefetch_related("comodidades")
    if estado == "activos":
        habitaciones = habitaciones.filter(activo=True)
    elif estado == "inactivos":
        habitaciones = habitaciones.filter(activo=False)
    return render(request, "habitaciones/listar_habitaciones.html", {
        "habitaciones": habitaciones, "estado": estado,
    })


@login_required
def crear_habitacion(request):
    """Alta de habitación."""
    if request.method == "POST":
        form = HabitacionForm(request.POST)
        if form.is_valid():
            habitacion = form.save()
            messages.success(request, f"Se creó la habitación {habitacion.numero}.")
            return redirect(habitacion)
    else:
        form = HabitacionForm()
    return render(request, "formulario.html", {
        "titulo": "Nueva habitación", "form": form, "texto_boton": "Guardar",
        "url_volver": reverse("habitaciones:listar_habitaciones"),
    })


@login_required
def editar_habitacion(request, pk):
    """Edita una habitación con el mismo template del alta."""
    habitacion = get_object_or_404(Habitacion, pk=pk)
    numero_actual = habitacion.numero  # el form inválido modifica la instancia
    if request.method == "POST":
        form = HabitacionForm(request.POST, instance=habitacion)
        if form.is_valid():
            form.save()
            messages.success(request, f"Se guardaron los cambios de la habitación {habitacion.numero}.")
            return redirect(habitacion)
    else:
        form = HabitacionForm(instance=habitacion)
    return render(request, "formulario.html", {
        "titulo": f"Editar habitación {numero_actual}", "form": form,
        "texto_boton": "Guardar cambios", "url_volver": habitacion.get_absolute_url(),
    })


@login_required
def dar_de_baja_habitacion(request, pk):
    """Baja lógica: GET pide confirmación, POST la ejecuta."""
    habitacion = get_object_or_404(Habitacion, pk=pk)
    if not habitacion.activo:
        messages.info(request, f"La habitación {habitacion.numero} ya estaba dada de baja.")
        return redirect(habitacion)
    if request.method == "POST":
        habitacion.dar_de_baja()
        messages.success(
            request,
            f"La habitación {habitacion.numero} quedó dada de baja. Podés reactivarla cuando quieras.",
        )
        return redirect(habitacion)
    return render(request, "confirmar_accion.html", {
        "titulo": f"¿Dar de baja la habitación {habitacion.numero}?",
        "objeto": habitacion,
        "mensaje": "Sale del catálogo y no recibe reservas nuevas. Las reservas existentes "
                   "se conservan y la podés reactivar cuando quieras. "
                   "Las reservas ya confirmadas no se cancelan solas: revisalas en Reservas.",
        "texto_boton": "Dar de baja",
        "url_volver": habitacion.get_absolute_url(),
    })


@login_required
@require_POST
def reactivar_habitacion(request, pk):
    """Reactiva una habitación dada de baja (solo POST)."""
    habitacion = get_object_or_404(Habitacion, pk=pk)
    habitacion.reactivar()
    messages.success(request, f"La habitación {habitacion.numero} está activa otra vez.")
    return redirect(habitacion)


@login_required
def listar_comodidades(request):
    """Listado de comodidades."""
    return render(request, "habitaciones/listar_comodidades.html", {
        "comodidades": Comodidad.objects.all(),
    })


@login_required
def crear_comodidad(request):
    """Alta de comodidad."""
    if request.method == "POST":
        form = ComodidadForm(request.POST)
        if form.is_valid():
            comodidad = form.save()
            messages.success(request, f"Se creó la comodidad {comodidad.nombre}.")
            return redirect("habitaciones:listar_comodidades")
    else:
        form = ComodidadForm()
    return render(request, "formulario.html", {
        "titulo": "Nueva comodidad", "form": form, "texto_boton": "Guardar",
        "url_volver": reverse("habitaciones:listar_comodidades"),
    })


@login_required
def editar_comodidad(request, pk):
    """Edita una comodidad."""
    comodidad = get_object_or_404(Comodidad, pk=pk)
    if request.method == "POST":
        form = ComodidadForm(request.POST, instance=comodidad)
        if form.is_valid():
            form.save()
            messages.success(request, f"Se guardaron los cambios de la comodidad {comodidad.nombre}.")
            return redirect("habitaciones:listar_comodidades")
    else:
        form = ComodidadForm(instance=comodidad)
    return render(request, "formulario.html", {
        "titulo": "Editar comodidad", "form": form, "texto_boton": "Guardar cambios",
        "url_volver": reverse("habitaciones:listar_comodidades"),
    })


@login_required
def eliminar_comodidad(request, pk):
    """Borrado físico: GET pide confirmación, POST borra (las habitaciones quedan)."""
    comodidad = get_object_or_404(Comodidad, pk=pk)
    if request.method == "POST":
        nombre = comodidad.nombre
        comodidad.delete()
        messages.success(request, f"Se eliminó la comodidad {nombre}.")
        return redirect("habitaciones:listar_comodidades")
    cantidad = comodidad.habitaciones.count()
    if cantidad == 1:
        alcance = "Se quita de la única habitación que la tiene. "
    else:
        alcance = f"Se quita de las {cantidad} habitaciones que la tienen. "
    return render(request, "confirmar_accion.html", {
        "titulo": f"¿Eliminar la comodidad {comodidad.nombre}?",
        "objeto": comodidad,
        "mensaje": alcance + "Las habitaciones no se borran. No se puede deshacer.",
        "texto_boton": "Eliminar",
        "url_volver": reverse("habitaciones:listar_comodidades"),
    })
