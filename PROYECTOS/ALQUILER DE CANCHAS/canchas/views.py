from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.db.models import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from .forms import CanchaForm
from .models import Cancha, Deporte


class CanchaListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    model = Cancha
    template_name = "canchas/cancha_list.html"
    context_object_name = "canchas"
    permission_required = "canchas.view_cancha"

    def get_queryset(self):
        queryset = super().get_queryset().select_related("deporte")
        nombre = (self.request.GET.get("nombre") or "").strip()
        deporte_id = self.request.GET.get("deporte") or ""
        estado = (self.request.GET.get("estado") or "").strip().casefold()

        if nombre:
            queryset = queryset.filter(nombre__icontains=nombre)
        if deporte_id:
            queryset = queryset.filter(deporte_id=deporte_id)
        estados_validos = {
            valor.casefold(): valor for valor in Cancha.Estado.values
        }
        if estado in estados_validos:
            queryset = queryset.filter(estado=estados_validos[estado])
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["deportes"] = Deporte.objects.all()
        context["estados"] = Cancha.Estado.choices
        context["filtros"] = {
            "nombre": self.request.GET.get("nombre", ""),
            "deporte": self.request.GET.get("deporte", ""),
            "estado": self.request.GET.get("estado", ""),
        }
        return context


class CanchaDetailView(LoginRequiredMixin, PermissionRequiredMixin, DetailView):
    model = Cancha
    template_name = "canchas/cancha_detail.html"
    context_object_name = "cancha"
    permission_required = "canchas.view_cancha"


class CanchaCreateView(LoginRequiredMixin, PermissionRequiredMixin, CreateView):
    model = Cancha
    form_class = CanchaForm
    template_name = "canchas/cancha_form.html"
    permission_required = "canchas.add_cancha"
    success_url = reverse_lazy("canchas:list")

    def form_valid(self, form):
        messages.success(self.request, "Cancha registrada correctamente.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Revisá los datos ingresados en el formulario.")
        return super().form_invalid(form)


class CanchaUpdateView(LoginRequiredMixin, PermissionRequiredMixin, UpdateView):
    model = Cancha
    form_class = CanchaForm
    template_name = "canchas/cancha_form.html"
    permission_required = "canchas.change_cancha"
    success_url = reverse_lazy("canchas:list")

    def form_valid(self, form):
        messages.success(self.request, "Cancha actualizada correctamente.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "No se pudieron guardar los cambios de la cancha.")
        return super().form_invalid(form)


@login_required
@permission_required("canchas.change_cancha", raise_exception=True)
@require_POST
def cancha_toggle_estado(request, pk):
    cancha = get_object_or_404(Cancha, pk=pk)
    if cancha.estado == Cancha.Estado.HABILITADA:
        cancha.estado = Cancha.Estado.DESHABILITADA
        msg = f"Cancha '{cancha.nombre}' deshabilitada."
    else:
        cancha.estado = Cancha.Estado.HABILITADA
        msg = f"Cancha '{cancha.nombre}' habilitada."

    cancha.save(update_fields=["estado"])
    messages.success(request, msg)
    return redirect("canchas:list")


@login_required
@permission_required("canchas.delete_cancha", raise_exception=True)
def cancha_delete(request, pk):
    cancha = get_object_or_404(Cancha, pk=pk)
    if request.method == "POST":
        try:
            nombre = cancha.nombre
            cancha.delete()
            messages.success(request, f"Cancha '{nombre}' eliminada.")
            return redirect("canchas:list")
        except ProtectedError:
            messages.error(
                request,
                "No se puede eliminar la cancha porque tiene reservas asociadas.",
            )
            return redirect("canchas:detail", pk=cancha.pk)

    return render(request, "canchas/cancha_confirm_delete.html", {"cancha": cancha})
from .forms import DeporteForm


def deporte_lista(request):
    deportes = Deporte.objects.all()
    return render(request, 'canchas/deporte_lista.html', {'deportes': deportes})


def deporte_detalle(request, pk):
    deporte = get_object_or_404(Deporte, pk=pk)
    return render(request, 'canchas/deporte_detalle.html', {'deporte': deporte})


def deporte_crear(request):
    if request.method == 'POST':
        form = DeporteForm(request.POST)
        if form.is_valid():
            deporte = form.save()
            messages.success(request, f'Deporte "{deporte}" creado.')
            return redirect('canchas:deporte_lista')
    else:
        form = DeporteForm()
    return render(request, 'canchas/deporte_form.html', {
        'form': form,
        'titulo': 'Nuevo deporte',
        'boton': 'Registrar deporte',
    })


def deporte_editar(request, pk):
    deporte = get_object_or_404(Deporte, pk=pk)
    if request.method == 'POST':
        form = DeporteForm(request.POST, instance=deporte)
        if form.is_valid():
            form.save()
            messages.success(request, f'Deporte "{deporte}" modificado.')
            return redirect('canchas:deporte_detalle', pk=deporte.pk)
    else:
        form = DeporteForm(instance=deporte)
    return render(request, 'canchas/deporte_form.html', {
        'form': form,
        'titulo': 'Editar deporte',
        'boton': 'Guardar cambios',
    })


def deporte_borrar(request, pk):
    deporte = get_object_or_404(Deporte, pk=pk)
    if request.method == 'POST':
        try:
            deporte.delete()
            messages.success(request, f'Deporte "{deporte}" eliminado.')
        except ProtectedError:
            messages.error(request, f'No se puede eliminar "{deporte}": tiene canchas asociadas.')
        return redirect('canchas:deporte_lista')
    return render(request, 'canchas/deporte_confirmar_borrar.html', {'deporte': deporte})
