"""Vistas de reservas (FBV). Las reglas viven en servicios.py y en el modelo.

También están las páginas públicas que necesitan datos de reservas: la portada y la
búsqueda por fechas (D-56, D-60). Esta app es la única que conoce a las otras dos.
"""
import mimetypes
from datetime import timedelta
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Min, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from habitaciones.models import Habitacion
from habitaciones.precios import en_pesos
from huespedes.mensajes import leer_respuesta
from huespedes.models import Huesped

from . import eventos, servicios
from .forms import (
    AceptarPedidoForm, AcompananteForm, BusquedaDisponibilidadForm, DatosReservaForm, DescuentoForm,
    DevolucionForm, EventoForm, FiltroReservasForm, MarcaForm, MoverReservaForm, PagoForm, PedidoForm,
    RecuperarForm, RespuestaForm, ResenaForm, RevisionForm,
)
from .models import Acompanante, Evento, Pago, Pedido, Reserva, Resena


def mostrar_errores(request, error):
    """Pasa cada mensaje de un ValidationError de las reglas a messages.error (D-09)."""
    for mensaje in error.messages:
        messages.error(request, mensaje)


def errores_al_formulario(form, error):
    """Los errores de Reserva.clean() vienen por campo (ingreso, egreso): van al formulario."""
    for campo, mensajes in error.message_dict.items():
        for mensaje in mensajes:
            form.add_error(campo if campo in form.fields else None, mensaje)


def consulta_de(datos, **extra):
    """Las fechas y las personas de una búsqueda, para el final de una dirección."""
    return urlencode({
        "ingreso": datos["ingreso"].isoformat(),
        "egreso": datos["egreso"].isoformat(),
        "personas": datos["personas"],
        **extra,
    })


def de_quien(reserva):
    """De quién es la reserva, para encabezar los formularios: Ana Ruiz · Hab. 101."""
    return f"{reserva.huesped.nombre} · Hab. {reserva.habitacion.numero}"


def _enlace_opinion(request, reserva):
    """URL completa para pedir una opinión: solo si la estadía terminó y todavía no opinó. Si no, None."""
    if reserva is None or not reserva.termino or Resena.objects.filter(reserva=reserva).exists():
        return None
    return request.build_absolute_uri(servicios.enlace_para_opinar(reserva))


def portada(request):
    """Portada pública: buscador por fechas, las más reservadas y datos útiles para el viajero."""
    activas = Habitacion.objects.filter(activo=True)
    mas_reservadas = list(servicios.habitaciones_mas_reservadas(3))
    minimo = activas.aggregate(minimo=Min("precio_noche"))["minimo"]
    return render(request, "reservas/portada.html", {
        "buscador": BusquedaDisponibilidadForm(),
        # Si todavía no hay reservas, se muestran algunas habitaciones con un título honesto (2.1).
        "destacadas": mas_reservadas or list(activas.prefetch_related("comodidades")[:3]),
        "son_las_mas_reservadas": bool(mas_reservadas),
        "precio_desde": minimo,
        "lugares": servicios.lugares_en_total(),  # cuánta gente entra: "Eventos y grupos"
        "opiniones": list(servicios.opiniones_publicadas()[:3]),
        "resumen_opiniones": servicios.resumen_de_opiniones(),
    })


def disponibilidad(request):
    """Búsqueda pública "¿hay lugar?": habitaciones libres en esas fechas, con su total (D-60)."""
    form = BusquedaDisponibilidadForm(request.GET or None)
    resultados = None   # None = todavía no se buscó; [] = se buscó y no hay lugar
    pedida = None       # habitación que viene de la caja de reserva del detalle
    elegida = None      # su resultado, si está libre
    consulta = ""       # fechas y personas para armar los links de "Reservar"
    combinacion = None  # grupos: varias habitaciones juntas, si ninguna sola alcanza
    otras_fechas = []   # si no hay ni habitación ni combinación: fechas cercanas con lugar
    if form.is_valid():
        datos = form.cleaned_data
        pedida = datos.get("habitacion")
        try:
            resultados = servicios.habitaciones_disponibles(
                datos["ingreso"], datos["egreso"], datos["personas"],
            )
        except ValidationError as error:
            errores_al_formulario(form, error)
        else:
            consulta = consulta_de(datos)
            for resultado in resultados:
                if resultado["habitacion"] == pedida:
                    elegida = resultado
            if not resultados:
                combinacion = servicios.combinar_habitaciones(datos["ingreso"], datos["egreso"], datos["personas"])
                if combinacion is None:
                    otras_fechas = servicios.otras_fechas_con_lugar(
                        datos["ingreso"], datos["egreso"], datos["personas"],
                    )
    return render(request, "reservas/disponibilidad.html", {
        "form": form,
        "resultados": resultados,
        "pedida": pedida,
        "elegida": elegida,
        "consulta": consulta,
        "combinacion": combinacion,
        "otras_fechas": otras_fechas,
    })


@login_required
def panel(request):
    """Panel "Hoy" del personal: lo primero que se ve al entrar (D-61)."""
    servicios.dar_de_baja_a_quienes_no_pagaron()
    return render(request, "reservas/panel.html", servicios.resumen_de_hoy())


@login_required
def listar_reservas(request):
    """Listado paginado con filtros validados por FiltroReservasForm."""
    servicios.dar_de_baja_a_quienes_no_pagaron()
    reservas = servicios.reservas_para_el_listado()
    form = FiltroReservasForm(request.GET)
    form.is_valid()  # los campos inválidos quedan fuera de cleaned_data
    datos = form.cleaned_data
    estado = datos.get("estado")
    ahora = timezone.now()
    if estado == FiltroReservasForm.VENCIDA:
        reservas = reservas.filter(estado=Reserva.PENDIENTE, vence_en__lte=ahora)
    elif estado == Reserva.PENDIENTE:
        reservas = reservas.filter(estado=Reserva.PENDIENTE, vence_en__gt=ahora)
    elif estado:
        reservas = reservas.filter(estado=estado)
    if datos.get("habitacion"):
        reservas = reservas.filter(habitacion=datos["habitacion"])
    if datos.get("huesped"):
        reservas = reservas.filter(huesped=datos["huesped"])
    if datos.get("q"):
        reservas = reservas.filter(
            Q(huesped__nombre__icontains=datos["q"])
            | Q(huesped__documento__icontains=datos["q"])
            | Q(huesped__telefono__icontains=datos["q"])
        )
    page_obj = Paginator(reservas, 10).get_page(request.GET.get("page"))
    filtrando = any(datos.get(campo) for campo in ("estado", "habitacion", "huesped", "q"))
    return render(request, "reservas/listar_reservas.html", {
        "page_obj": page_obj,
        "form": form,
        "huesped_filtrado": datos.get("huesped"),
        "filtrando": filtrando,
    })


def _buscar_lugar(parametros):
    """El buscador y las habitaciones libres. Sin lista (None) si las fechas no sirven."""
    busqueda = BusquedaDisponibilidadForm(parametros)
    if not busqueda.is_valid():
        return busqueda, None
    datos = busqueda.cleaned_data
    try:
        return busqueda, servicios.habitaciones_disponibles(datos["ingreso"], datos["egreso"], datos["personas"])
    except ValidationError as error:
        errores_al_formulario(busqueda, error)
        return busqueda, None


@login_required
def crear_reserva(request):
    """Alta de reserva en 3 pasos: fechas, habitación, huésped y pago (sin JavaScript).

    Todo viaja en la URL (querystring); el paso 3 se guarda con POST a la misma URL.
    Al guardar se vuelve a validar todo: no se confía en lo que vio el usuario.
    """
    pk_huesped = request.GET.get("huesped", "")
    huesped = Huesped.objects.filter(pk=pk_huesped, activo=True).first() if pk_huesped.isdigit() else None
    contexto = {"paso": 1, "busqueda": BusquedaDisponibilidadForm(), "consulta": "", "huesped": huesped}
    if not request.GET.get("ingreso"):
        return render(request, "reservas/nueva_reserva.html", contexto)

    contexto["busqueda"], libres = _buscar_lugar(request.GET)
    if libres is None:  # fechas con errores: sigue en el paso 1
        return render(request, "reservas/nueva_reserva.html", contexto)
    datos = contexto["busqueda"].cleaned_data
    contexto["consulta"] = consulta_de(datos)  # el template le suma habitación y huésped
    habitacion = datos.get("habitacion")
    if habitacion is None:
        contexto.update({"paso": 2, "resultados": libres})
        return render(request, "reservas/nueva_reserva.html", contexto)
    if not any(r["habitacion"] == habitacion for r in libres):
        messages.error(request, f"La habitación {habitacion.numero} ya no está libre para esas fechas. Elegí otra.")
        extra = {"huesped": huesped.pk} if huesped else {}
        return redirect(reverse("reservas:crear_reserva") + "?" + consulta_de(datos, **extra))
    return _huesped_y_pago(request, habitacion, datos, contexto)


def _formulario_del_huesped(request, personas, conocido=None):
    """El formulario "Huésped y pago": vacío, enviado, o completado con lo que contestó por WhatsApp (D-117).

    Con el botón "Completar los datos" (leer) no se guarda nada: solo se llena el formulario para revisarlo.
    """
    if request.method == "POST" and "leer" in request.POST:
        pegado = RespuestaForm(request.POST)
        if not pegado.is_valid():
            messages.error(request, "Pegá primero lo que te mandó.")
            return DatosReservaForm(personas=personas)
        messages.info(request, "Completamos lo que se entendió. Revisalo y guardá.")
        return DatosReservaForm(
            personas=personas, initial=DatosReservaForm.desde_respuesta(leer_respuesta(pegado.cleaned_data["texto"])),
        )
    inicial = {"primera_vez": DatosReservaForm.YA_VINO, "buscar": conocido.para_elegir} if conocido else {}
    return DatosReservaForm(request.POST or None, request.FILES or None, initial=inicial, personas=personas)


def _huesped_y_pago(request, habitacion, datos, contexto):
    """Paso 3 de "Nueva reserva": los datos del huésped, cómo paga y guardar."""
    # contexto["huesped"]: si se llegó desde la ficha de un huésped, ya viene elegido
    form = _formulario_del_huesped(request, datos["personas"], contexto["huesped"])
    if request.method == "POST" and form.is_valid():
        try:
            reserva = servicios.reservar_desde_formulario(
                form.cleaned_data, habitacion, datos["ingreso"], datos["egreso"], datos["personas"],
            )
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            aviso = f"quedó confirmada. Total: {en_pesos(reserva.total)}."
            if reserva.estado == Reserva.PENDIENTE:
                hora = timezone.localtime(reserva.vence_en)
                aviso = f"guarda el lugar hasta el {hora:%d/%m} a las {hora:%H:%M}."
            messages.success(request, f"Listo, la reserva #{reserva.pk} {aviso}")
            return redirect(reserva)
    contexto.update({
        "paso": 3,
        "form": form,
        "form_respuesta": RespuestaForm(),
        "conocidos": Huesped.objects.filter(activo=True),
        "habitacion": habitacion,
        "cotizacion": servicios.cotizar(habitacion, datos["ingreso"], datos["egreso"]),
        "ingreso": datos["ingreso"],
        "egreso": datos["egreso"],
        "personas": datos["personas"],
    })
    return render(request, "reservas/nueva_reserva.html", contexto)


@login_required
@require_GET
def ficha_para_firmar(request, pk):
    """Hoja de una reserva para imprimir: los datos, la plata y el lugar para la firma del huésped."""
    reserva = get_object_or_404(Reserva.objects.select_related("huesped", "habitacion"), pk=pk)
    if reserva.estado == Reserva.CANCELADA:
        messages.info(request, "La reserva está cancelada: no hay ficha para imprimir.")
        return redirect(reserva)
    return render(request, "reservas/ficha_para_firmar.html", {
        "reserva": reserva, "hora_ingreso": settings.HORA_INGRESO, "hora_egreso": settings.HORA_EGRESO,
        "renglones_vacios": range(reserva.nombres_que_faltan),  # para completar a mano cuando llegan
    })


@login_required
def detalle_reserva(request, pk):
    """Muestra una reserva con sus pagos."""
    reserva = get_object_or_404(Reserva.objects.select_related("huesped", "habitacion", "evento"), pk=pk)
    pagos = reserva.pagos.all()
    resena = Resena.objects.filter(reserva=reserva).first()
    return render(request, "reservas/detalle_reserva.html", {
        "reserva": reserva,
        "pagos": pagos,
        "resena": resena,
        "enlace_opinion": _enlace_opinion(request, reserva),
        "form_respuesta": RespuestaForm(),
    })


def _avisar_baja(request, huesped):
    """Si al cancelar el huésped quedó de baja, lo dice."""
    if not huesped.activo:
        messages.info(request, f"{huesped.nombre} no tiene otra reserva: quedó de baja. Si vuelve, se reactiva solo.")


@login_required
def cancelar_reserva(request, pk):
    """Cancela una reserva (cambio de estado) tras confirmar por GET y ejecutar por POST."""
    reserva = get_object_or_404(Reserva, pk=pk)
    if not reserva.puede_cancelarse:
        messages.info(request, f"La reserva #{reserva.pk} ya estaba cancelada, ya terminó o el huésped ya llegó.")
        return redirect(reserva)
    if request.method == "POST":
        try:
            reserva = servicios.cancelar_reserva(reserva)
            messages.success(request, f"La reserva #{reserva.pk} quedó cancelada.")
            _avisar_baja(request, reserva.huesped)
            if reserva.pagado > 0:
                messages.warning(
                    request,
                    f"Tiene {en_pesos(reserva.pagado)} cobrados. Si corresponde devolverlos, usá \"Devolver plata\".",
                )
        except ValidationError as error:
            mostrar_errores(request, error)
        return redirect(reserva)
    return render(request, "confirmar_accion.html", {
        "titulo": f"¿Cancelar la reserva #{reserva.pk}?",
        "objeto": reserva,
        "mensaje": "Queda en el historial como cancelada y libera las fechas. "
                   "Si es la única reserva de ese huésped, también queda de baja.",
        "texto_boton": "Cancelar reserva",
        "url_volver": reserva.get_absolute_url(),
    })


# ---------------------------------------------------------------- la plata de la reserva: una sola pantalla

@login_required
def registrar_pago(request, pk):
    """La plata de la reserva: cobrar, devolver y (solo el Dueño) hacer un descuento, todo en una pantalla.

    El pago se guarda acá; los otros dos formularios mandan a sus propias direcciones.
    """
    reserva = get_object_or_404(Reserva, pk=pk)
    if not reserva.puede_cobrarse and reserva.pagado <= 0:
        messages.info(request, "Esta reserva no tiene nada para cobrar ni para devolver.")
        return redirect(reserva)
    form = None
    if reserva.puede_cobrarse:
        form = PagoForm(request.POST or None, request.FILES or None, reserva=reserva)
    if request.method == "POST" and form and form.is_valid():
        datos = form.cleaned_data
        esperaba_el_pago = reserva.estado == Reserva.PENDIENTE
        try:
            pago = servicios.registrar_pago(reserva, datos["monto"], datos["medio"], datos.get("comprobante"))
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            aviso = f"Listo, se registró el pago de {en_pesos(pago.monto)}."
            messages.success(request, aviso + (" La reserva quedó confirmada." if esperaba_el_pago else ""))
            return redirect(reserva)
    return render(request, "reservas/plata.html", {
        "reserva": reserva,
        "form": form,
        # auto_id: los ids no se repiten con los del formulario de pago
        "form_devolver": DevolucionForm(
            initial={"monto": int(reserva.pagado)}, auto_id="devolver_%s",
        ) if reserva.pagado > 0 else None,
        "form_descuento": DescuentoForm(
            initial={"monto": int(reserva.descuento)}, auto_id="descuento_%s",
        ) if reserva.puede_cobrarse and request.user.has_perm("reservas.hacer_descuento") else None,
    })


@login_required
@require_POST
def registrar_devolucion(request, pk):
    """Devuelve plata de la reserva, hasta lo que se cobró."""
    reserva = get_object_or_404(Reserva, pk=pk)
    form = DevolucionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Escribí cuánto se devuelve y elegí cómo.")
        return redirect("reservas:registrar_pago", pk=reserva.pk)
    try:
        pago = servicios.registrar_devolucion(reserva, form.cleaned_data["monto"], form.cleaned_data["medio"])
    except ValidationError as error:
        mostrar_errores(request, error)
        return redirect("reservas:registrar_pago", pk=reserva.pk)
    messages.success(request, f"Listo, se devolvieron {en_pesos(pago.monto)}.")
    return redirect(reserva)


@login_required
@permission_required("reservas.hacer_descuento", raise_exception=True)
@require_POST
def hacer_descuento(request, pk):
    """Descuento sobre el total de la reserva: solo el Dueño."""
    reserva = get_object_or_404(Reserva, pk=pk)
    form = DescuentoForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Escribí cuánto le descontás, en pesos.")
        return redirect("reservas:registrar_pago", pk=reserva.pk)
    try:
        reserva = servicios.hacer_descuento(reserva, form.cleaned_data["monto"])
    except ValidationError as error:
        mostrar_errores(request, error)
        return redirect("reservas:registrar_pago", pk=reserva.pk)
    messages.success(request, f"Listo, el total quedó en {en_pesos(reserva.total)}.")
    return redirect(reserva)


@login_required
def recuperar_reserva(request, pk):
    """Da un plazo nuevo a una reserva vencida, si el lugar sigue libre."""
    reserva = get_object_or_404(Reserva, pk=pk)
    if not reserva.vencida:
        messages.info(request, "Esta reserva no está vencida.")
        return redirect(reserva)
    if request.method == "POST":
        form = RecuperarForm(request.POST)
        if form.is_valid():
            try:
                servicios.recuperar_reserva(reserva, form.cleaned_data["horas"])
            except ValidationError as error:
                mostrar_errores(request, error)
            else:
                messages.success(request, "Listo, el lugar quedó guardado de nuevo.")
                return redirect(reserva)
    else:
        form = RecuperarForm()
    return render(request, "formulario.html", {
        "titulo": "Recuperar la reserva",
        "ayuda": f"{de_quien(reserva)} · Venció el plazo. Si la habitación sigue libre, se guarda de nuevo.",
        "form": form,
        "texto_boton": "Guardar el lugar",
        "url_volver": reserva.get_absolute_url(),
    })


@login_required
@require_GET
def ver_comprobante(request, pk):
    """Entrega el comprobante privado: hace falta el permiso para ver pagos."""
    if not request.user.has_perm("reservas.view_pago"):
        raise PermissionDenied
    pago = get_object_or_404(Pago, pk=pk)
    if not pago.comprobante:
        raise Http404("Sin comprobante.")
    try:
        archivo = pago.comprobante.open("rb")
    except FileNotFoundError:
        raise Http404("Sin comprobante.")
    tipo = mimetypes.guess_type(pago.comprobante.name)[0] or "application/octet-stream"
    respuesta = FileResponse(archivo, content_type=tipo)
    respuesta["X-Content-Type-Options"] = "nosniff"
    respuesta["Cache-Control"] = "private"
    respuesta["Content-Disposition"] = "inline"
    return respuesta


@login_required
@require_GET
def hoja_del_dia(request):
    """Las hojas para imprimir (D-112): ?dia=manana cambia el día y ?hoja= deja una sola parte."""
    es_manana = request.GET.get("dia") == "manana"
    dia = timezone.localdate() + timedelta(days=1 if es_manana else 0)
    hoja = request.GET.get("hoja", "")
    if hoja not in ("recepcion", "limpieza", "desayunos"):
        hoja = "todo"
    return render(request, "reservas/hoja_del_dia.html", {
        "dia": dia, "es_manana": es_manana, "hoja": hoja, **servicios.hoja_del_dia(dia),
    })


@login_required
def marcar_habitacion(request, pk):
    """Marca una habitación como lista, para limpiar o en mantenimiento, y vuelve a "Hoy".

    Son dos pasos (D-111): primero se elige y después se confirma, con un aviso si se supone que hay alguien.
    """
    habitacion = get_object_or_404(Habitacion, pk=pk, activo=True)
    if request.method == "POST":
        form = MarcaForm(request.POST)
        if form.is_valid():
            marca, hasta = form.cleaned_data["marca"], form.cleaned_data["hasta"]
            if "confirmado" not in request.POST:
                return render(request, "reservas/confirmar_marca.html", {
                    "habitacion": habitacion, "form": form,
                    "aviso": servicios.aviso_al_marcar(habitacion),
                    "afectadas": servicios.reservas_durante_mantenimiento(habitacion, hasta)
                    if marca == Habitacion.MANTENIMIENTO else [],
                })
            try:
                if marca == Habitacion.MANTENIMIENTO:
                    afectadas = servicios.marcar_mantenimiento(habitacion, hasta)
                    for reserva in afectadas:
                        messages.warning(
                            request,
                            f"Ojo: {reserva.huesped.nombre} tiene la reserva #{reserva.pk} "
                            f"({reserva.ingreso:%d/%m} al {reserva.egreso:%d/%m}) en esas fechas. Avisale.",
                        )
                elif marca == Habitacion.SUCIA:
                    habitacion.marcar_sucia()
                else:
                    habitacion.quitar_excepcion()
            except ValidationError as error:
                mostrar_errores(request, error)
            else:
                messages.success(request, f"Listo, la habitación {habitacion.numero} quedó actualizada.")
                return redirect("reservas:panel")
    else:
        form = MarcaForm(initial={"marca": habitacion.excepcion, "hasta": habitacion.excepcion_hasta})
    return render(request, "reservas/marcar_habitacion.html", {"habitacion": habitacion, "form": form})


# ---------------------------------------------------------------- pedidos del público (D-90)

def crear_pedido(request):
    """Pedido público de una habitación. Nunca crea una reserva: solo deja un pedido para que el personal lo responda."""
    busqueda = BusquedaDisponibilidadForm(request.GET)
    datos = busqueda.cleaned_data if busqueda.is_valid() else {}
    habitacion = datos.get("habitacion")
    if not habitacion:
        messages.error(request, "Elegí las fechas y la habitación para hacer tu pedido.")
        return redirect("reservas:disponibilidad")
    volver = redirect(reverse("reservas:disponibilidad") + "?" + consulta_de(datos))
    try:
        libres = servicios.habitaciones_disponibles(datos["ingreso"], datos["egreso"], datos["personas"])
    except ValidationError as error:
        mostrar_errores(request, error)
        return volver
    if not any(r["habitacion"] == habitacion for r in libres):
        messages.error(
            request,
            f"La habitación {habitacion.numero} ya no está libre para esas fechas. Probá con otra.",
        )
        return volver

    if request.method == "POST":
        if request.POST.get("sitio_web"):  # campo trampa lleno: parece un éxito, no se guarda nada
            messages.success(request, "Recibimos tu pedido. Te respondemos por WhatsApp.")
            return redirect("reservas:portada")
        form = PedidoForm(request.POST)
        if form.is_valid():
            try:
                pedido = servicios.crear_pedido(
                    {**form.cleaned_data, "habitacion": habitacion, "ingreso": datos["ingreso"],
                     "egreso": datos["egreso"], "personas": datos["personas"]},
                )
            except ValidationError as error:
                mostrar_errores(request, error)
                return volver
            messages.success(
                request,
                "Recibimos tu pedido. Te respondemos por WhatsApp. El lugar se guarda cuando aceptamos tu pedido.",
            )
            return redirect(pedido)
    else:
        form = PedidoForm()
    return render(request, "reservas/pedir.html", {
        "form": form,
        "habitacion": habitacion,
        "cotizacion": servicios.cotizar(habitacion, datos["ingreso"], datos["egreso"]),
        "ingreso": datos["ingreso"],
        "egreso": datos["egreso"],
        "personas": datos["personas"],
    })


@require_GET
def estado_pedido(request, codigo):
    """Página del cliente: en qué paso está su pedido. Se entra solo con el código secreto."""
    pedido = get_object_or_404(Pedido.objects.select_related("habitacion", "reserva"), codigo=codigo)
    respuesta = render(request, "reservas/estado_pedido.html", {
        "pedido": pedido,
        "reserva": pedido.reserva,
        "enlace_opinion": _enlace_opinion(request, pedido.reserva),
    })
    respuesta["Cache-Control"] = "private"
    return respuesta


@login_required
def responder_pedido(request, pk):
    """El personal acepta un pedido: nace una reserva que guarda el lugar hasta que llegue el pago."""
    pedido = get_object_or_404(Pedido.objects.select_related("habitacion", "reserva"), pk=pk)
    if pedido.estado != Pedido.NUEVO:
        messages.info(request, "Este pedido ya se respondió.")
        return redirect(pedido.reserva or "reservas:panel")
    if request.method == "POST":
        form = AceptarPedidoForm(request.POST, pedido=pedido)
        if form.is_valid():
            try:
                reserva = servicios.aceptar_pedido(pedido, form.cleaned_data["habitacion"], form.cleaned_data["horas"])
            except ValidationError as error:
                mostrar_errores(request, error)
            else:
                hora = timezone.localtime(reserva.vence_en)
                messages.success(
                    request,
                    f"Listo, la reserva #{reserva.pk} guarda el lugar hasta el {hora:%d/%m} a las {hora:%H:%M}. "
                    "Avisale al huésped y, cuando pague, registrá el pago.",
                )
                return redirect(reserva)
    else:
        form = AceptarPedidoForm(pedido=pedido)
    return render(request, "reservas/responder_pedido.html", {
        "pedido": pedido,
        "form": form,
        "sigue_libre": form.sigue_libre,
        "cotizacion": servicios.cotizar(pedido.habitacion, pedido.ingreso, pedido.egreso),
        "conocido": Huesped.objects.filter(telefono=pedido.telefono, activo=True).first(),
    })


@login_required
def rechazar_pedido(request, pk):
    """Responde que no hay lugar: GET pide confirmación, POST ejecuta y vuelve a "Hoy"."""
    pedido = get_object_or_404(Pedido, pk=pk)
    if pedido.estado != Pedido.NUEVO:
        messages.info(request, "Este pedido ya se respondió.")
        return redirect("reservas:panel")
    if request.method == "POST":
        try:
            servicios.rechazar_pedido(pedido)
            messages.success(request, "Listo, el pedido quedó como \"sin lugar\". Avisale al cliente por WhatsApp.")
        except ValidationError as error:
            mostrar_errores(request, error)
        return redirect("reservas:panel")
    return render(request, "confirmar_accion.html", {
        "titulo": f"¿No hay lugar para el pedido de {pedido.nombre}?",
        "objeto": pedido,
        "mensaje": "El pedido queda como \"sin lugar\" y el cliente lo ve en su página. Avisale por WhatsApp.",
        "texto_boton": "No hay lugar",
        "url_volver": reverse("reservas:responder_pedido", args=[pedido.pk]),
    })


# ---------------------------------------------------------------- llegada, salida y cambios (D-93, D-94)

@login_required
@require_POST
def registrar_llegada(request, pk):
    """Registra que el huésped llegó. Si faltan su documento o su país, manda a completarlos."""
    reserva = get_object_or_404(Reserva.objects.select_related("huesped", "habitacion"), pk=pk)
    if reserva.puede_llegar and reserva.huesped.datos_incompletos:
        messages.warning(
            request,
            f"Faltan el documento o el país de {reserva.huesped.nombre}. Completalos y después registrá la llegada.",
        )
        editar = reverse("huespedes:editar_huesped", args=[reserva.huesped_id])
        return redirect(f"{editar}?{urlencode({'next': reserva.get_absolute_url()})}")
    en_limpieza = servicios.estado_de_habitacion(reserva.habitacion)[0] == "limpieza"  # antes de marcarla ocupada
    try:
        servicios.registrar_llegada(reserva)
    except ValidationError as error:
        mostrar_errores(request, error)
    else:
        messages.success(request, f"Listo, quedó registrada la llegada de {reserva.huesped.nombre}.")
        faltan = reserva.nombres_que_faltan
        if faltan:
            messages.info(request, f"Falta anotar a {faltan} {'persona' if faltan == 1 else 'personas'}: pediles el nombre y el documento.")
        if en_limpieza:
            messages.warning(
                request,
                f"La habitación {reserva.habitacion.numero} figura en limpieza: avisale a quien la limpia.",
            )
    return redirect(reserva)


@login_required
def registrar_salida(request, pk):
    """Registra que el huésped se fue. GET muestra lo que falta cobrar y POST ejecuta."""
    reserva = get_object_or_404(Reserva.objects.select_related("huesped", "habitacion"), pk=pk)
    if not reserva.puede_salir:
        messages.info(request, "No se puede registrar la salida: todavía no llegó o ya se fue.")
        return redirect(reserva)
    liberadas = servicios.noches_que_se_liberan(reserva)
    if request.method == "POST":
        try:
            reserva = servicios.registrar_salida(reserva)
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            messages.success(request, f"Listo, quedó registrada la salida de {reserva.huesped.nombre}.")
            if liberadas:
                messages.info(request, f"Se liberaron {liberadas} {'noche' if liberadas == 1 else 'noches'}. El total no cambia.")
            if reserva.saldo > 0:
                messages.warning(request, f"Todavía falta cobrar {en_pesos(reserva.saldo)}.")
        return redirect(reserva)
    frases = []
    if reserva.saldo > 0:
        frases.append(f"Todavía falta cobrar {en_pesos(reserva.saldo)}.")
    if liberadas:
        frases.append(f"Se va antes: quedan libres {liberadas} {'noche' if liberadas == 1 else 'noches'}. El total no cambia.")
    return render(request, "confirmar_accion.html", {
        "titulo": f"¿Registrar la salida de {reserva.huesped.nombre}?",
        "objeto": reserva,
        "mensaje": " ".join(frases) or "La habitación pasa a limpieza.",
        "texto_boton": "Sí, se fue",
        "clase_boton": "cp-btn-reservar",
        "url_volver": reserva.get_absolute_url(),
    })


@login_required
def mover_reserva(request, pk):
    """Cambia fechas, personas o habitación de una reserva y recalcula el total."""
    reserva = get_object_or_404(Reserva.objects.select_related("huesped", "habitacion"), pk=pk)
    if not reserva.puede_moverse:
        messages.info(request, "Esta reserva ya no se puede cambiar: está cancelada, vencida o terminó.")
        return redirect(reserva)
    if request.method == "POST":
        form = MoverReservaForm(request.POST, reserva=reserva)
        if form.is_valid():
            datos = form.cleaned_data
            try:
                reserva = servicios.mover_reserva(
                    reserva, datos["habitacion"], datos["ingreso"], datos["egreso"], datos["personas"],
                )
            except ValidationError as error:
                mostrar_errores(request, error)
            else:
                messages.success(request, f"Listo, la reserva quedó cambiada. El total nuevo es {en_pesos(reserva.total)}.")
                if reserva.a_favor > 0:
                    messages.warning(
                        request,
                        f"Ya se cobró {en_pesos(reserva.a_favor)} de más. Si corresponde, usá \"Devolver plata\".",
                    )
                elif reserva.saldo > 0:
                    messages.info(request, f"Ahora falta cobrar {en_pesos(reserva.saldo)}.")
                return redirect(reserva)
    else:
        form = MoverReservaForm(reserva=reserva)
    return render(request, "formulario.html", {
        "titulo": "Cambiar fechas o habitación",
        "ayuda": f"{de_quien(reserva)} · El total se vuelve a calcular con los precios de hoy.",
        "form": form,
        "texto_boton": "Guardar los cambios",
        "url_volver": reserva.get_absolute_url(),
    })


# ---------------------------------------------------------------- quiénes se alojan (D-117)

def _cargar_nombres(request, reservas, volver):
    """Guarda la respuesta pegada o a una persona escrita a mano, y cuenta cómo salió. Vuelve a la misma página."""
    if not reservas:
        messages.error(request, "Está cancelada: no se pueden cargar personas.")
        return redirect(volver)
    if "texto" in request.POST:
        pegado = RespuestaForm(request.POST)
        if not pegado.is_valid():
            messages.error(request, "Pegá primero lo que te mandó.")
            return redirect(volver)
        respuesta = leer_respuesta(pegado.cleaned_data["texto"])
    else:
        nombre = " ".join(request.POST.get("nombre", "").split())
        respuesta = leer_respuesta("")
        respuesta["personas"] = [{"nombre": nombre, "documento": request.POST.get("documento", "")}]
        # Se valida en la primera habitación con lugar: así el error dice qué falta
        libre = next((r for r in reservas if r.nombres_que_faltan), reservas[0])
        form = AcompananteForm(
            {"nombre": nombre, "documento": request.POST.get("documento", ""), "reserva": libre.pk},
            instance=Acompanante(reserva=libre),
        )
        if not form.is_valid():
            for errores in form.errors.values():
                for error in errores:
                    messages.error(request, error)
            return redirect(volver)
        respuesta["personas"] = [{"nombre": form.instance.nombre, "documento": form.instance.documento}]
    try:
        resultado = eventos.cargar_respuesta(reservas, respuesta)
    except ValidationError as error:
        mostrar_errores(request, error)
        return redirect(volver)
    cargadas = resultado["cargadas"]
    if cargadas:
        messages.success(request, f"Listo, se {'cargó 1 persona' if cargadas == 1 else f'cargaron {cargadas} personas'}.")
    if resultado["titular"]:
        messages.success(request, "Se completaron los datos del titular.")
    if resultado["no_entran"]:
        messages.warning(request, f"No entran, ya están todos los lugares: {', '.join(resultado['no_entran'])}.")
    if resultado["sin_leer"]:
        messages.warning(
            request, f"Esto no se entendió, cargalo a mano (nombre y apellido): {' / '.join(resultado['sin_leer'])}",
        )
    if not (cargadas or resultado["titular"] or resultado["no_entran"] or resultado["sin_leer"]):
        messages.info(request, "No había nada nuevo para cargar.")
    return redirect(volver)


@login_required
@require_POST
def cargar_acompanantes(request, pk):
    """Los nombres de una reserva. Si es de un evento, solo los de esa habitación."""
    reserva = get_object_or_404(Reserva.objects.select_related("huesped", "habitacion", "evento"), pk=pk)
    activa = [reserva] if reserva.estado != Reserva.CANCELADA else []
    return _cargar_nombres(request, activa, reserva.get_absolute_url())


@login_required
def editar_acompanante(request, pk):
    """Corrige el nombre o el documento y, si es de un evento, la habitación."""
    persona = get_object_or_404(Acompanante.objects.select_related("reserva__evento", "reserva__habitacion"), pk=pk)
    volver = (persona.reserva.evento or persona.reserva).get_absolute_url()
    form = AcompananteForm(request.POST or None, instance=persona)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Listo, se guardaron los cambios.")
        return redirect(volver)
    return render(request, "formulario.html", {
        "titulo": "Corregir los datos",
        "form": form,
        "texto_boton": "Guardar",
        "url_volver": volver,
    })


@login_required
@require_POST
def quitar_acompanante(request, pk):
    """Saca a alguien que al final no viene. Es solo el nombre: no cambia ni el precio ni los lugares."""
    persona = get_object_or_404(Acompanante.objects.select_related("reserva__evento"), pk=pk)
    volver = (persona.reserva.evento or persona.reserva).get_absolute_url()
    persona.delete()
    messages.success(request, f"Listo, se quitó a {persona.nombre} de la lista.")
    return redirect(volver)


# ---------------------------------------------------------------- eventos (D-116)

@login_required
@require_GET
def listar_eventos(request):
    """Los eventos que vienen y los que ya pasaron."""
    return render(request, "reservas/eventos.html", {
        "proximos": eventos.proximos_eventos(), "pasados": eventos.eventos_pasados()[:10],
    })


@login_required
def crear_evento(request):
    """Alta de un evento en 3 pasos: cuántos son, qué habitaciones, y a nombre de quién y cómo paga.

    Igual que "Nueva reserva": todo viaja en la dirección y al guardar se vuelve a controlar todo.
    """
    form = EventoForm(request.GET if request.GET.get("ingreso") else None)
    contexto = {"paso": 1, "busqueda": form}
    if not form.is_valid():
        return render(request, "reservas/nuevo_evento.html", contexto)
    datos = form.cleaned_data
    fechas = (datos["ingreso"], datos["egreso"], datos["personas"])
    contexto["consulta"] = consulta_de(datos, nombre=datos["nombre"])
    try:
        if datos["habitaciones"]:
            opcion = eventos.armar_opcion(*fechas, datos["habitaciones"])
        else:
            opciones = eventos.opciones_para_evento(*fechas)
    except ValidationError as error:
        if hasattr(error, "error_dict"):
            errores_al_formulario(form, error)
            return render(request, "reservas/nuevo_evento.html", contexto)
        mostrar_errores(request, error)
        return redirect(f"{reverse('reservas:crear_evento')}?{contexto['consulta']}")
    if datos["habitaciones"]:
        return _titular_y_pago(request, datos, opcion, contexto)
    contexto.update({"paso": 2, "opciones": opciones})
    if not opciones:
        contexto["lugares"] = eventos.lugares_libres(*fechas[:2])
        contexto["otras_fechas"] = [
            {**otra, "consulta": consulta_de({**datos, **otra}, nombre=datos["nombre"])}
            for otra in servicios.otras_fechas_con_lugar(*fechas)
        ]
    return render(request, "reservas/nuevo_evento.html", contexto)


def _titular_y_pago(request, datos, opcion, contexto):
    """Paso 3 del evento: el mismo formulario de "Nueva reserva"."""
    form = _formulario_del_huesped(request, datos["personas"])
    if request.method == "POST" and form.is_valid():
        try:
            evento = eventos.crear_evento(
                form.cleaned_data, datos["nombre"], datos["ingreso"], datos["egreso"], datos["personas"],
                datos["habitaciones"],
            )
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            messages.success(request, f"Listo, «{evento.nombre}» tiene guardadas {len(evento.activas)} habitaciones.")
            return redirect(evento)
    contexto.update({
        "paso": 3, "form": form, "form_respuesta": RespuestaForm(), "opcion": opcion, "datos": datos,
        "conocidos": Huesped.objects.filter(activo=True),
    })
    return render(request, "reservas/nuevo_evento.html", contexto)


def _evento(pk):
    return get_object_or_404(Evento.objects.select_related("titular"), pk=pk)


@login_required
def detalle_evento(request, pk):
    """Un evento: la plata, las habitaciones y quién duerme en cada una."""
    evento = _evento(pk)
    return render(request, "reservas/detalle_evento.html", {
        "evento": evento,
        "form_respuesta": RespuestaForm(),
        "faltan": sum(r.nombres_que_faltan for r in evento.activas),
        "pueden_llegar": any(r.puede_llegar for r in evento.activas),
        "pueden_salir": any(r.puede_salir for r in evento.activas),
    })


@login_required
@require_GET
def lista_del_evento(request, pk):
    """Hoja para imprimir: quién duerme en cada habitación, con renglones para completar a mano."""
    evento = _evento(pk)
    for reserva in evento.activas:
        reserva.renglones_vacios = range(reserva.nombres_que_faltan)
    return render(request, "reservas/lista_del_evento.html", {"evento": evento})


@login_required
@require_POST
def cargar_invitados(request, pk):
    """Pega la lista de invitados o suma a una persona: se van ubicando en las habitaciones en orden."""
    evento = _evento(pk)
    return _cargar_nombres(request, evento.activas, evento.get_absolute_url())


@login_required
def pagar_evento(request, pk):
    """Cobra el evento entero: el pago se reparte entre las habitaciones. Abajo, devolver plata."""
    evento = _evento(pk)
    if evento.saldo <= 0 and evento.pagado <= 0:
        messages.info(request, "Este evento no tiene nada para cobrar ni para devolver.")
        return redirect(evento)
    form = PagoForm(request.POST or None, request.FILES or None, reserva=evento) if evento.saldo > 0 else None
    if request.method == "POST" and form and form.is_valid():
        datos = form.cleaned_data
        try:
            eventos.registrar_pago(evento, datos["monto"], datos["medio"], datos.get("comprobante"))
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            messages.success(request, f"Listo, se registró el pago de {en_pesos(datos['monto'])}. El evento está confirmado.")
            return redirect(evento)
    return render(request, "reservas/plata_evento.html", {
        "evento": evento,
        "form": form,
        "form_devolver": DevolucionForm(
            initial={"monto": int(evento.pagado)}, auto_id="devolver_%s",
        ) if evento.pagado > 0 else None,
    })


@login_required
@require_POST
def devolver_evento(request, pk):
    """Devuelve plata del evento, hasta lo que se cobró."""
    evento = _evento(pk)
    form = DevolucionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Escribí cuánto se devuelve y elegí cómo.")
        return redirect("reservas:pagar_evento", pk=pk)
    try:
        eventos.registrar_devolucion(evento, form.cleaned_data["monto"], form.cleaned_data["medio"])
    except ValidationError as error:
        mostrar_errores(request, error)
        return redirect("reservas:pagar_evento", pk=pk)
    messages.success(request, f"Listo, se devolvieron {en_pesos(form.cleaned_data['monto'])}.")
    return redirect(evento)


@login_required
def cancelar_evento(request, pk):
    """Cancela todas las habitaciones del evento, tras confirmar."""
    evento = _evento(pk)
    if not evento.puede_cancelarse:
        messages.info(request, "Este evento ya no se puede cancelar: está cancelado, ya terminó o ya llegó alguien.")
        return redirect(evento)
    if request.method == "POST":
        try:
            evento = eventos.cancelar_evento(evento)
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            messages.success(request, f"«{evento.nombre}» quedó cancelado y las habitaciones, libres.")
            _avisar_baja(request, evento.titular)
            if evento.pagado > 0:
                messages.warning(
                    request, f"Tiene {en_pesos(evento.pagado)} cobrados. Si corresponde devolverlos, usá \"Devolver plata\".",
                )
        return redirect(evento)
    return render(request, "confirmar_accion.html", {
        "titulo": "¿Cancelar el evento?",
        "objeto": evento,
        "mensaje": f"Se cancelan sus {len(evento.activas)} habitaciones y quedan libres. "
                   "Si el titular no tiene otra reserva, también queda de baja.",
        "texto_boton": "Cancelar el evento",
        "url_volver": evento.get_absolute_url(),
    })


@login_required
def recuperar_evento(request, pk):
    """Da un plazo nuevo al evento que venció, si todas las habitaciones siguen libres."""
    evento = _evento(pk)
    if evento.estado != "vencida":
        messages.info(request, "Este evento no está vencido.")
        return redirect(evento)
    form = RecuperarForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            eventos.recuperar_evento(evento, form.cleaned_data["horas"])
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            messages.success(request, "Listo, las habitaciones quedaron guardadas de nuevo.")
        return redirect(evento)
    return render(request, "formulario.html", {
        "titulo": "Recuperar el evento",
        "ayuda": f"{evento.nombre} · Venció el plazo. Si las habitaciones siguen libres, se guardan de nuevo.",
        "form": form,
        "texto_boton": "Guardar el lugar",
        "url_volver": evento.get_absolute_url(),
    })


@login_required
@require_POST
def marcar_evento(request, pk):
    """Registra de una vez la llegada o la salida de todas las habitaciones."""
    evento = _evento(pk)
    llega = request.POST.get("marca") == "llegada"
    if llega and evento.titular.datos_incompletos:
        messages.warning(request, f"Faltan el documento o el país de {evento.titular.nombre}. Completalos y volvé a intentar.")
        editar = reverse("huespedes:editar_huesped", args=[evento.titular_id])
        return redirect(f"{editar}?{urlencode({'next': evento.get_absolute_url()})}")
    try:
        cuantas = eventos.registrar_llegada(evento) if llega else eventos.registrar_salida(evento)
    except ValidationError as error:
        mostrar_errores(request, error)
    else:
        habitaciones = "1 habitación" if cuantas == 1 else f"{cuantas} habitaciones"
        messages.success(request, f"Listo, quedó registrada la {'llegada' if llega else 'salida'} de {habitaciones}.")
    return redirect(evento)


# ---------------------------------------------------------------- opiniones verificadas (D-96)

def opiniones(request):
    """Opiniones publicadas, 10 por página, con el promedio. No muestra datos personales."""
    page_obj = Paginator(servicios.opiniones_publicadas(), 10).get_page(request.GET.get("page"))
    return render(request, "reservas/opiniones.html", {
        "page_obj": page_obj,
        "resumen": servicios.resumen_de_opiniones(),
    })


def opinar(request, token):
    """El huésped deja su opinión con el enlace firmado. No crea ni cambia reservas ni pagos."""
    reserva = servicios.reserva_del_enlace(token)
    if reserva is None:
        raise Http404("Enlace inválido.")
    resena = Resena.objects.filter(reserva=reserva).first()
    form = None
    if resena is None and reserva.termino:
        if request.method == "POST":
            form = ResenaForm(request.POST)
            if form.is_valid():
                try:
                    servicios.crear_resena(reserva, form.cleaned_data)
                except ValidationError as error:
                    mostrar_errores(request, error)
                else:
                    messages.success(request, "¡Gracias por contarnos cómo fue! Revisamos tu opinión antes de publicarla.")
                return redirect("reservas:opinar", token=token)
        else:
            form = ResenaForm(initial={"nombre": reserva.huesped.nombre.split()[0]})
    respuesta = render(request, "reservas/opinar.html", {
        "form": form,
        "reserva": reserva,
        "resena": resena,
        "ya_opino": resena is not None,
        "termino": reserva.termino,
    })
    respuesta["Cache-Control"] = "private"
    return respuesta


@login_required
@permission_required("reservas.change_resena", raise_exception=True)  # solo el Dueño (D-96)
def revisar_opiniones(request):
    """Opiniones sin revisar y ya revisadas, para publicarlas u ocultarlas."""
    return render(request, "reservas/revisar_opiniones.html", {
        "nuevas": servicios.opiniones_sin_revisar(),
        "revisadas": Resena.objects.exclude(estado=Resena.NUEVA).select_related("reserva", "reserva__habitacion"),
    })


@login_required
@permission_required("reservas.change_resena", raise_exception=True)
def revisar_opinion(request, pk):
    """El dueño publica u oculta una opinión. El puntaje y el texto no se editan."""
    resena = get_object_or_404(Resena.objects.select_related("reserva"), pk=pk)
    if request.method == "POST":
        form = RevisionForm(request.POST)
        if form.is_valid():
            try:
                servicios.revisar_opinion(resena, form.cleaned_data["estado"])
            except ValidationError as error:
                mostrar_errores(request, error)
            else:
                messages.success(request, "Listo, la opinión quedó guardada.")
                return redirect("reservas:revisar_opiniones")
    else:
        form = RevisionForm(initial={"estado": resena.estado if resena.estado != Resena.NUEVA else Resena.PUBLICADA})
    return render(request, "formulario.html", {
        "titulo": "Opinión de " + resena.nombre,
        "ayuda": f"{resena.puntaje} de 5 · {resena.texto}",
        "form": form,
        "texto_boton": "Guardar",
        "url_volver": reverse("reservas:revisar_opiniones"),
    })
