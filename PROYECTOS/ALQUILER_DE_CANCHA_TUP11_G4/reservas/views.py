from datetime import date, timedelta, time
from decimal import Decimal
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.urls import reverse

from reservas.servicios import construir_grilla_diaria

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from canchas.models import Cancha
from reservas.forms import (
    ConfiguracionHorarioForm,
    ReservaForm,
    ReservaPublicaForm,
    Reserva,
    ConfiguracionHorario,
)

from django.http import JsonResponse
from reservas.servicios import (
    obtener_duraciones_disponibles,
    obtener_horas_en_punto_disponibles,
)


@login_required
def reserva_lista(request):
    vista = request.GET.get("vista", "activas").strip().lower()
    if vista not in {"activas", "historial"}:
        vista = "activas"

    reservas_qs = Reserva.objects.select_related(
        "cliente",
        "cancha",
        "cancha__canchabasquet",
        "cancha__canchafutbol",
    )

    if vista == "historial":
        reservas = reservas_qs.filter(
            estado=Reserva.ESTADO_PAGADO
        ).order_by("-fecha", "-hora_inicio", "-id")
    else:
        reservas = reservas_qs.exclude(
            estado=Reserva.ESTADO_PAGADO
        ).order_by("fecha", "hora_inicio", "id")

    config_horario = ConfiguracionHorario.obtener_activa()
    return render(
        request,
        "reservas/lista.html",
        {
            "reservas": reservas,
            "config_horario": config_horario,
            "vista": vista,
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


@login_required
def reserva_avanzar_estado(request, pk):
    reserva = get_object_or_404(Reserva, pk=pk)
    vista_actual = request.POST.get("vista") or request.GET.get(
        "vista", "activas"
    )
    if vista_actual not in {"activas", "historial"}:
        vista_actual = "activas"

    if request.method == "POST":
        proximo_estado = reserva.siguiente_estado
        if proximo_estado:
            reserva.estado = proximo_estado
            reserva.save(update_fields=["estado"])
            messages.success(
                request,
                f"Reserva #{reserva.pk} actualizada a "
                f"'{reserva.get_estado_display()}'.",
            )
        else:
            messages.info(
                request,
                f"La reserva #{reserva.pk} ya tiene el pago completado.",
            )

    return redirect(f"{reverse('reservas:lista')}?vista={vista_actual}")


def reserva_publica(request):
    hoy = timezone.localdate()
    fecha_str = request.GET.get("fecha")
    fecha_grilla = hoy
    if fecha_str:
        parsed = parse_date(fecha_str)
        if parsed and parsed >= hoy:
            fecha_grilla = parsed

    if request.method == "POST":
        fecha_post = parse_date(request.POST.get("fecha") or "")
        if fecha_post and fecha_post >= hoy:
            fecha_grilla = fecha_post

    fecha_anterior = fecha_grilla - timedelta(days=1)
    fecha_siguiente = fecha_grilla + timedelta(days=1)
    puede_retroceder = fecha_grilla > hoy

    deporte_filtro = request.GET.get("deporte", "").strip().lower()
    hora_filtro_raw = request.GET.get("hora", "").strip()

    canchas_disponibles = Cancha.objects.select_related(
        "canchabasquet",
        "canchafutbol",
    ).filter(estado=True)

    if deporte_filtro == "futbol":
        canchas_disponibles = canchas_disponibles.filter(
            canchafutbol__isnull=False
        )
    elif deporte_filtro == "basquet":
        canchas_disponibles = canchas_disponibles.filter(
            canchabasquet__isnull=False
        )

    config_horario = ConfiguracionHorario.obtener_activa()
    datos_grilla = construir_grilla_diaria(
        fecha_grilla,
        canchas=canchas_disponibles,
        config=config_horario,
    )

    horas_validas_str = {
        fila["hora"].strftime("%H:%M") for fila in datos_grilla["filas_grilla"]
    }
    hora_filtro = (
        hora_filtro_raw if hora_filtro_raw in horas_validas_str else ""
    )

    reserva_confirmada = None

    if request.method == "POST":
        form = ReservaPublicaForm(request.POST)
        if form.is_valid():
            reserva_confirmada = form.guardar_reserva()
            messages.success(
                request,
                "¡Tu reserva fue registrada correctamente!",
            )
            form = ReservaPublicaForm(initial={"fecha": fecha_grilla})
        else:
            messages.error(
                request,
                "No pudimos confirmar la reserva. Revisá los datos "
                "ingresados.",
            )
    else:
        initial_data = {"fecha": fecha_grilla}
        if request.GET.get("cancha"):
            initial_data["cancha"] = request.GET.get("cancha")
        form = ReservaPublicaForm(initial=initial_data)
        hora_preseleccionada = request.GET.get("hora_inicio") or hora_filtro
        if hora_preseleccionada and "hora_inicio" in form.fields:
            form.fields["hora_inicio"].initial = hora_preseleccionada

    return render(
        request,
        "reservas/publica.html",
        {
            "form": form,
            "canchas_disponibles": canchas_disponibles,
            "reserva_confirmada": reserva_confirmada,
            "config_horario": config_horario,
            "fecha_grilla": fecha_grilla,
            "fecha_anterior": fecha_anterior,
            "fecha_siguiente": fecha_siguiente,
            "hoy": hoy,
            "puede_retroceder": puede_retroceder,
            "filas_grilla": datos_grilla["filas_grilla"],
            "deporte_filtro": deporte_filtro,
            "hora_filtro": hora_filtro,
        },
    )


@login_required
def reserva_grilla(request):
    fecha_str = request.GET.get("fecha")
    fecha_actual = date.today()
    if fecha_str:
        parsed = parse_date(fecha_str)
        if parsed:
            fecha_actual = parsed

    fecha_anterior = fecha_actual - timedelta(days=1)
    fecha_siguiente = fecha_actual + timedelta(days=1)

    config = ConfiguracionHorario.obtener_activa()
    datos_grilla = construir_grilla_diaria(fecha_actual, config=config)
    reservas_del_dia = datos_grilla["reservas_del_dia"]

    total_recaudado = sum(
        (res.monto_total for res in reservas_del_dia), Decimal("0.00")
    )
    total_reservas = len(reservas_del_dia)

    return render(
        request,
        "reservas/grilla.html",
        {
            "fecha_actual": fecha_actual,
            "fecha_anterior": fecha_anterior,
            "fecha_siguiente": fecha_siguiente,
            "canchas": datos_grilla["canchas"],
            "filas_grilla": datos_grilla["filas_grilla"],
            "config_horario": config,
            "total_reservas": total_reservas,
            "total_recaudado": total_recaudado,
        },
    )


def horas_disponibles_api(request):
    cancha_id = request.GET.get("cancha")
    fecha_str = request.GET.get("fecha")
    horas_raw = request.GET.get("horas", "1")
    hora_inicio_str = request.GET.get("hora_inicio", "").strip()
    excluir_id = request.GET.get("excluir_reserva")

    fecha = parse_date(fecha_str) if fecha_str else None
    if not cancha_id or not fecha:
        return JsonResponse({"horas": [], "duraciones": [1, 2, 3]})

    cancha = Cancha.objects.filter(pk=cancha_id, estado=True).first()
    if not cancha:
        return JsonResponse({"horas": [], "duraciones": [1, 2, 3]})

    try:
        horas = int(horas_raw)
    except (ValueError, TypeError):
        horas = 1

    excluir_reserva = None
    if excluir_id:
        excluir_reserva = Reserva.objects.filter(pk=excluir_id).first()

    config = ConfiguracionHorario.obtener_activa()
    disponibles = obtener_horas_en_punto_disponibles(
        fecha=fecha,
        cancha=cancha,
        horas=horas,
        excluir_reserva=excluir_reserva,
        config=config,
    )

    duraciones = [1, 2, 3]
    if hora_inicio_str:
        try:
            hh, mm = map(int, hora_inicio_str.split(":"))
            duraciones = obtener_duraciones_disponibles(
                fecha=fecha,
                cancha=cancha,
                hora_inicio=time(hh, mm),
                excluir_reserva=excluir_reserva,
                config=config,
            )
        except (ValueError, TypeError):
            duraciones = [1, 2, 3]

    return JsonResponse({
        "horas": [h.strftime("%H:%M") for h in disponibles],
        "duraciones": duraciones,
    })
