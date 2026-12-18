"""Vistas de oficina. Todas son del dueño (@solo_duenio), salvo las actividades, Mi página y la caja.

Las cuentas viven en numeros.py y las reglas en servicios.py y en los modelos.
"""
from urllib.parse import quote, urlencode

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from habitaciones.precios import en_pesos

from . import numeros as cuentas
from . import servicios
from .forms import (
    AccesoClaveForm, ActividadForm, AccesoNuevoForm, BajaForm, CambioSueldoForm, CierreCajaForm, EmpleadoForm,
    FechaEspecialForm, GastoForm, PaginaWebForm, PromocionForm, RangoForm,
)
from .models import (
    Actividad, CierreCaja, Empleado, FechaEspecial, Gasto, PaginaWeb, Promocion, RegistroCambio,
)
from .numeros import fecha_corta
from .permisos import solo_duenio
from .tematicas import TEMATICAS

RENGLONES_PARA_ANOTARSE = 20  # entran en una hoja A4
MAILS_POR_TANDA = 30  # un link de mail más largo puede no abrir


def mostrar_errores(request, error):
    """Pasa cada mensaje de un ValidationError a messages.error."""
    for mensaje in error.messages:
        messages.error(request, mensaje)


# ---------------------------------------------------------------- números

@solo_duenio
@require_GET
def numeros(request):
    """Cuánto entró, cuánto salió y cuánto quedó en el período elegido."""
    form = RangoForm(request.GET or None)
    desde, hasta = form.rango()
    return render(request, "oficina/numeros.html", {
        "form": form,
        "desde": desde,
        "hasta": hasta,
        "resumen": cuentas.resumen(desde, hasta),
        "atajos": cuentas.atajos(desde, hasta),
        "periodo": cuentas.periodo(desde, hasta),
    })


# ---------------------------------------------------------------- personal

@solo_duenio
def listar_empleados(request):
    """Quienes trabajan hoy, con su sueldo, y aparte los que ya no."""
    todos = Empleado.objects.prefetch_related("cambios_sueldo")
    empleados = list(todos.filter(activo=True))
    return render(request, "oficina/listar_empleados.html", {
        "empleados": empleados,
        "bajas": todos.filter(activo=False),
        "total_sueldos": sum(e.sueldo_actual for e in empleados),
    })


@solo_duenio
def detalle_empleado(request, pk):
    """La ficha del empleado con sus cambios de sueldo."""
    empleado = get_object_or_404(Empleado.objects.select_related("usuario"), pk=pk)
    return render(request, "oficina/detalle_empleado.html", {
        "empleado": empleado,
        "cambios": empleado.cambios_sueldo.order_by("-desde"),
        "es_uno_mismo": empleado.usuario_id is not None and empleado.usuario_id == request.user.pk,
    })


@solo_duenio
def crear_empleado(request):
    """Alta de un empleado."""
    if request.method == "POST":
        form = EmpleadoForm(request.POST)
        if form.is_valid():
            empleado = form.save()
            messages.success(request, f"Listo, se cargó a {empleado.nombre}.")
            return redirect(empleado)
    else:
        form = EmpleadoForm()
    return render(request, "formulario.html", {
        "titulo": "Nuevo empleado",
        "form": form,
        "texto_boton": "Guardar empleado",
        "url_volver": reverse("oficina:listar_empleados"),
    })


@solo_duenio
def editar_empleado(request, pk):
    """Edita los datos del empleado (no el sueldo ni el egreso; esos tienen su propia pantalla)."""
    empleado = get_object_or_404(Empleado.objects.select_related("usuario"), pk=pk)
    es_uno_mismo = empleado.usuario_id is not None and empleado.usuario_id == request.user.pk
    if request.method == "POST":
        form = EmpleadoForm(request.POST, instance=empleado, es_uno_mismo=es_uno_mismo)
        if form.is_valid():
            empleado = form.save()
            servicios.sincronizar_acceso(empleado)  # si cambió el puesto, cambia el acceso
            messages.success(request, f"Listo, se guardaron los cambios de {empleado.nombre}.")
            return redirect(empleado)
    else:
        form = EmpleadoForm(instance=empleado, es_uno_mismo=es_uno_mismo)
    return render(request, "formulario.html", {
        "titulo": f"Editar a {empleado.nombre}",
        "form": form,
        "texto_boton": "Guardar cambios",
        "url_volver": empleado.get_absolute_url(),
    })


@solo_duenio
def cambiar_sueldo(request, pk):
    """Carga un sueldo nuevo desde un día. Los meses anteriores no cambian."""
    empleado = get_object_or_404(Empleado.objects.prefetch_related("cambios_sueldo"), pk=pk)
    if not empleado.activo:
        messages.info(request, f"{empleado.nombre} ya no trabaja acá. Si volvió, reactivalo primero.")
        return redirect(empleado)
    if request.method == "POST":
        form = CambioSueldoForm(request.POST, empleado=empleado)
        if form.is_valid():
            datos = form.cleaned_data
            try:
                servicios.cambiar_sueldo(empleado, datos["sueldo"], datos["desde"])
            except ValidationError as error:
                mostrar_errores(request, error)
            else:
                messages.success(
                    request,
                    f"Listo, el sueldo de {empleado.primer_nombre} es de {en_pesos(datos['sueldo'])} "
                    f"por mes desde el {fecha_corta(datos['desde'])}.",
                )
                return redirect(empleado)
    else:
        form = CambioSueldoForm(empleado=empleado)
    return render(request, "formulario.html", {
        "titulo": f"Cambiar el sueldo de {empleado.nombre}",
        "ayuda": f"Hoy cobra {en_pesos(empleado.sueldo_actual)} por mes. Los meses anteriores no cambian.",
        "form": form,
        "texto_boton": "Guardar sueldo",
        "url_volver": empleado.get_absolute_url(),
    })


@solo_duenio
def dar_acceso(request, pk):
    """Da acceso al sistema (usuario y clave) o cambia la clave de quien ya lo tiene."""
    empleado = get_object_or_404(Empleado.objects.select_related("usuario"), pk=pk)
    if not empleado.activo or empleado.puesto not in servicios.PUESTOS_CON_ACCESO:
        messages.info(request, "Solo quienes trabajan hoy como Dueño o Recepción pueden entrar al sistema.")
        return redirect(empleado)
    usuario = empleado.usuario
    if request.method == "POST":
        form = AccesoClaveForm(usuario, request.POST) if usuario else AccesoNuevoForm(request.POST)
        if form.is_valid():
            try:
                if usuario:
                    form.save()
                    if usuario.pk == request.user.pk:  # que no se le cierre la sesión
                        update_session_auth_hash(request, usuario)
                    messages.success(request, f"Listo, {empleado.primer_nombre} tiene una clave nueva.")
                else:
                    servicios.crear_acceso(empleado, form)
                    messages.success(request, f"Listo, {empleado.primer_nombre} ya puede entrar al sistema.")
            except ValidationError as error:
                mostrar_errores(request, error)
            else:
                return redirect(empleado)
    else:
        form = AccesoClaveForm(usuario) if usuario else AccesoNuevoForm()
    return render(request, "formulario.html", {
        "titulo": f"Clave de {empleado.nombre}" if usuario else f"Dar acceso a {empleado.nombre}",
        "ayuda": ("Escribí la clave nueva dos veces." if usuario
                  else "Elegí un usuario y una clave. Después pasale los datos en persona."),
        "form": form,
        "texto_boton": "Guardar clave" if usuario else "Dar acceso",
        "url_volver": empleado.get_absolute_url(),
    })


@solo_duenio
def baja_empleado(request, pk):
    """Da de baja a un empleado desde su último día de trabajo. Se conserva todo y se corta el acceso."""
    empleado = get_object_or_404(Empleado.objects.select_related("usuario"), pk=pk)
    if not empleado.activo:
        messages.info(request, f"{empleado.nombre} ya figura de baja.")
        return redirect(empleado)
    if request.method == "POST":
        form = BajaForm(request.POST, empleado=empleado)
        if form.is_valid():
            try:
                servicios.dar_de_baja(empleado, form.cleaned_data["fecha"], request.user)
            except ValidationError as error:
                mostrar_errores(request, error)
            else:
                messages.success(
                    request,
                    f"Listo, se dio de baja a {empleado.nombre} desde el "
                    f"{fecha_corta(form.cleaned_data['fecha'])}. No se borra nada: queda en la lista de bajas.",
                )
                return redirect(empleado)
    else:
        form = BajaForm(empleado=empleado)
    return render(request, "formulario.html", {
        "titulo": f"Dar de baja a {empleado.nombre}",
        "ayuda": "Se cobra hasta ese día inclusive. Si tiene usuario, deja de poder entrar.",
        "form": form,
        "texto_boton": "Dar de baja",
        "clase_boton": "btn-danger",
        "url_volver": empleado.get_absolute_url(),
    })


@solo_duenio
def reactivar_empleado(request, pk):
    """Vuelve a dar de alta a quien se había ido: GET pregunta, POST lo hace."""
    empleado = get_object_or_404(Empleado, pk=pk)
    if empleado.activo:
        messages.info(request, f"{empleado.nombre} ya está trabajando.")
        return redirect(empleado)
    if request.method == "POST":
        try:
            servicios.reactivar(empleado)
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            messages.success(
                request, f"Listo, {empleado.nombre} vuelve a trabajar desde hoy. No cobra el tiempo que no estuvo.",
            )
        return redirect(empleado)
    return render(request, "confirmar_accion.html", {
        "titulo": f"¿Reactivar a {empleado.nombre}?",
        "objeto": empleado,
        "mensaje": "Vuelve a trabajar desde hoy. No se le cuenta el tiempo que estuvo de baja.",
        "texto_boton": "Reactivar",
        "clase_boton": "cp-btn-reservar",
        "url_volver": empleado.get_absolute_url(),
    })


# ---------------------------------------------------------------- gastos

@solo_duenio
@require_GET
def listar_gastos(request):
    """Los gastos del período, con el total (sin contar los anulados)."""
    form = RangoForm(request.GET or None)
    desde, hasta = form.rango()
    gastos = Gasto.objects.filter(fecha__range=(desde, hasta)).select_related("categoria")
    total = gastos.filter(anulado=False).aggregate(total=Sum("monto"))["total"] or 0
    return render(request, "oficina/listar_gastos.html", {
        "form": form,
        "page_obj": Paginator(gastos, 20).get_page(request.GET.get("page")),
        "total": total,
        "atajos": cuentas.atajos(desde, hasta),
        "desde": desde,
        "hasta": hasta,
        "periodo": cuentas.periodo(desde, hasta),
    })


@solo_duenio
def crear_gasto(request):
    """Carga un gasto."""
    if request.method == "POST":
        form = GastoForm(request.POST)
        if form.is_valid():
            gasto = form.save()
            messages.success(
                request, f"Listo, se cargó el gasto de {en_pesos(gasto.monto)} en {gasto.categoria.nombre}.",
            )
            return redirect("oficina:listar_gastos")
    else:
        form = GastoForm()
    return render(request, "formulario.html", {
        "titulo": "Cargar un gasto",
        "ayuda": "Los sueldos no se cargan: se suman solos desde Empleados.",
        "form": form,
        "texto_boton": "Guardar gasto",
        "url_volver": reverse("oficina:listar_gastos"),
    })


@solo_duenio
def editar_gasto(request, pk):
    """Corrige un gasto. Uno anulado no se edita."""
    gasto = get_object_or_404(Gasto, pk=pk)
    if gasto.anulado:
        messages.info(request, "Ese gasto está anulado, así que no se puede cambiar. Cargá uno nuevo si hace falta.")
        return redirect("oficina:listar_gastos")
    if request.method == "POST":
        form = GastoForm(request.POST, instance=gasto)
        if form.is_valid():
            form.save()
            messages.success(request, "Listo, se guardaron los cambios del gasto.")
            return redirect("oficina:listar_gastos")
    else:
        form = GastoForm(instance=gasto)
    return render(request, "formulario.html", {
        "titulo": "Editar el gasto",
        "form": form,
        "texto_boton": "Guardar cambios",
        "url_volver": reverse("oficina:listar_gastos"),
    })


@solo_duenio
def anular_gasto(request, pk):
    """Anula un gasto (no se borra, queda tachado): GET pregunta, POST lo hace."""
    gasto = get_object_or_404(Gasto.objects.select_related("categoria"), pk=pk)
    if gasto.anulado:
        messages.info(request, "Ese gasto ya estaba anulado.")
        return redirect("oficina:listar_gastos")
    if request.method == "POST":
        try:
            gasto.anular()
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            messages.success(request, "Listo, el gasto quedó anulado. Ya no se suma en las cuentas.")
        return redirect("oficina:listar_gastos")
    return render(request, "confirmar_accion.html", {
        "titulo": "¿Anular este gasto?",
        "objeto": f"{gasto.categoria.nombre} · {en_pesos(gasto.monto)} · {fecha_corta(gasto.fecha)}",
        "mensaje": "No se borra: queda en la lista tachado, pero ya no se suma en las cuentas.",
        "texto_boton": "Anular gasto",
        "url_volver": reverse("oficina:listar_gastos"),
    })


# ---------------------------------------------------------------- historial

@solo_duenio
@require_GET
def historial(request):
    """Quién del personal hizo qué y cuándo, lo último primero."""
    registros = Paginator(RegistroCambio.objects.all(), 30)
    return render(request, "oficina/historial.html", {"page_obj": registros.get_page(request.GET.get("page"))})


# ---------------------------------------------------------------- actividades

@require_GET
def actividades(request):
    """Las actividades que vienen, abierta a todo el mundo."""
    return render(request, "oficina/actividades.html", {
        "actividades": servicios.proximas_actividades(),
    })


@login_required
@require_GET
def administrar_actividades(request):
    """Para el personal: las que se muestran y, aparte, las quitadas o de un día que ya pasó."""
    hoy = timezone.localdate()
    activas, pasadas = [], []
    for actividad in Actividad.objects.all():
        actividad.fecha_proxima = actividad.proxima(hoy)
        if actividad.activa and actividad.fecha_proxima:
            activas.append(actividad)
        else:
            pasadas.append(actividad)
    activas.sort(key=lambda a: (a.fecha_proxima, a.hora))
    return render(request, "oficina/administrar_actividades.html", {
        "activas": activas,
        "pasadas": pasadas,
    })


@login_required
def crear_actividad(request):
    """Carga una actividad."""
    if request.method == "POST":
        form = ActividadForm(request.POST)
        if form.is_valid():
            actividad = form.save()
            messages.success(request, f"Listo, se cargó la actividad «{actividad.nombre}».")
            return redirect("oficina:administrar_actividades")
    else:
        form = ActividadForm()
    return render(request, "formulario.html", {
        "titulo": "Nueva actividad",
        "ayuda": "Si se repite, poné el primer día y tildá que es semanal.",
        "form": form,
        "texto_boton": "Guardar actividad",
        "url_volver": reverse("oficina:administrar_actividades"),
    })


@login_required
def editar_actividad(request, pk):
    """Corrige una actividad."""
    actividad = get_object_or_404(Actividad, pk=pk)
    if request.method == "POST":
        form = ActividadForm(request.POST, instance=actividad)
        if form.is_valid():
            form.save()
            messages.success(request, "Listo, se guardaron los cambios de la actividad.")
            return redirect("oficina:administrar_actividades")
    else:
        form = ActividadForm(instance=actividad)
    return render(request, "formulario.html", {
        "titulo": f"Editar «{actividad.nombre}»",
        "form": form,
        "texto_boton": "Guardar cambios",
        "url_volver": reverse("oficina:administrar_actividades"),
    })


@login_required
@require_GET
def lista_para_anotarse(request, pk):
    """Hoja para imprimir y dejar en recepción: la actividad y renglones en blanco para anotarse (D-112)."""
    actividad = get_object_or_404(Actividad, pk=pk)
    actividad.fecha_proxima = actividad.proxima()
    return render(request, "oficina/lista_para_anotarse.html", {
        "actividad": actividad, "renglones": range(1, RENGLONES_PARA_ANOTARSE + 1),
    })


@login_required
@require_POST
def cambiar_actividad(request, pk):
    """Quita la actividad de la página o vuelve a mostrarla (no se borra)."""
    actividad = get_object_or_404(Actividad, pk=pk)
    actividad.activa = not actividad.activa
    actividad.save(update_fields=["activa"])
    if actividad.activa:
        messages.success(request, f"Listo, «{actividad.nombre}» se vuelve a mostrar.")
    else:
        messages.success(request, f"Listo, «{actividad.nombre}» ya no se muestra. Podés volver a mostrarla cuando quieras.")
    return redirect("oficina:administrar_actividades")


# ---------------------------------------------------------------- promociones (D-114)

@solo_duenio
@require_GET
def listar_promociones(request):
    """Los días con poca gente y las promociones cargadas."""
    return render(request, "oficina/promociones.html", {
        "flojos": servicios.dias_flojos(),
        "promociones": Promocion.objects.select_related("temporada"),
    })


@solo_duenio
def crear_promocion(request):
    """Crea una promoción. Desde "días con poca gente" las fechas ya vienen puestas."""
    if request.method == "POST":
        form = PromocionForm(request.POST)
        if form.is_valid():
            try:
                promocion = servicios.crear_promocion(form.save(commit=False))
            except ValidationError as error:
                mostrar_errores(request, error)
            else:
                messages.success(request, f"Listo, «{promocion.nombre}» ya tiene el precio puesto. Ahora avisales a los huéspedes.")
                return redirect("oficina:enviar_promocion", pk=promocion.pk)
    else:
        form = PromocionForm(initial={
            "descuento": 15, "desde": request.GET.get("desde", ""), "hasta": request.GET.get("hasta", ""),
        })
    return render(request, "formulario.html", {
        "titulo": "Nueva promoción",
        "ayuda": "El descuento se aplica solo a las reservas nuevas de esas noches, en la página y en recepción.",
        "form": form,
        "texto_boton": "Crear la promoción",
        "url_volver": reverse("oficina:listar_promociones"),
    })


def texto_de_promocion(request, promocion, nombre=""):
    """El mensaje listo para mandar, con las fechas, el descuento y el link para ver si hay lugar."""
    link = request.build_absolute_uri(reverse("reservas:disponibilidad"))
    partes = [
        f"Hola{' ' + nombre if nombre else ''}, te escribimos de CHECKPOINT Bariloche.",
        promocion.mensaje,
        f"{promocion.nombre}: {promocion.descuento} % de descuento en las noches del "
        f"{promocion.desde:%d/%m} al {promocion.hasta:%d/%m}.",
        f"Mirá si hay lugar: {link}",
        "Si preferís no recibir promociones, respondé este mensaje y no te escribimos más.",
    ]
    return "\n\n".join(parte for parte in partes if parte)


def link_de_mail(direcciones, asunto, texto):
    """Link que abre el programa de mail con todo escrito; las direcciones van en copia oculta."""
    datos = urlencode({"bcc": ",".join(direcciones), "subject": asunto, "body": texto}, quote_via=quote)
    return f"mailto:?{datos}"


@solo_duenio
@require_GET
def enviar_promocion(request, pk):
    """Para mandar la promoción por WhatsApp o por mail. El sistema no manda nada solo: deja el mensaje listo."""
    promocion = get_object_or_404(Promocion, pk=pk)
    canal = "mail" if request.GET.get("canal") == "mail" else "whatsapp"
    huespedes = servicios.a_quienes_ofrecer(promocion, canal)
    general = texto_de_promocion(request, promocion)
    asunto = f"{promocion.nombre}: {promocion.descuento} % de descuento en CHECKPOINT Bariloche"
    tandas = []
    for huesped in huespedes:
        texto = quote(texto_de_promocion(request, promocion, huesped.nombre.split()[0]))
        huesped.link = f"https://wa.me/{huesped.telefono.lstrip('+')}?text={texto}"
    if canal == "mail":
        mails = [huesped.email for huesped in huespedes]
        tandas = [
            {"cantidad": len(mails[i:i + MAILS_POR_TANDA]), "link": link_de_mail(mails[i:i + MAILS_POR_TANDA], asunto, general)}
            for i in range(0, len(mails), MAILS_POR_TANDA)
        ]
    return render(request, "oficina/enviar_promocion.html", {
        "promocion": promocion, "canal": canal, "huespedes": huespedes, "texto": general,
        "tandas": tandas, "link_general": f"https://wa.me/?text={quote(general)}",
    })


@solo_duenio
def quitar_promocion(request, pk):
    """Saca el precio de la promoción, tras confirmar."""
    promocion = get_object_or_404(Promocion, pk=pk)
    if request.method == "POST":
        try:
            servicios.quitar_promocion(promocion)
        except ValidationError as error:
            mostrar_errores(request, error)
        else:
            messages.success(request, f"Listo, «{promocion.nombre}» se quitó y vuelve el precio de siempre.")
        return redirect("oficina:listar_promociones")
    return render(request, "confirmar_accion.html", {
        "titulo": "¿Quitar la promoción?",
        "objeto": promocion,
        "mensaje": "Vuelve el precio de siempre. Las reservas que ya se hicieron mantienen su total.",
        "texto_boton": "Quitar promoción",
        "url_volver": reverse("oficina:listar_promociones"),
    })


# ---------------------------------------------------------------- mi página (D-119)

@login_required
def mi_pagina(request):
    """La temática y los textos de la portada, y las fechas especiales. La usan el Dueño y Recepción."""
    pagina = PaginaWeb.actual()
    form = PaginaWebForm(request.POST or None, instance=pagina)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Listo, la portada ya se ve así.")
        return redirect("oficina:mi_pagina")
    return render(request, "oficina/mi_pagina.html", {
        "form": form,
        "tematicas": [{"clave": clave, **tema} for clave, tema in TEMATICAS.items()],
        "fechas": FechaEspecial.objects.all(),
    })


def _formulario_de_fecha(request, fecha, titulo):
    """Alta y edición de una fecha especial: el mismo formulario."""
    form = FechaEspecialForm(request.POST or None, instance=fecha)
    if request.method == "POST" and form.is_valid():
        fecha = form.save()
        messages.success(request, f"Listo, «{fecha.titulo}» quedó guardada.")
        return redirect("oficina:mi_pagina")
    return render(request, "formulario.html", {
        "titulo": titulo,
        "ayuda": "Se muestra en la portada con un botón para ver si hay lugar en esos días.",
        "form": form,
        "texto_boton": "Publicar" if fecha is None else "Guardar cambios",
        "url_volver": reverse("oficina:mi_pagina"),
    })


@login_required
def crear_fecha_especial(request):
    """Publica una invitación para unos días: Navidad, Año Nuevo, un feriado largo."""
    return _formulario_de_fecha(request, None, "Nueva fecha especial")


@login_required
def editar_fecha_especial(request, pk):
    """Corrige una fecha especial."""
    return _formulario_de_fecha(request, get_object_or_404(FechaEspecial, pk=pk), "Editar la fecha especial")


@login_required
@require_POST
def cambiar_fecha_especial(request, pk):
    """Quita la fecha especial de la portada o la vuelve a mostrar (no se borra)."""
    fecha = get_object_or_404(FechaEspecial, pk=pk)
    fecha.activa = not fecha.activa
    fecha.save()
    messages.success(request, f"Listo, «{fecha.titulo}» {'se vuelve a mostrar' if fecha.activa else 'ya no se muestra'}.")
    return redirect("oficina:mi_pagina")


# ---------------------------------------------------------------- caja (D-120)

@login_required
def caja(request):
    """El cierre del día: cuánto efectivo tendría que haber, cuánto se contó y los últimos cierres."""
    abierta = servicios.caja_abierta()
    form = CierreCajaForm(request.POST or None, initial={"esperado": abierta["esperado"]})
    if request.method == "POST" and form.is_valid():
        datos = form.cleaned_data
        empleado = Empleado.objects.filter(usuario=request.user).first()
        try:
            cierre = servicios.cerrar_caja(
                datos["contado"], datos["nota"], empleado.nombre if empleado else request.user.get_username(),
                esperado_visto=datos["esperado"],
            )
        except ValidationError as error:
            if hasattr(error, "error_dict"):
                for campo, mensajes in error.message_dict.items():
                    for mensaje in mensajes:
                        form.add_error(campo if campo in form.fields else None, mensaje)
            else:
                mostrar_errores(request, error)
                return redirect("oficina:caja")
        else:
            messages.success(request, f"Listo, la caja quedó cerrada con {en_pesos(cierre.contado)}. {cierre.resultado}.")
            return redirect("oficina:caja")
    return render(request, "oficina/caja.html", {
        "caja": abierta, "form": form, "cierres": CierreCaja.objects.all()[:10],
    })
