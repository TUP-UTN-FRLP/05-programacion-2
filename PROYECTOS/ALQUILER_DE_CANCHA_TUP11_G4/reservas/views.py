from datetime import date, datetime, timedelta
from decimal import Decimal
from django.utils.dateparse import parse_date

from reservas.servicios import obtener_bloques_horarios

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from canchas.models import Cancha
from reservas.forms import (
    ConfiguracionHorarioForm,
    ReservaForm,
    ReservaPublicaForm,
)
from reservas.models import ConfiguracionHorario, Reserva


@login_required
def reserva_lista(request):
    reservas = Reserva.objects.select_related(
        "cliente",
        "cancha",
        "cancha__canchabasquet",
        "cancha__canchafutbol",
    ).all()
    config_horario = ConfiguracionHorario.obtener_activa()
    return render(
        request,
        "reservas/lista.html",
        {
            "reservas": reservas,
            "config_horario": config_horario,
        },
    )


@login_required
def configurar_horarios(request):
    config = ConfiguracionHorario.obtener_activa()

    if request.method == "POST":
        form = ConfiguracionHorarioForm(request.POST, instance=config)
        if form.is_valid():
            form.save()
            messages.success(
                request,
                "Configuración de horarios actualizada correctamente.",
            )
            return redirect("reservas:horarios")
        messages.error(
            request,
            "Por favor corregí los errores en la configuración horaria.",
        )
    else:
        form = ConfiguracionHorarioForm(instance=config)

    return render(
        request,
        "reservas/horarios.html",
        {
            "form": form,
            "config_horario": config,
        },
    )


@login_required
def reserva_detalle(request, pk):
    reserva = get_object_or_404(
        Reserva.objects.select_related(
            "cliente",
            "cancha",
            "cancha__canchabasquet",
            "cancha__canchafutbol",
        ),
        pk=pk,
    )
    return render(request, "reservas/detalle.html", {"reserva": reserva})


@login_required
def reserva_crear(request):
    if request.method == "POST":
        form = ReservaForm(request.POST)
        if form.is_valid():
            reserva = form.save()
            messages.success(
                request,
                f"Reserva para '{reserva.cancha.nombre}' creada "
                "correctamente.",
            )
            return redirect("reservas:detalle", pk=reserva.pk)
        messages.error(
            request,
            "Por favor corregí los errores del formulario.",
        )
    else:
        initial_data = {}
        if request.GET.get("cancha"):
            initial_data["cancha"] = request.GET.get("cancha")
        if request.GET.get("fecha"):
            initial_data["fecha"] = request.GET.get("fecha")
        if request.GET.get("hora_inicio"):
            initial_data["hora_inicio"] = request.GET.get("hora_inicio")

        form = ReservaForm(initial=initial_data)
        if initial_data.get("hora_inicio") and "hora_inicio" in form.fields:
            form.fields["hora_inicio"].initial = initial_data["hora_inicio"]

    return render(
        request,
        "reservas/formulario.html",
        {
            "form": form,
            "titulo_pagina": "Nueva reserva",
            "texto_boton": "Guardar reserva",
        },
    )


@login_required
def reserva_editar(request, pk):
    reserva = get_object_or_404(
        Reserva.objects.select_related("cliente", "cancha"),
        pk=pk,
    )

    if request.method == "POST":
        form = ReservaForm(request.POST, instance=reserva)
        if form.is_valid():
            reserva_actualizada = form.save()
            messages.success(
                request,
                f"Reserva #{reserva_actualizada.pk} actualizada "
                "correctamente.",
            )
            return redirect("reservas:detalle", pk=reserva_actualizada.pk)
        messages.error(
            request,
            "Por favor corregí los errores del formulario.",
        )
    else:
        form = ReservaForm(instance=reserva)

    return render(
        request,
        "reservas/formulario.html",
        {
            "form": form,
            "reserva": reserva,
            "titulo_pagina": f"Editar reserva #{reserva.pk}",
            "texto_boton": "Guardar cambios",
        },
    )


@login_required
def reserva_eliminar(request, pk):
    reserva = get_object_or_404(
        Reserva.objects.select_related("cliente", "cancha"),
        pk=pk,
    )

    if request.method == "POST":
        reserva_id = reserva.pk
        reserva.delete()
        messages.success(
            request,
            f"Reserva #{reserva_id} eliminada correctamente.",
        )
        return redirect("reservas:lista")

    return render(
        request,
        "reservas/confirmar_eliminar.html",
        {"reserva": reserva},
    )


def reserva_publica(request):
    canchas_disponibles = Cancha.objects.select_related(
        "canchabasquet",
        "canchafutbol",
    ).filter(estado=True)
    config_horario = ConfiguracionHorario.obtener_activa()

    reserva_confirmada = None

    if request.method == "POST":
        form = ReservaPublicaForm(request.POST)
        if form.is_valid():
            reserva_confirmada = form.guardar_reserva()
            messages.success(
                request,
                "¡Tu reserva fue registrada correctamente!",
            )
            form = ReservaPublicaForm()
        else:
            messages.error(
                request,
                "No pudimos confirmar la reserva. Revisá los datos "
                "ingresados.",
            )
    else:
        form = ReservaPublicaForm()

    return render(
        request,
        "reservas/publica.html",
        {
            "form": form,
            "canchas_disponibles": canchas_disponibles,
            "reserva_confirmada": reserva_confirmada,
            "config_horario": config_horario,
        },
    )


@login_required
def reserva_grilla(request):
    # 1. Determinar fecha (por defecto hoy)
    fecha_str = request.GET.get("fecha")
    fecha_actual = date.today()
    if fecha_str:
        parsed = parse_date(fecha_str)
        if parsed:
            fecha_actual = parsed

    # Fechas para navegación
    fecha_anterior = fecha_actual - timedelta(days=1)
    fecha_siguiente = fecha_actual + timedelta(days=1)

    # 2. Configuración horaria y canchas activas
    config = ConfiguracionHorario.obtener_activa()
    canchas = Cancha.objects.select_related(
        "canchabasquet", "canchafutbol"
    ).filter(estado=True)

    # 3. Obtener reservas del día
    reservas_del_dia = (
        Reserva.objects.filter(fecha=fecha_actual, cancha__estado=True)
        .select_related("cliente", "cancha")
        .order_by("hora_inicio", "id")
    )

    # 4. Construir lista de horas en punto del día según bloques abiertos
    bloques = obtener_bloques_horarios(fecha_actual, config=config)

    horas_en_punto = []
    for inicio_b, fin_b in bloques:
        actual = inicio_b
        while actual + timedelta(hours=1) <= fin_b:
            if actual.minute == 0 and actual.second == 0:
                horas_en_punto.append(actual.time())
            actual += timedelta(hours=1)

    # 5.Mapear reservas por(cancha_id,hora_time)para acceso rápido en la grilla
    matriz_reservas = {}
    for res in reservas_del_dia:
        h_inicio = res.hora_inicio
        for i in range(res.horas):
            h_actual = (
                datetime.combine(fecha_actual, h_inicio) + timedelta(hours=i)
            ).time()
            matriz_reservas[(res.cancha_id, h_actual)] = {
                "reserva": res,
                "es_inicio": (i == 0),
                "duracion": res.horas,
            }

    # 6. Construir filas para la UI
    filas_grilla = []
    for h in horas_en_punto:
        celdas_cancha = []
        for cancha in canchas:
            res_info = matriz_reservas.get((cancha.id, h))
            celdas_cancha.append({
                "cancha": cancha,
                "res_info": res_info,
            })
        filas_grilla.append({
            "hora": h,
            "celdas": celdas_cancha,
        })

    total_recaudado = sum(
        (res.monto_total for res in reservas_del_dia), Decimal("0.00")
    )
    total_reservas = reservas_del_dia.count()

    return render(
        request,
        "reservas/grilla.html",
        {
            "fecha_actual": fecha_actual,
            "fecha_anterior": fecha_anterior,
            "fecha_siguiente": fecha_siguiente,
            "canchas": canchas,
            "filas_grilla": filas_grilla,
            "config_horario": config,
            "total_reservas": total_reservas,
            "total_recaudado": total_recaudado,
        },
    )
