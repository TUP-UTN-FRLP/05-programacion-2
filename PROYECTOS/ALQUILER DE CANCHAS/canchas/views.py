from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from .forms import CanchaForm
from .models import Cancha, Deporte
from core.auth import StaffRequiredMixin, staff_required


def canchas_publicas(request):
    deporte_id = request.GET.get('deporte', '')
    canchas = Cancha.objects.select_related('deporte')
    if not request.user.is_authenticated or not request.user.is_staff:
        canchas = canchas.filter(estado=Cancha.Estado.HABILITADA)
    if deporte_id:
        canchas = canchas.filter(deporte_id=deporte_id)
    return render(request, 'canchas/canchas_publicas.html', {
        'canchas': canchas,
        'deportes': Deporte.objects.all(),
        'deporte_seleccionado': deporte_id,
    })


class CanchaListView(StaffRequiredMixin, ListView):
    model = Cancha
    template_name = "canchas/cancha_list.html"
    context_object_name = "canchas"
    paginate_by = 10

    def get_queryset(self):
        queryset = super().get_queryset().select_related("deporte")
        nombre = (self.request.GET.get("nombre") or "").strip()
        deporte_id = self.request.GET.get("deporte") or ""
        estado = (self.request.GET.get("estado") or "").strip().casefold()

        if nombre:
            queryset = queryset.filter(nombre__icontains=nombre)
        if deporte_id:
            queryset = queryset.filter(deporte_id=deporte_id)
        estados_validos = {valor.casefold(): valor for valor in Cancha.Estado.values}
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
        resumen = {
            "total": Cancha.objects.count(),
            "habilitadas": Cancha.objects.filter(
                estado=Cancha.Estado.HABILITADA
            ).count(),
            "deshabilitadas": Cancha.objects.filter(
                estado=Cancha.Estado.DESHABILITADA
            ).count(),
            "deportes": Cancha.objects.values("deporte_id").distinct().count(),
        }
        context["resumen"] = resumen
        return context


class CanchaDetailView(StaffRequiredMixin, DetailView):
    model = Cancha
    template_name = "canchas/cancha_detail.html"
    context_object_name = "cancha"


class CanchaCreateView(StaffRequiredMixin, CreateView):
    model = Cancha
    form_class = CanchaForm
    template_name = "canchas/cancha_form.html"
    success_url = reverse_lazy("canchas:list")

    def form_valid(self, form):
        messages.success(self.request, "Cancha registrada correctamente.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "Revisá los datos ingresados en el formulario.")
        return super().form_invalid(form)


class CanchaUpdateView(StaffRequiredMixin, UpdateView):
    model = Cancha
    form_class = CanchaForm
    template_name = "canchas/cancha_form.html"
    success_url = reverse_lazy("canchas:list")

    def form_valid(self, form):
        messages.success(self.request, "Cancha actualizada correctamente.")
        return super().form_valid(form)

    def form_invalid(self, form):
        messages.error(self.request, "No se pudieron guardar los cambios de la cancha.")
        return super().form_invalid(form)


@staff_required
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


@staff_required
def cancha_delete(request, pk):
    cancha = get_object_or_404(Cancha, pk=pk)
    if request.method == "POST":
        try:
            nombre = cancha.nombre
            cancha.delete()
            messages.success(request, f"Cancha '{nombre}' eliminada.")
            return redirect("canchas:gestion")
        except ProtectedError:
            messages.error(request, "No se puede eliminar la cancha porque tiene reservas asociadas.")
            return redirect("canchas:detail", pk=cancha.pk)
    return render(request, "canchas/cancha_confirm_delete.html", {"cancha": cancha})


@staff_required
def deporte_lista(request):
    nombre = request.GET.get('nombre', '').strip()
    disponibilidad = request.GET.get('disponibilidad', '')
    deportes = Deporte.objects.annotate(
        canchas_count=Count('canchas', distinct=True),
        canchas_habilitadas=Count(
            'canchas', filter=Q(canchas__estado=Cancha.Estado.HABILITADA), distinct=True
        ),
    )
    if nombre:
        deportes = deportes.filter(nombre__icontains=nombre)
    if disponibilidad == 'con_canchas':
        deportes = deportes.filter(canchas_count__gt=0)
    elif disponibilidad == 'sin_canchas':
        deportes = deportes.filter(canchas_count=0)
    deportes = deportes.order_by('nombre')
    return render(request, 'canchas/deporte_lista.html', {
        'deportes': deportes,
        'filtros': {'nombre': nombre, 'disponibilidad': disponibilidad},
        'estadisticas': [
            {'etiqueta': 'Total de deportes', 'valor': Deporte.objects.count(), 'clase': ''},
            {'etiqueta': 'Con canchas asociadas', 'valor': Deporte.objects.filter(canchas__isnull=False).distinct().count(), 'clase': 'enabled'},
            {'etiqueta': 'Sin canchas asociadas', 'valor': Deporte.objects.filter(canchas__isnull=True).count(), 'clase': 'disabled'},
            {'etiqueta': 'Canchas asociadas', 'valor': Cancha.objects.count(), 'clase': ''},
        ],
    })


@staff_required
def deporte_detalle(request, pk):
    deporte = get_object_or_404(Deporte, pk=pk)
    return render(request, 'canchas/deporte_detalle.html', {'deporte': deporte})


@staff_required
def deporte_crear(request):
    from .forms import DeporteForm
    if request.method == 'POST':
        form = DeporteForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Deporte creado.')
            return redirect('canchas:deporte_lista')
    else:
        form = DeporteForm()
    return render(request, 'canchas/deporte_form.html', {'form': form, 'titulo': 'Nuevo deporte', 'boton': 'Registrar deporte'})


@staff_required
def deporte_editar(request, pk):
    from .forms import DeporteForm
    deporte = get_object_or_404(Deporte, pk=pk)
    if request.method == 'POST':
        form = DeporteForm(request.POST, instance=deporte)
        if form.is_valid():
            form.save()
            messages.success(request, 'Deporte modificado.')
            return redirect('canchas:deporte_detalle', pk=deporte.pk)
    else:
        form = DeporteForm(instance=deporte)
    return render(request, 'canchas/deporte_form.html', {'form': form, 'titulo': 'Editar deporte', 'boton': 'Guardar cambios'})


@staff_required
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
