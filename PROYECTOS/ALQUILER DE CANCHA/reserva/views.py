from datetime import date, datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import DeleteView, DetailView, ListView

from cancha.models import Cancha
from cliente.models import Cliente
from cuentas.permisos import AdminRequiredMixin, admin_required

from .models import Reserva
from .turnos import generar_turnos, turnos_ocupados


def _parsear_fecha(fecha_str):
    if not fecha_str:
        return None
    try:
        return date.fromisoformat(fecha_str)
    except ValueError:
        return None


class ReservaListView(AdminRequiredMixin, ListView):
    model = Reserva
    template_name = "reserva/reserva_list.html"
    context_object_name = "reservas"
    paginate_by = 10

    def get_queryset(self):
        queryset = (
            Reserva.objects.select_related("cliente", "cancha")
            .all()
            .order_by("fecha", "hora_inicio")
        )

        estado = self.request.GET.get("estado")
        fecha = self.request.GET.get("fecha")
        cancha = self.request.GET.get("cancha")
        cliente = self.request.GET.get("cliente")

        if estado:
            queryset = queryset.filter(estado=estado)

        if fecha:
            queryset = queryset.filter(fecha=fecha)

        if cancha:
            queryset = queryset.filter(cancha_id=cancha)

        if cliente:
            queryset = queryset.filter(cliente_id=cliente)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["estados"] = Reserva.Estado.choices
        context["estado_seleccionado"] = self.request.GET.get("estado", "")
        context["fecha_seleccionada"] = self.request.GET.get("fecha", "")
        return context


class ReservaDetailView(AdminRequiredMixin, DetailView):
    model = Reserva
    template_name = "reserva/reserva_detail.html"
    context_object_name = "reserva"

    def get_queryset(self):
        return Reserva.objects.select_related("cliente", "cancha")


def _turno_desde_post(request, turnos, ocupados):
    """Valida el turno elegido; devuelve (hora_inicio, error) con error=None si es válido."""
    turno_str = request.POST.get("turno")
    try:
        hora_inicio = time.fromisoformat(turno_str) if turno_str else None
    except ValueError:
        hora_inicio = None
    if hora_inicio not in turnos or hora_inicio in ocupados:
        return None, "Elegí un turno disponible."
    return hora_inicio, None


@admin_required
def reserva_create_admin(request):
    canchas = Cancha.objects.select_related("sede").order_by("sede__nombre", "numero_cancha")
    clientes = Cliente.objects.order_by("apellido", "nombre")

    cancha_id = request.POST.get("cancha") or request.GET.get("cancha")
    fecha_str = request.POST.get("fecha") or request.GET.get("fecha")
    cliente_id = request.POST.get("cliente") or request.GET.get("cliente")

    cancha = canchas.filter(pk=cancha_id).first() if cancha_id else None
    fecha = _parsear_fecha(fecha_str)
    turnos = generar_turnos() if cancha and fecha else []
    ocupados = turnos_ocupados(cancha, fecha)

    if request.method == "POST" and cancha and fecha:
        cliente = clientes.filter(pk=cliente_id).first()
        hora_inicio, error = _turno_desde_post(request, turnos, ocupados)
        if not cliente:
            messages.error(request, "Elegí un cliente.")
        elif error:
            messages.error(request, error)
        else:
            hora_fin = (datetime.combine(fecha, hora_inicio) + timedelta(hours=1)).time()
            reserva = Reserva(cliente=cliente, cancha=cancha, fecha=fecha,
                               hora_inicio=hora_inicio, hora_fin=hora_fin,
                               estado=request.POST.get("estado", Reserva.Estado.PENDIENTE))
            try:
                reserva.full_clean()
            except ValidationError:
                messages.error(request, "Ese turno ya no está disponible. Elegí otro.")
            else:
                reserva.save()
                messages.success(request, "Reserva creada correctamente.")
                return redirect("reserva:reserva_list")

    return render(request, "reserva/reserva_form_admin.html", {
        "canchas": canchas, "clientes": clientes, "estados": Reserva.Estado.choices,
        "cancha_seleccionada": cancha, "cliente_seleccionado": cliente_id,
        "fecha_seleccionada": fecha_str or "", "fecha": fecha,
        "turnos": turnos, "ocupados": ocupados, "turno_actual": None,
        "estado_seleccionado": request.POST.get("estado", Reserva.Estado.PENDIENTE),
        "hoy": timezone.localdate(), "reserva": None,
    })


@admin_required
def reserva_update_admin(request, pk):
    reserva = get_object_or_404(Reserva, pk=pk)
    canchas = Cancha.objects.select_related("sede").order_by("sede__nombre", "numero_cancha")
    clientes = Cliente.objects.order_by("apellido", "nombre")

    cancha_id = request.POST.get("cancha") or request.GET.get("cancha") or reserva.cancha_id
    fecha_str = request.POST.get("fecha") or request.GET.get("fecha") or str(reserva.fecha)
    cliente_id = request.POST.get("cliente") or request.GET.get("cliente") or reserva.cliente_id
    estado_actual = request.POST.get("estado") or reserva.estado

    cancha = canchas.filter(pk=cancha_id).first() if cancha_id else None
    fecha = _parsear_fecha(fecha_str)
    turnos = generar_turnos() if cancha and fecha else []
    ocupados = turnos_ocupados(cancha, fecha, excluir_pk=reserva.pk)
    turno_actual = reserva.hora_inicio if (cancha == reserva.cancha and fecha == reserva.fecha) else None

    if request.method == "POST" and cancha and fecha:
        cliente = clientes.filter(pk=cliente_id).first()
        hora_inicio, error = _turno_desde_post(request, turnos, ocupados)
        if not cliente:
            messages.error(request, "Elegí un cliente.")
        elif error:
            messages.error(request, error)
        else:
            hora_fin = (datetime.combine(fecha, hora_inicio) + timedelta(hours=1)).time()
            reserva.cliente = cliente
            reserva.cancha = cancha
            reserva.fecha = fecha
            reserva.hora_inicio = hora_inicio
            reserva.hora_fin = hora_fin
            reserva.estado = estado_actual
            try:
                reserva.full_clean()
            except ValidationError:
                messages.error(request, "Ese turno ya no está disponible. Elegí otro.")
            else:
                reserva.save()
                messages.success(request, "Reserva actualizada correctamente.")
                return redirect("reserva:reserva_list")

    return render(request, "reserva/reserva_form_admin.html", {
        "canchas": canchas, "clientes": clientes, "estados": Reserva.Estado.choices,
        "cancha_seleccionada": cancha, "cliente_seleccionado": str(cliente_id),
        "fecha_seleccionada": fecha_str or "", "fecha": fecha,
        "turnos": turnos, "ocupados": ocupados, "turno_actual": turno_actual,
        "estado_seleccionado": estado_actual,
        "hoy": timezone.localdate(), "reserva": reserva,
    })


class ReservaDeleteView(AdminRequiredMixin, DeleteView):
    model = Reserva
    template_name = "reserva/reserva_confirm_delete.html"
    success_url = reverse_lazy("reserva:reserva_list")

    def form_valid(self, form):
        messages.success(self.request, "Reserva eliminada correctamente.")
        return super().form_valid(form)


class ReservaConfirmarView(AdminRequiredMixin, View):
    def post(self, request, pk):
        reserva = get_object_or_404(Reserva, pk=pk)

        if reserva.estado == Reserva.Estado.PENDIENTE:
            reserva.estado = Reserva.Estado.CONFIRMADA
            reserva.save()
            messages.success(request, "Reserva confirmada correctamente.")
        else:
            messages.warning(request, "Solo se pueden confirmar reservas pendientes.")

        return redirect("reserva:reserva_detail", pk=reserva.pk)


class ReservaCancelarView(AdminRequiredMixin, View):
    def post(self, request, pk):
        reserva = get_object_or_404(Reserva, pk=pk)

        if reserva.estado in [Reserva.Estado.PENDIENTE, Reserva.Estado.CONFIRMADA]:
            reserva.estado = Reserva.Estado.CANCELADA
            reserva.save()
            messages.success(request, "Reserva cancelada correctamente.")
        else:
            messages.warning(request, "Esta reserva ya no puede cancelarse.")

        return redirect("reserva:reserva_detail", pk=reserva.pk)


class ReservaCompletarView(AdminRequiredMixin, View):
    def post(self, request, pk):
        reserva = get_object_or_404(Reserva, pk=pk)

        if reserva.estado == Reserva.Estado.CONFIRMADA:
            reserva.estado = Reserva.Estado.COMPLETADA
            reserva.save()
            messages.success(request, "Reserva marcada como completada.")
        else:
            messages.warning(request, "Solo se pueden completar reservas confirmadas.")

        return redirect("reserva:reserva_detail", pk=reserva.pk)


class MisReservasListView(LoginRequiredMixin, ListView):
    """Autoservicio: un cliente logueado ve únicamente sus propias reservas."""

    model = Reserva
    template_name = "reserva/mis_reservas.html"
    context_object_name = "reservas"
    paginate_by = 10

    def get_queryset(self):
        cliente = getattr(self.request.user, "cliente", None)
        if cliente is None:
            return Reserva.objects.none()
        return (
            Reserva.objects.select_related("cancha", "cancha__sede")
            .filter(cliente=cliente)
            .order_by("-fecha", "-hora_inicio")
        )


@login_required
def reserva_create_cliente(request):
    """Autoservicio: cancha -> fecha -> turno de una hora (sin horarios libres)."""
    cliente = getattr(request.user, "cliente", None)
    if cliente is None:
        messages.error(request, "Tu cuenta todavía no tiene un perfil de cliente asociado.")
        return redirect("inicio")

    canchas = Cancha.objects.select_related("sede").order_by("sede__nombre", "numero_cancha")

    cancha_id = request.POST.get("cancha") or request.GET.get("cancha")
    fecha_str = request.POST.get("fecha") or request.GET.get("fecha")

    cancha = canchas.filter(pk=cancha_id).first() if cancha_id else None
    fecha = _parsear_fecha(fecha_str)

    turnos = generar_turnos() if cancha and fecha else []
    ocupados = turnos_ocupados(cancha, fecha)
    hoy = timezone.localdate()

    if request.method == "POST" and cancha and fecha:
        hora_inicio, error = _turno_desde_post(request, turnos, ocupados)
        if error:
            messages.error(request, error)
        else:
            hora_fin = (datetime.combine(fecha, hora_inicio) + timedelta(hours=1)).time()
            reserva = Reserva(cliente=cliente, cancha=cancha, fecha=fecha,
                               hora_inicio=hora_inicio, hora_fin=hora_fin)
            try:
                reserva.full_clean()
            except ValidationError:
                messages.error(request, "Ese turno ya no está disponible. Elegí otro.")
            else:
                reserva.save()
                messages.success(request, "¡Reserva creada! Ya la ves en Mis reservas.")
                return redirect("reserva:mis_reservas")

    return render(request, "reserva/reserva_form_cliente.html", {
        "canchas": canchas,
        "cancha_seleccionada": cancha,
        "fecha_seleccionada": fecha_str or "",
        "fecha": fecha,
        "turnos": turnos,
        "ocupados": ocupados,
        "hoy": hoy,
    })
