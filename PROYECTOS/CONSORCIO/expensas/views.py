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
from .forms import ExpensaForm, GastoForm, GenerarExpensasForm, SelectorPeriodoForm, periodo_elegido
from .models import Expensa, Gasto
from .pdf import respuesta_pdf


class ExpensaListView(SoloStaffMixin, ListView):
    model = Expensa

    def get_queryset(self):
        expensas = servicios.con_marca_de_detalle(Expensa.objects.select_related('unidad__titular'))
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
        contexto['detalle'] = servicios.detalle_de_expensa(self.object)
        contexto['grafico'] = servicios.grafico_de_expensa(self.object, contexto['detalle'])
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


class SinDetalleMixin:
    """
    Una expensa generada con detalle de gastos no se edita (regla:
    servicios.validar_sin_detalle): se elimina si está impaga y se vuelve a generar.
    """

    def dispatch(self, request, *args, **kwargs):
        expensa = self.get_object()
        try:
            servicios.validar_sin_detalle(expensa)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect('expensas:detalle', pk=expensa.pk)
        return super().dispatch(request, *args, **kwargs)


class ExpensaUpdateView(SoloStaffMixin, SoloImpagaMixin, SinDetalleMixin, UpdateView):
    """Cambia unidad, período y monto. El pago se registra aparte (RegistrarPagoView)."""
    model = Expensa
    form_class = ExpensaForm          # sus campos no incluyen pagada ni fecha_pago

    def form_valid(self, form):
        # El servicio guarda y anula los cupones pendientes (tenían el monto viejo).
        try:
            self.object = servicios.actualizar_expensa(form.save(commit=False))
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)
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
    """
    Dos pasos en la misma pantalla:
    1. GET ?mes=&anio=: muestra los gastos del período elegido y su total.
    2. POST (con ese mes y año ocultos): confirma y genera.
    """
    form_class = GenerarExpensasForm
    template_name = 'expensas/expensa_generar.html'

    def periodo(self, form):
        """El período que se está mirando: el del POST si es válido; si no, el de la URL."""
        if form.is_bound and form.is_valid():
            return form.cleaned_data['mes'], form.cleaned_data['anio']
        return periodo_elegido(self.request.GET)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        mes, anio = self.periodo(contexto['form'])
        gastos = list(servicios.gastos_del_periodo(mes, anio))
        unidades = Unidad.objects.select_related('titular')
        contexto.update(contexto_de_periodo(mes, anio))
        contexto.update({
            'gastos': gastos,
            'total_gastos': servicios.total_de_gastos(gastos),
            'emitido': servicios.periodo_emitido(mes, anio),
            'unidades': unidades,
            'suma_porcentajes': unidades.aggregate(total=Sum('porcentaje'))['total'] or 0,
        })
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


# ---------------------------------------------------------------------------
# Gastos del edificio (solo administración)
# ---------------------------------------------------------------------------

def url_gastos(mes, anio):
    """El listado de Gastos parado en ese período."""
    return f"{reverse('expensas:gastos')}?mes={mes}&anio={anio}"


def url_nuevo_gasto(mes, anio):
    """Nuevo gasto con el período ya elegido (el form arranca en ese mes y año)."""
    return f"{reverse('expensas:gasto_crear')}?mes={mes}&anio={anio}"


def contexto_de_periodo(mes, anio):
    """Lo que necesitan Gastos y Generar para el navegador y el estado vacío."""
    return {
        'mes': mes,
        'anio': anio,
        'periodo': f'{mes:02d}/{anio}',
        'navegacion': servicios.navegacion_de_periodo(mes, anio),
        'selector': SelectorPeriodoForm(mes, anio),
        'url_cargar_gastos': url_nuevo_gasto(mes, anio),
    }


class GastoListView(SoloStaffMixin, ListView):
    template_name = 'expensas/gasto_list.html'
    context_object_name = 'gastos'

    def get_queryset(self):
        self.mes, self.anio = periodo_elegido(self.request.GET)
        return servicios.gastos_del_periodo(self.mes, self.anio)

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        gastos = list(contexto['gastos'])
        mes_siguiente, anio_siguiente = servicios.periodo_siguiente(self.mes, self.anio)
        contexto.update(contexto_de_periodo(self.mes, self.anio))
        contexto.update({
            'gastos': gastos,
            'grafico': servicios.grafico_gastos_del_periodo(gastos, self.mes, self.anio),
            'periodo_siguiente': f'{mes_siguiente:02d}/{anio_siguiente}',
            'url_periodo_siguiente': url_gastos(mes_siguiente, anio_siguiente),
            'total': servicios.total_de_gastos(gastos),
            'emitido': servicios.periodo_emitido(self.mes, self.anio),
        })
        return contexto


class PeriodoAbiertoMixin:
    """
    Editar y eliminar un gasto solo si su período no está emitido (la regla está
    en servicios.validar_gasto_modificable). Corta en dispatch: vale para GET y POST.
    Va DESPUÉS de SoloStaffMixin, como SoloImpagaMixin.
    """

    def dispatch(self, request, *args, **kwargs):
        gasto = self.get_object()
        try:
            servicios.validar_gasto_modificable(gasto)
        except ValidationError as error:
            messages.error(request, error.messages[0])
            return redirect(url_gastos(gasto.mes, gasto.anio))
        return super().dispatch(request, *args, **kwargs)


class GuardarGastoMixin:
    """Alta y edición guardan por el servicio (que vuelve a validar el período)."""
    model = Gasto
    form_class = GastoForm
    template_name = 'expensas/gasto_form.html'

    def form_valid(self, form):
        try:
            self.object = servicios.guardar_gasto(form.save(commit=False))
        except ValidationError as error:
            form.add_error(None, error)
            return self.form_invalid(form)
        messages.success(self.request, f'Gasto "{self.object.concepto}" guardado en {self.object.periodo}.')
        return redirect(url_gastos(self.object.mes, self.object.anio))

    def get_context_data(self, **kwargs):
        contexto = super().get_context_data(**kwargs)
        contexto['categoria_otros'] = Gasto.Categoria.OTROS.value
        if self.object is not None:
            contexto['url_volver'] = url_gastos(self.object.mes, self.object.anio)
        else:
            contexto['url_volver'] = url_gastos(*periodo_elegido(self.request.GET))
        return contexto


class GastoCreateView(SoloStaffMixin, GuardarGastoMixin, CreateView):
    def get_initial(self):
        mes, anio = periodo_elegido(self.request.GET)
        return {'mes': mes, 'anio': anio}


class GastoUpdateView(SoloStaffMixin, PeriodoAbiertoMixin, GuardarGastoMixin, UpdateView):
    pass


class GastoDeleteView(SoloStaffMixin, PeriodoAbiertoMixin, DeleteView):
    """GET: confirmación. POST (con CSRF): elimina."""
    model = Gasto
    template_name = 'expensas/gasto_confirm_delete.html'
    context_object_name = 'gasto'

    def form_valid(self, form):
        try:
            servicios.eliminar_gasto(self.object)
        except ValidationError as error:
            messages.error(self.request, error.messages[0])
        else:
            messages.success(self.request, 'Gasto eliminado.')
        return redirect(url_gastos(self.object.mes, self.object.anio))


class ExpensaPdfView(SoloStaffMixin, DetailView):
    """PDF de cualquier expensa, para la administración (solo staff)."""
    model = Expensa
    http_method_names = ['get']

    def get(self, request, *args, **kwargs):
        return respuesta_pdf(self.get_object())
