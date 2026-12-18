from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import HuespedForm
from .models import Huesped


@login_required
def listar_huespedes(request):
    """Lista paginada de huéspedes con búsqueda (q) y filtro de estado."""
    q = request.GET.get("q", "").strip()
    estado = request.GET.get("estado", "activos")
    if estado not in ("activos", "inactivos", "todos"):
        estado = "activos"
    huespedes = Huesped.objects.all()
    if estado == "activos":
        huespedes = huespedes.filter(activo=True)
    elif estado == "inactivos":
        huespedes = huespedes.filter(activo=False)
    if q:
        filtro = Q(nombre__icontains=q) | Q(documento__icontains=q)
        digitos = "".join(c for c in q if c.isdigit())
        if digitos:  # el teléfono se guarda como +549...: se compara por dígitos
            filtro |= Q(telefono__contains=digitos)
        huespedes = huespedes.filter(filtro)
    page_obj = Paginator(huespedes, 10).get_page(request.GET.get("page"))
    return render(request, "huespedes/listar_huespedes.html", {
        "page_obj": page_obj, "q": q, "estado": estado,
    })


def destino_seguro(request):
    """Devuelve ?next= solo si apunta a este mismo sitio; si no, None (evita redirecciones abiertas)."""
    destino = request.GET.get("next", "")
    if destino and url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        return destino
    return None


@login_required
def crear_huesped(request):
    """Alta de un huésped con el formulario compartido.

    Con ?next=<url> (por ejemplo, desde "Nueva reserva"), después de guardar vuelve
    a esa página con ?huesped=<pk>, así el huésped queda elegido (D-62).
    """
    destino = destino_seguro(request)
    if request.method == "POST":
        form = HuespedForm(request.POST)
        if form.is_valid():
            huesped = form.save()
            messages.success(request, f"Se registró a {huesped.nombre}.")
            if destino:
                separador = "&" if "?" in destino else "?"
                return redirect(f"{destino}{separador}huesped={huesped.pk}")
            return redirect(huesped)
    else:
        form = HuespedForm()
    return render(request, "formulario.html", {
        "titulo": "Nuevo huésped", "form": form, "texto_boton": "Guardar",
        "url_volver": destino or reverse("huespedes:listar_huespedes"),
    })


@login_required
def detalle_huesped(request, pk):
    """Muestra los datos de un huésped."""
    huesped = get_object_or_404(Huesped, pk=pk)
    return render(request, "huespedes/detalle_huesped.html", {"huesped": huesped})


@login_required
def editar_huesped(request, pk):
    """Edita un huésped existente con el mismo template de alta.

    Con ?next=<url> (por ejemplo, al registrar la llegada) vuelve a esa página al guardar.
    """
    destino = destino_seguro(request)
    huesped = get_object_or_404(Huesped, pk=pk)
    # El ModelForm copia los datos a la instancia al validar: guardamos el nombre antes.
    nombre_actual = huesped.nombre
    if request.method == "POST":
        form = HuespedForm(request.POST, instance=huesped)
        if form.is_valid():
            form.save()
            messages.success(request, f"Se guardaron los cambios de {huesped.nombre}.")
            return redirect(destino or huesped)
    else:
        form = HuespedForm(instance=huesped)
    return render(request, "formulario.html", {
        "titulo": f"Editar a {nombre_actual}", "form": form,
        "texto_boton": "Guardar cambios", "url_volver": destino or huesped.get_absolute_url(),
    })


@login_required
def dar_de_baja_huesped(request, pk):
    """Baja lógica: GET pide confirmación, POST la ejecuta."""
    huesped = get_object_or_404(Huesped, pk=pk)
    if not huesped.activo:
        messages.info(request, f"{huesped.nombre} ya figura de baja.")
        return redirect(huesped)
    if request.method == "POST":
        huesped.dar_de_baja()
        messages.success(
            request, f"Listo, se dio de baja a {huesped.nombre}. Se puede reactivar cuando quieras."
        )
        return redirect(huesped)
    return render(request, "confirmar_accion.html", {
        "titulo": f"¿Dar de baja a {huesped.nombre}?",
        "objeto": huesped,
        "mensaje": "Deja de aparecer al crear reservas nuevas. Sus reservas se conservan "
                   "y podés reactivarlo cuando quieras.",
        "texto_boton": "Dar de baja",
        "url_volver": huesped.get_absolute_url(),
    })


@login_required
@require_POST
def reactivar_huesped(request, pk):
    """Reactiva un huésped dado de baja (solo POST)."""
    huesped = get_object_or_404(Huesped, pk=pk)
    huesped.reactivar()
    messages.success(request, f"{huesped.nombre} está activo otra vez.")
    return redirect(huesped)
