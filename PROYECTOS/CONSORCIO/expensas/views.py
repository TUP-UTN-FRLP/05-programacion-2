from django.contrib import messages
from django.core.exceptions import ValidationError
from django.shortcuts import redirect
from django.utils import timezone
from django.db.models import Sum
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, UpdateView

from consorcio.permisos import SoloStaffMixin
from unidades.models import Unidad

from . import servicios
from .forms import ExpensaForm, GenerarExpensasForm
from .models import Expensa


class ExpensaListView(SoloStaffMixin, ListView):
    model = Expensa

    def get_queryset(self):
        expensas = Expensa.objects.select_related('unidad__titular')
        return servicios.filtrar_por_estado(expensas, self.request.GET.get('estado'))

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['estado'] = self.request.GET.get('estado', '')
        return contexto


class ExpensaDetailView(SoloStaffMixin, DetailView):
    model = Expensa

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['deuda_unidad'] = servicios.deuda_de_unidad(self.object.unidad)
        contexto['cupones'] = self.object.cupones.select_related(
            'generado_por__propietario', 'pagado_por__propietario',
        )
        return contexto


class ExpensaCreateView(SoloStaffMixin, CreateView):
    model = Expensa
    form_class = ExpensaForm

    def get_initial(self):
        hoy = timezone.localdate()
        return {'mes': hoy.month, 'anio': hoy.year}

    def form_valid(self, form):
        try:
            self.object = servicios.crear_expensa(**form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)
        messages.success(self.request, f'Expensa {self.object} registrada.')
        return redirect('expensas:detalle', pk=self.object.pk)


class SoloImpagaMixin:
    """
    Editar y eliminar solo se permiten en expensas impagas (la regla está en
    servicios.validar_modificable). Corta en dispatch, así vale para GET y POST.
    Va DESPUÉS de SoloStaffMixin: primero se chequea el permiso, después la regla.
    """

    def dispatch(self, request, *args, **kwargs):
        expensa = self.get_object()
        try:
            servicios.validar_modificable(expensa)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect('expensas:detalle', pk=expensa.pk)
        return super().dispatch(request, *args, **kwargs)


class ExpensaUpdateView(SoloStaffMixin, SoloImpagaMixin, UpdateView):
    """Cambia unidad, período y monto. El pago se registra aparte (RegistrarPagoView)."""
    model = Expensa
    form_class = ExpensaForm          # sus campos no incluyen pagada ni fecha_pago

    def form_valid(self, form):
        # El servicio guarda y anula los cupones pendientes (tenían el monto viejo).
        self.object = servicios.actualizar_expensa(form.save(commit=False))
        messages.success(self.request, 'Expensa actualizada.')
        return redirect(self.get_success_url())

    def get_success_url(self):
        return reverse('expensas:detalle', kwargs={'pk': self.object.pk})


class ExpensaDeleteView(SoloStaffMixin, SoloImpagaMixin, DeleteView):
    model = Expensa
    success_url = reverse_lazy('expensas:lista')

    def form_valid(self, form):
        servicios.eliminar_expensa(self.object)
        messages.success(self.request, 'Expensa eliminada.')
        return redirect(self.success_url)


class RegistrarPagoView(SoloStaffMixin, DetailView):
    model = Expensa
    template_name = 'expensas/expensa_confirmar_pago.html'

    def post(self, request, *args, **kwargs):
        expensa = self.get_object()
        try:
            servicios.registrar_pago(expensa)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, f'Pago de la expensa {expensa} registrado.')
        return redirect('expensas:detalle', pk=expensa.pk)


class GenerarExpensasView(SoloStaffMixin, FormView):
    form_class = GenerarExpensasForm
    template_name = 'expensas/expensa_generar.html'

    def get_initial(self):
        hoy = timezone.localdate()
        return {'mes': hoy.month, 'anio': hoy.year}

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        unidades = Unidad.objects.select_related('titular')
        contexto['unidades'] = unidades
        contexto['suma_porcentajes'] = unidades.aggregate(total=Sum('porcentaje'))['total'] or 0
        return contexto

    def form_valid(self, form):
        try:
            resultado = servicios.generar_expensas_del_mes(**form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)

        periodo = f"{form.cleaned_data['mes']:02d}/{form.cleaned_data['anio']}"
        if resultado.creadas:
            messages.success(
                self.request, f'Se generaron {len(resultado.creadas)} expensas de {periodo}.'
            )
        else:
            messages.warning(self.request, f'No se generó ninguna expensa de {periodo}.')
        if resultado.salteadas:
            unidades = ', '.join(str(u) for u in resultado.salteadas)
            messages.info(self.request, f'Ya tenían expensa de {periodo}: {unidades}.')
        if resultado.sin_porcentaje:
            unidades = ', '.join(str(u) for u in resultado.sin_porcentaje)
            messages.info(self.request, f'Sin porcentaje asignado (no se generó): {unidades}.')
        return redirect('expensas:lista')
