"""Reglas de negocio de oficina: personal, acceso al sistema, gastos, promociones y caja (D-84, D-85, D-89, D-114, D-120).

Cada regla es una función que lanza ValidationError con un mensaje claro para el dueño.
Las vistas solo llaman a estas funciones y muestran el resultado o el mensaje.
Lo que cambia varias filas va dentro de transaction.atomic().
"""
import math
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from habitaciones.models import Habitacion, Temporada
from habitaciones.precios import PREFIJO_PROMOCION, en_pesos, temporada_del_dia, temporadas_entre
from huespedes.models import Huesped
from reservas.models import Pago, Reserva
from reservas.servicios import reservas_que_se_cruzan

from .models import (
    Actividad, CambioSueldo, CategoriaGasto, CierreCaja, Empleado, FechaEspecial, PaginaWeb, Promocion,
)
from .permisos import GRUPO_DUENIO, GRUPO_RECEPCION
from .validaciones import normalizar_texto

# Solo estos puestos entran al sistema; cada uno con su grupo (D-68, D-89)
GRUPO_POR_PUESTO = {Empleado.DUENIO: GRUPO_DUENIO, Empleado.RECEPCION: GRUPO_RECEPCION}
PUESTOS_CON_ACCESO = tuple(GRUPO_POR_PUESTO)


def _releer(empleado):
    """El empleado tal como está ahora en la base, bloqueado hasta que termine la transacción."""
    return Empleado.objects.select_for_update().select_related("usuario").get(pk=empleado.pk)


# ---------------------------------------------------------------- acceso al sistema

def sincronizar_acceso(empleado):
    """Deja el usuario del empleado acorde a su puesto: grupo Dueño o Recepción, y activo solo si trabaja.

    Quien es de Limpieza, Mantenimiento o Desayuno no entra al sistema aunque tenga usuario.
    """
    usuario = empleado.usuario
    if usuario is None:
        return
    grupo_que_va = GRUPO_POR_PUESTO.get(empleado.puesto)
    for nombre in GRUPO_POR_PUESTO.values():
        grupo, _ = Group.objects.get_or_create(name=nombre)
        if nombre == grupo_que_va:
            usuario.groups.add(grupo)
        else:
            usuario.groups.remove(grupo)
    usuario.is_active = empleado.activo and grupo_que_va is not None
    usuario.save(update_fields=["is_active"])


def crear_acceso(empleado, formulario_usuario):
    """Guarda el usuario del formulario y se lo da al empleado. Todo o nada."""
    with transaction.atomic():
        empleado = _releer(empleado)
        if not empleado.activo or empleado.puesto not in PUESTOS_CON_ACCESO:
            raise ValidationError("Solo quienes trabajan hoy como Dueño o Recepción pueden tener acceso.")
        if empleado.usuario_id:
            raise ValidationError(f"{empleado.primer_nombre} ya tiene acceso al sistema.")
        empleado.usuario = formulario_usuario.save()
        empleado.save()
        sincronizar_acceso(empleado)
    return empleado


# ---------------------------------------------------------------- sueldos y bajas

def cambiar_sueldo(empleado, sueldo, desde):
    """Anota un sueldo nuevo desde un día. Si ya había un cambio ese día, lo corrige. Solo a quien trabaja."""
    with transaction.atomic():
        empleado = _releer(empleado)
        if not empleado.activo:
            raise ValidationError(
                f"{empleado.nombre} ya no trabaja acá, no se le puede cambiar el sueldo. "
                "Si volvió, reactivalo primero."
            )
        cambio = CambioSueldo.objects.filter(empleado=empleado, desde=desde).first()
        if cambio is None:
            cambio = CambioSueldo(empleado=empleado, desde=desde)
        cambio.sueldo = sueldo
        cambio.full_clean()
        cambio.save()
    return cambio


def dar_de_baja(empleado, fecha, quien_lo_hace):
    """Baja lógica: queda el historial y se corta el acceso. Nadie puede darse de baja a sí mismo."""
    with transaction.atomic():
        empleado = _releer(empleado)
        if quien_lo_hace is not None and empleado.usuario_id == quien_lo_hace.pk:
            raise ValidationError("No podés darte de baja a vos mismo. Pedile a otra persona que lo haga.")
        if not empleado.activo:
            raise ValidationError(f"{empleado.nombre} ya figura de baja.")
        hoy = timezone.localdate()
        fecha = fecha or hoy
        if fecha > hoy:
            raise ValidationError("El último día de trabajo no puede ser futuro. Poné hoy o un día anterior.")
        empleado.dar_de_baja(fecha)
        sincronizar_acceso(empleado)
    return empleado


def reactivar(empleado):
    """Vuelve a trabajar desde hoy, sin cobrar el tiempo que no estuvo.

    Si la baja fue antes de hoy, se borran los cambios de sueldo posteriores a la baja,
    el sueldo queda en 0 desde el día siguiente al último día y vuelve al de siempre desde hoy.
    """
    with transaction.atomic():
        empleado = _releer(empleado)
        if empleado.activo:
            raise ValidationError(f"{empleado.nombre} ya está trabajando.")
        hoy = timezone.localdate()
        egreso = empleado.fecha_egreso
        ultimo_sueldo = empleado.sueldo_en(egreso)
        empleado.reactivar()  # el modelo borra el egreso
        if egreso < hoy:
            empleado.cambios_sueldo.filter(desde__gt=egreso).delete()
            dia_siguiente = egreso + timedelta(days=1)
            if dia_siguiente < hoy:  # si se fue ayer, no hay hueco que dejar en 0
                _crear_cambio(empleado, dia_siguiente, 0)
            _crear_cambio(empleado, hoy, ultimo_sueldo)
        sincronizar_acceso(empleado)
    return empleado


def _crear_cambio(empleado, desde, sueldo):
    """Crea un cambio de sueldo validado."""
    cambio = CambioSueldo(empleado=empleado, desde=desde, sueldo=sueldo)
    cambio.full_clean()
    cambio.save()
    return cambio


# ---------------------------------------------------------------- categorías de gasto

def buscar_categoria(nombre):
    """La categoría que ya existe con ese nombre (sin mirar mayúsculas ni acentos), o None."""
    clave = normalizar_texto(nombre)
    for categoria in CategoriaGasto.objects.all():
        if normalizar_texto(categoria.nombre) == clave:
            return categoria
    return None


def categoria_para(nombre):
    """Devuelve la categoría existente o crea una nueva (validada)."""
    existente = buscar_categoria(nombre)
    if existente:
        return existente
    categoria = CategoriaGasto(nombre=nombre)
    categoria.full_clean()
    categoria.save()
    return categoria


# ---------------------------------------------------------------- actividades (D-97)

def proximas_actividades(cantidad=None):
    """Las actividades activas con `fecha_proxima`, ordenadas por fecha y hora.

    Si una es de hoy y la hora ya pasó, la semanal cuenta la semana que viene y la de un día no aparece.
    """
    ahora = timezone.localtime()
    hoy = ahora.date()
    lista = []
    for actividad in Actividad.objects.filter(activa=True):
        fecha = actividad.proxima(hoy)
        if fecha == hoy and actividad.hora < ahora.time():
            fecha = hoy + timedelta(days=7) if actividad.semanal else None
        if fecha is None:
            continue
        actividad.fecha_proxima = fecha
        lista.append(actividad)
    lista.sort(key=lambda a: (a.fecha_proxima, a.hora))
    return lista[:cantidad] if cantidad else lista


# ---------------------------------------------------------------- promociones (D-114)

OCUPACION_FLOJA = 40  # por ciento: por debajo, conviene ofrecer algo
NOCHES_POR_TRAMO = 7


def _ajustes_por_dia(desde, hasta):
    """[(día, ajuste de precio que rige ese día)] entre las dos fechas, inclusive."""
    temporadas = temporadas_entre(desde, hasta)
    dias = []
    for numero in range((hasta - desde).days + 1):
        dia = desde + timedelta(days=numero)
        temporada = temporada_del_dia(temporadas, dia)
        dias.append((dia, temporada.ajuste if temporada else 0))
    return dias


@transaction.atomic
def crear_promocion(promocion):
    """Guarda la promoción y pone su precio en "Precios por fechas". Todo o nada.

    El descuento se hace sobre lo que sale cada noche en esas fechas: si la temporada alta suma 25 %, un 10 %
    de descuento deja 125 x 0,90 = 112,5, o sea +12 %. Se redondea para abajo: nunca descuenta menos que lo prometido.
    """
    promocion.full_clean()
    if promociones_vigentes().filter(desde__lte=promocion.hasta, hasta__gte=promocion.desde).exists():
        raise ValidationError("Ya hay una promoción en esas fechas. Quitala primero o elegí otras.")
    ajustes = {ajuste for _, ajuste in _ajustes_por_dia(promocion.desde, promocion.hasta)}
    if len(ajustes) > 1:
        raise ValidationError(
            "En esas fechas hay noches con distinto precio (mirá \"Precios por fechas\"). "
            "Hacé una promoción para cada parte."
        )
    ajuste = math.floor((100 + ajustes.pop()) * (100 - promocion.descuento) / 100 - 100)
    temporada = Temporada(
        nombre=f"{PREFIJO_PROMOCION}{promocion.nombre}", desde=promocion.desde, hasta=promocion.hasta, ajuste=ajuste,
    )
    temporada.full_clean()  # también controla que el precio no baje más de la mitad
    temporada.save()
    promocion.temporada = temporada
    promocion.save()
    return promocion


@transaction.atomic
def quitar_promocion(promocion):
    """Saca el precio de promoción. Las reservas que ya se hicieron mantienen su total."""
    promocion = Promocion.objects.select_for_update().get(pk=promocion.pk)
    if promocion.temporada is None:
        raise ValidationError("Esa promoción ya estaba quitada.")
    promocion.temporada.delete()
    promocion.temporada = None
    promocion.save()
    return promocion


def promociones_vigentes():
    """Las que tienen el precio puesto y todavía no terminaron, la más cercana primero."""
    return Promocion.objects.filter(
        temporada__isnull=False, hasta__gte=timezone.localdate(),
    ).order_by("desde")


def a_quienes_ofrecer(promocion, canal):
    """Los huéspedes activos con mail o con teléfono, según el canal.

    No salen quienes ya reservaron en esas fechas: pagaron el precio de siempre.
    """
    ya_reservaron = reservas_que_se_cruzan(
        promocion.desde, promocion.hasta + timedelta(days=1)).values("huesped")
    huespedes = Huesped.objects.filter(activo=True).exclude(pk__in=ya_reservaron)
    return list(huespedes.exclude(email="") if canal == "mail" else huespedes.exclude(telefono=""))


def dias_flojos(dias=30, cantidad=4):
    """Tramos de los próximos días con pocas habitaciones reservadas, para ofrecer una promoción.

    Cada tramo tiene hasta 7 noches seguidas con menos de OCUPACION_FLOJA % ocupado, el mismo precio y sin
    promoción. Devuelve hasta `cantidad`, en orden de fecha: {"desde", "hasta", "noches", "ocupacion"}.
    """
    total = Habitacion.objects.filter(activo=True).count()
    if not total:
        return []
    desde = timezone.localdate() + timedelta(days=1)  # hoy ya casi no se vende
    hasta = desde + timedelta(days=dias - 1)
    reservas = list(reservas_que_se_cruzan(desde, hasta + timedelta(days=1)).values_list("ingreso", "egreso"))
    promociones = list(promociones_vigentes())
    tramos = []
    abierto = None
    for dia, ajuste in _ajustes_por_dia(desde, hasta):
        ocupadas = sum(1 for ingreso, egreso in reservas if ingreso <= dia < egreso)
        floja = ocupadas * 100 < OCUPACION_FLOJA * total
        if not floja or any(p.desde <= dia <= p.hasta for p in promociones):
            abierto = None
            continue
        if abierto is None or abierto["ajuste"] != ajuste or abierto["noches"] == NOCHES_POR_TRAMO:
            abierto = {"desde": dia, "ajuste": ajuste, "noches": 0, "ocupadas": 0}
            tramos.append(abierto)
        abierto["hasta"] = dia
        abierto["noches"] += 1
        abierto["ocupadas"] += ocupadas
    for tramo in tramos:
        tramo["ocupacion"] = round(tramo.pop("ocupadas") * 100 / (total * tramo["noches"]))
    return [tramo for tramo in tramos if tramo["noches"] >= 2][:cantidad]


# ---------------------------------------------------------------- mi página (D-119)

def portada_de_hoy():
    """La foto, el saludo y los textos de la portada, según la temática elegida."""
    return PaginaWeb.actual().para_mostrar()


def fechas_especiales():
    """Las invitaciones que se muestran en la portada: activas y que todavía no empezaron."""
    return FechaEspecial.objects.filter(activa=True, ingreso__gte=timezone.localdate())


# ---------------------------------------------------------------- caja (D-120)

def caja_abierta():
    """El efectivo que entró y salió desde el último cierre (o desde hoy a las 0, si nunca se cerró).

    Devuelve {"desde", "movimientos", "cobrado", "devuelto", "esperado", "transferencias"}. Las transferencias
    van directo a la cuenta: se informan aparte y no se cuentan.
    """
    ultimo = CierreCaja.objects.first()
    desde = ultimo.creado if ultimo else timezone.make_aware(datetime.combine(timezone.localdate(), time.min))
    pagos = list(
        Pago.objects.filter(creado__gt=desde).select_related("reserva__huesped", "reserva__habitacion")
        .order_by("creado", "pk")
    )
    efectivo = [p for p in pagos if p.medio == Reserva.EFECTIVO]
    cobrado = sum((p.monto for p in efectivo if p.tipo == Pago.COBRO), Decimal("0"))
    devuelto = sum((p.monto for p in efectivo if p.tipo == Pago.DEVOLUCION), Decimal("0"))
    return {
        "desde": desde, "movimientos": efectivo, "cobrado": cobrado, "devuelto": devuelto,
        "esperado": cobrado - devuelto,
        "transferencias": sum(
            (p.monto for p in pagos if p.medio == Reserva.TRANSFERENCIA and p.tipo == Pago.COBRO), Decimal("0"),
        ),
    }


@transaction.atomic
def cerrar_caja(contado, nota, quien, esperado_visto=None):
    """Guarda el cierre del día. Si entró otro pago mientras se contaba, no cierra: hay que volver a contar."""
    caja = caja_abierta()
    if esperado_visto is not None and esperado_visto != caja["esperado"]:
        raise ValidationError(
            f"Mientras contabas se registró otro movimiento: ahora tendría que haber {en_pesos(caja['esperado'])}. "
            "Revisalo y volvé a cerrar."
        )
    cierre = CierreCaja(desde=caja["desde"], esperado=caja["esperado"], contado=contado, nota=nota, quien=quien)
    cierre.full_clean()
    cierre.save()
    return cierre
