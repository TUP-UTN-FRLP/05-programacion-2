"""Reglas de negocio de las reservas y de sus pagos, y consultas que las reutilizan.

Cada regla es una función que lanza ValidationError con un mensaje útil.
Las vistas solo llaman a estas funciones y muestran el resultado o el mensaje.
Todo lo que crea o cambia reservas y pagos va dentro de transaction.atomic(),
vuelve a leer la fila adentro (select_for_update) y guarda con save(), nunca con update().

Reglas: RN-02 (sin solapamientos ni mantenimiento), RN-03 (capacidad),
RN-04 (total = suma de las noches con el precio de cada día), D-78 a D-82 (pagos),
D-90 a D-94 (pedidos, llegada, salida y cambio de fechas), D-95 a D-99 (grupos, otras fechas, opiniones),
D-118 (baja del huésped que no pagó). Los eventos y los nombres de los acompañantes están en eventos.py.
"""

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Avg, Case, Count, Min, Q, Sum, Value, When
from django.urls import reverse
from django.utils import timezone

from habitaciones.models import Habitacion
from habitaciones.precios import (
    en_pesos, precio_de_la_noche, redondear, sin_promociones, temporada_del_dia, temporadas_entre,
)
from huespedes.models import Huesped

from .models import Acompanante, Pago, Pedido, Reserva, Resena

HORAS_DE_PLAZO = (2, 24)  # cuánto tiempo se guarda el lugar sin pago
MAX_PEDIDOS_POR_TELEFONO = 2  # sin responder, de un mismo teléfono


def _releer(reserva):
    """La reserva tal como está ahora en la base, bloqueada hasta que termine la transacción."""
    return Reserva.objects.select_for_update().select_related("habitacion", "huesped").get(pk=reserva.pk)


# ---------------------------------------------------------------- disponibilidad

def reservas_que_se_cruzan(ingreso, egreso, excluir=None):
    """Reservas que guardan lugar y ocupan alguna noche entre ingreso y egreso.

    Cuentan las confirmadas y las pendientes con el plazo vigente.
    Los intervalos son semiabiertos: se puede ingresar el día en que otra reserva egresa.
    """
    guardan_lugar = Q(estado=Reserva.CONFIRMADA) | Q(
        estado=Reserva.PENDIENTE, vence_en__gt=timezone.now()
    )
    cruzan = Reserva.objects.filter(guardan_lugar, ingreso__lt=egreso, egreso__gt=ingreso)
    if excluir is not None:
        cruzan = cruzan.exclude(pk=excluir.pk)
    return cruzan


def validar_capacidad(habitacion, personas):
    """RN-03: la cantidad de personas no puede superar la capacidad de la habitación."""
    if personas > habitacion.capacidad:
        raise ValidationError(
            f"La habitación {habitacion.numero} es para {habitacion.capacidad} "
            f"{'persona' if habitacion.capacidad == 1 else 'personas'}: "
            f"no puede alojar a {personas}."
        )


def _en_mantenimiento_en(habitacion, ingreso):
    """True si la habitación sigue fuera de servicio cuando llegaría el huésped."""
    return habitacion.en_mantenimiento and ingreso <= habitacion.excepcion_hasta


def validar_disponibilidad(habitacion, ingreso, egreso, excluir=None):
    """RN-02: ni otra reserva que guarde lugar ni un mantenimiento en esas noches."""
    if _en_mantenimiento_en(habitacion, ingreso):
        raise ValidationError(
            f"La habitación {habitacion.numero} no está disponible hasta el "
            f"{habitacion.excepcion_hasta:%d/%m}. Probá con otras fechas o con otra habitación."
        )
    otra = reservas_que_se_cruzan(ingreso, egreso, excluir).filter(habitacion=habitacion).first()
    if otra:
        raise ValidationError(
            f"La habitación {habitacion.numero} ya está reservada del "
            f"{otra.ingreso:%d/%m/%Y} al {otra.egreso:%d/%m/%Y}. "
            "Probá con otras fechas o con otra habitación."
        )


# ---------------------------------------------------------------- precios

def cotizar(habitacion, ingreso, egreso, temporadas=None):
    """Cuánto sale la estadía, noche por noche.

    Devuelve {"noches", "total", "lista", "ahorro", "detalle"}; `detalle` es una lista de
    {"dia", "precio", "temporada"}. `lista` es lo que saldría sin la promoción (con la temporada de
    esos días) y `ahorro`, cuánto menos se paga: 0 si no hay promoción. Si ya se buscaron las temporadas, se pasan para no repetir la consulta.
    """
    noches = (egreso - ingreso).days
    if temporadas is None:
        temporadas = temporadas_entre(ingreso, egreso - timedelta(days=1))
    de_siempre = sin_promociones(temporadas)
    detalle = []
    total = lista = Decimal("0")
    for numero in range(max(noches, 0)):
        dia = ingreso + timedelta(days=numero)
        precio = precio_de_la_noche(habitacion, dia, temporadas)
        detalle.append({"dia": dia, "precio": precio, "temporada": temporada_del_dia(temporadas, dia)})
        total += precio
        lista += precio_de_la_noche(habitacion, dia, de_siempre)
    return {
        "noches": noches, "total": total, "lista": lista, "ahorro": max(lista - total, Decimal("0")),
        "detalle": detalle,
    }


def calcular_total(reserva):
    """RN-04: el total es la suma de las noches, con el precio de cada día."""
    return cotizar(reserva.habitacion, reserva.ingreso, reserva.egreso)["total"]


def habitaciones_disponibles(ingreso, egreso, personas):
    """Búsqueda "¿hay lugar?": habitaciones activas libres en esas fechas, con su precio.

    Las fechas se validan con Reserva.clean(); la capacidad es un filtro (RN-03), el solapamiento
    usa la misma consulta de RN-02, el mantenimiento se descarta y las temporadas se leen una sola vez.
    Devuelve una lista de {"habitacion", "noches", "total", "lista", "ahorro"}.
    """
    Reserva(ingreso=ingreso, egreso=egreso).clean()  # lanza ValidationError si las fechas no sirven
    ocupadas = reservas_que_se_cruzan(ingreso, egreso).values("habitacion")
    libres = (
        Habitacion.objects.filter(activo=True, capacidad__gte=personas)
        .exclude(pk__in=ocupadas)
        .prefetch_related("comodidades")
        .order_by("precio_noche", "numero")
    )
    temporadas = temporadas_entre(ingreso, egreso - timedelta(days=1))
    resultados = []
    for habitacion in libres:
        if _en_mantenimiento_en(habitacion, ingreso):
            continue
        cotizacion = cotizar(habitacion, ingreso, egreso, temporadas)
        resultados.append({
            "habitacion": habitacion,
            "noches": cotizacion["noches"],
            "total": cotizacion["total"],
            "lista": cotizacion["lista"],
            "ahorro": cotizacion["ahorro"],
        })
    return resultados


def repartir(elegidas, personas):
    """Cuántas personas van en cada habitación: primero una en cada una, después se completa hasta la capacidad."""
    elegidas = sorted(elegidas, key=lambda f: f["habitacion"].numero)
    faltan = personas - len(elegidas)
    filas = []
    for fila in elegidas:
        extra = min(faltan, fila["habitacion"].capacidad - 1)
        faltan -= extra
        filas.append({"habitacion": fila["habitacion"], "personas": 1 + extra, "total": fila["total"]})
    return filas


def combinaciones_de_habitaciones(ingreso, egreso, personas, cuantas=1):
    """Las combinaciones libres más baratas donde entran todas las personas, de la más barata a la más cara.

    Idea (programación dinámica): `mejores[n]` guarda las formas más baratas que se encontraron de alojar a
    n personas, como (precio, cantidad de habitaciones, filas). Se prueba sumar de a una habitación; al
    iterar sobre una copia, cada habitación se usa a lo sumo una vez. Cambiar la 101 por la 102, si son
    iguales, no cuenta como otra opción. Devuelve una lista de
    {"filas", "noches", "personas", "total", "por_persona"}; este último es por noche, para mostrarlo.
    """
    libres = habitaciones_disponibles(ingreso, egreso, 1)
    mejores = {0: [(Decimal("0"), 0, [])]}
    for fila in libres:
        capacidad = fila["habitacion"].capacidad
        for lugares, opciones in list(mejores.items()):
            if lugares == personas:
                continue  # ya entran todos: otra habitación solo encarece
            cubiertos = min(personas, lugares + capacidad)
            nuevas = [(p + fila["total"], c + 1, elegidas + [fila]) for p, c, elegidas in opciones]
            mejores[cubiertos] = _mas_baratas(mejores.get(cubiertos, []) + nuevas, cuantas)
    return [
        {
            "filas": repartir(elegidas, personas), "noches": (egreso - ingreso).days,
            "personas": personas, "total": precio,
            "por_persona": redondear(precio / personas / (egreso - ingreso).days),
        }
        for precio, _, elegidas in mejores.get(personas, [])
    ]


def _mas_baratas(opciones, cuantas):
    """Las `cuantas` primeras por precio (y menos habitaciones), sin repetir las que son iguales."""
    unicas = {}
    for opcion in sorted(opciones, key=lambda o: o[:2]):
        iguales = tuple(sorted((f["habitacion"].capacidad, f["total"]) for f in opcion[2]))
        unicas.setdefault(iguales, opcion)
    return list(unicas.values())[:cuantas]


def combinar_habitaciones(ingreso, egreso, personas):
    """Grupos: la combinación libre más barata donde entran todos, o None si no alcanza el lugar."""
    opciones = combinaciones_de_habitaciones(ingreso, egreso, personas)
    return opciones[0] if opciones else None


def otras_fechas_con_lugar(ingreso, egreso, personas, cantidad=3):
    """Fechas cercanas con las mismas noches y lugar para todas las personas (D-99).

    Prueba corrimientos de +-1, +-2, +-3, +-7 y +-14 días, de los más chicos a los más grandes.
    En cada fecha toma la habitación sola más barata o, si no hay, la combinación.
    Las fechas que no sirven (por ejemplo, en el pasado) se saltean. Devuelve hasta `cantidad`
    opciones ordenadas por fecha: {"ingreso", "egreso", "noches", "total"}.
    """
    noches = (egreso - ingreso).days
    opciones = []
    for corrimiento in (1, 2, 3, 7, 14):
        for signo in (1, -1):
            if len(opciones) >= cantidad:
                break
            nuevo_ingreso = ingreso + timedelta(days=signo * corrimiento)
            nuevo_egreso = egreso + timedelta(days=signo * corrimiento)
            try:
                solas = habitaciones_disponibles(nuevo_ingreso, nuevo_egreso, personas)
                if solas:
                    elegida = min(solas, key=lambda r: r["total"])
                else:
                    elegida = combinar_habitaciones(nuevo_ingreso, nuevo_egreso, personas)
            except ValidationError:
                continue
            if elegida:
                opciones.append({
                    "ingreso": nuevo_ingreso, "egreso": nuevo_egreso, "noches": noches,
                    "total": elegida["total"],
                })
    return sorted(opciones, key=lambda o: o["ingreso"])


# ---------------------------------------------------------------- crear y cambiar reservas

@transaction.atomic
def crear_reserva(huesped, habitacion, ingreso, egreso, personas, forma_pago=Reserva.TRANSFERENCIA,
                  horas=None, evento=None):
    """Crea una reserva si cumple las reglas RN-01 a RN-04.

    Sin `horas` nace confirmada; con `horas` (2 o 24) nace esperando el pago, guardando el lugar ese tiempo.
    """
    if horas is not None and horas not in HORAS_DE_PLAZO:
        raise ValidationError("El lugar se puede guardar por 2 o por 24 horas.")
    habitacion = Habitacion.objects.select_for_update().get(pk=habitacion.pk)  # una a la vez por habitación
    reserva = Reserva(
        huesped=huesped, habitacion=habitacion, ingreso=ingreso, egreso=egreso,
        personas=personas, forma_pago=forma_pago, evento=evento,
    )
    if horas is not None:
        reserva.estado = Reserva.PENDIENTE
        reserva.vence_en = timezone.now() + timedelta(hours=horas)
    reserva.full_clean(exclude=["total"])                # 1. validaciones del modelo
    validar_capacidad(habitacion, personas)              # 2. RN-03
    validar_disponibilidad(habitacion, ingreso, egreso)  # 3. RN-02
    reserva.total = reserva.total_lista = calcular_total(reserva)  # 4. RN-04
    reserva.full_clean()                                 # 5. defensa en profundidad (incluye total)
    reserva.save()                                       # 6. recién acá se guarda
    return reserva


def huesped_del_formulario(datos):
    """El huésped del paso "Huésped y pago" (el que ya vino o uno nuevo), con sus alergias anotadas."""
    huesped = datos.get("huesped") or Huesped.por_telefono(
        datos["nombre"], datos["telefono"], datos.get("documento") or "", datos.get("pais") or "",
    )
    if datos.get("tiene_alergias"):
        huesped.tiene_alergias = True
        huesped.alergias = datos["alergias"]
        huesped.full_clean()
        huesped.save()
    return huesped


@transaction.atomic
def reservar_desde_formulario(datos, habitacion, ingreso, egreso, personas):
    """Alta completa del paso 3: huésped, reserva, acompañantes y pago, todo o nada.

    `datos` es el cleaned_data de DatosReservaForm. Si algo falla (un pago de más, la
    habitación que se ocupó), no queda ni el huésped nuevo, ni la reserva, ni el pago.
    """
    ya_pago = datos["pago"] == "ahora"
    reserva = crear_reserva(
        huesped_del_formulario(datos), habitacion, ingreso, egreso, personas,
        forma_pago=datos["forma_pago"], horas=None if ya_pago else int(datos["pago"]),
    )
    for persona in datos.get("acompanantes") or []:
        acompanante = Acompanante(reserva=reserva, **persona)
        acompanante.full_clean()
        acompanante.save()
    if ya_pago:
        registrar_pago(reserva, datos.get("monto") or reserva.total, datos["forma_pago"], datos.get("comprobante"))
    return Reserva.objects.get(pk=reserva.pk)


@transaction.atomic
def registrar_pago(reserva, monto, medio, comprobante=None):
    """Registra un pago. Cualquier pago confirma la reserva que esperaba el pago."""
    reserva = _releer(reserva)
    if reserva.estado == Reserva.CANCELADA:
        raise ValidationError("La reserva está cancelada: no se le pueden cargar pagos.")
    if monto is None or monto <= 0:
        raise ValidationError("El monto tiene que ser mayor que 0.")
    if monto > reserva.saldo:
        raise ValidationError(
            f"A esta reserva solo le faltan {en_pesos(reserva.saldo)}: no se puede cobrar más que eso."
        )
    if reserva.vencida:  # el plazo se pasó: solo se confirma si el lugar sigue libre
        validar_disponibilidad(reserva.habitacion, reserva.ingreso, reserva.egreso, excluir=reserva)
        _volver_a_activar(reserva.huesped)
    if reserva.estado == Reserva.PENDIENTE:
        reserva.estado = Reserva.CONFIRMADA
        reserva.vence_en = None
        reserva.forma_pago = medio  # dijo que pagaba de una forma y pagó de otra: queda la de verdad
        reserva.full_clean()
        reserva.save()
    pago = Pago(reserva=reserva, tipo=Pago.COBRO, medio=medio, monto=monto, comprobante=comprobante or "")
    pago.full_clean()
    pago.save()
    return pago


@transaction.atomic
def registrar_devolucion(reserva, monto, medio):
    """Devuelve plata, hasta lo que se pagó. Vale también para reservas canceladas."""
    reserva = _releer(reserva)
    if monto is None or monto <= 0:
        raise ValidationError("El monto tiene que ser mayor que 0.")
    if monto > reserva.pagado:
        raise ValidationError(f"Solo se cobraron {en_pesos(reserva.pagado)}: no se puede devolver más.")
    pago = Pago(reserva=reserva, tipo=Pago.DEVOLUCION, medio=medio, monto=monto)
    pago.full_clean()
    pago.save()
    return pago


@transaction.atomic
def hacer_descuento(reserva, monto):
    """Descuenta `monto` del total (D-109). Con 0 se saca el descuento. La vista solo se la deja al Dueño."""
    reserva = _releer(reserva)
    if reserva.estado == Reserva.CANCELADA:
        raise ValidationError("La reserva está cancelada: ya no se puede cambiar.")
    if monto is None or monto < 0:
        raise ValidationError("El descuento no puede ser menor que 0.")
    if monto >= reserva.total_lista:
        raise ValidationError(f"El total es {en_pesos(reserva.total_lista)}: el descuento tiene que ser menor.")
    if reserva.total_lista - monto < reserva.pagado:
        raise ValidationError(
            f"Ya pagó {en_pesos(reserva.pagado)}. Con ese descuento habría que devolverle plata: "
            "devolvela primero o poné un descuento más chico."
        )
    reserva.total = reserva.total_lista - monto
    reserva.full_clean()
    reserva.save()
    return reserva


@transaction.atomic
def recuperar_reserva(reserva, horas):
    """Da un plazo nuevo a una reserva vencida, si el lugar sigue libre."""
    if horas not in HORAS_DE_PLAZO:
        raise ValidationError("El lugar se puede guardar por 2 o por 24 horas.")
    reserva = _releer(reserva)
    if not reserva.vencida:
        raise ValidationError("Solo se pueden recuperar las reservas que vencieron.")
    if reserva.ingreso < timezone.localdate():
        raise ValidationError("Ya pasó la fecha de ingreso: hacé una reserva nueva.")
    validar_disponibilidad(reserva.habitacion, reserva.ingreso, reserva.egreso, excluir=reserva)
    reserva.vence_en = timezone.now() + timedelta(hours=horas)
    reserva.vencimiento_revisado = False
    reserva.full_clean()
    reserva.save()
    _volver_a_activar(reserva.huesped)
    return reserva


@transaction.atomic
def cancelar_reserva(reserva):
    """Cancela la reserva. Los pagos quedan: si hay que devolver plata, se registra aparte.

    Si era la única reserva de ese huésped, también queda de baja (D-118).
    """
    reserva = _releer(reserva)
    reserva.cancelar()
    if reserva.huesped.activo and not le_queda_alguna_reserva(reserva.huesped):
        reserva.huesped.dar_de_baja()
    return reserva


# ---------------------------------------------------------------- huéspedes que no pagaron (D-118)

def le_queda_alguna_reserva(huesped):
    """True si tiene otra reserva que valga: confirmada (aunque ya haya terminado) o esperando el pago en plazo."""
    return Reserva.objects.filter(huesped=huesped).filter(
        Q(estado=Reserva.CONFIRMADA) | Q(estado=Reserva.PENDIENTE, vence_en__gt=timezone.now())
    ).exists()


def _volver_a_activar(huesped):
    """La reserva vuelve a valer: si su huésped había quedado de baja por no pagar, se reactiva."""
    if not huesped.activo:
        huesped.reactivar()


@transaction.atomic
def dar_de_baja_a_quienes_no_pagaron():
    """Revisa las reservas que vencieron sin pago: si era la única de ese huésped, queda de baja.

    No hay tareas programadas: se llama al abrir "Hoy" y "Reservas". Cada vencimiento se revisa una sola vez,
    así, si alguien reactiva al huésped a mano, no se lo vuelve a dar de baja. Usa update() a propósito: lo
    hace el sistema, y con save() quedaría en el historial a nombre de quien abrió la página.
    """
    vencidas = Reserva.objects.filter(
        estado=Reserva.PENDIENTE, vence_en__lte=timezone.now(), vencimiento_revisado=False,
    )
    huespedes = list(Huesped.objects.filter(reservas__in=vencidas, activo=True).distinct())
    if huespedes or vencidas.exists():
        de_baja = [h.pk for h in huespedes if not le_queda_alguna_reserva(h)]
        Huesped.objects.filter(pk__in=de_baja).update(activo=False)
        vencidas.update(vencimiento_revisado=True)


# ---------------------------------------------------------------- pedidos del público (D-90)

@transaction.atomic
def crear_pedido(datos):
    """Guarda el pedido de un visitante. No toca Reserva: un pedido nunca ocupa lugar.

    `datos` trae nombre, telefono, habitacion, ingreso, egreso, personas, forma_pago y,
    si quiere, alergias y mensaje. Valida igual que una reserva y pone un límite de pedidos
    sin responder por teléfono.
    """
    habitacion = Habitacion.objects.select_for_update().get(pk=datos["habitacion"].pk)
    pedido = Pedido(
        nombre=datos["nombre"], telefono=datos["telefono"], habitacion=habitacion,
        ingreso=datos["ingreso"], egreso=datos["egreso"], personas=datos["personas"],
        forma_pago=datos.get("forma_pago") or Reserva.TRANSFERENCIA,
        alergias=(datos.get("alergias") or "").strip(), mensaje=(datos.get("mensaje") or "").strip(),
    )
    pedido.full_clean()                                                   # 1. modelo
    validar_capacidad(habitacion, pedido.personas)                        # 2. RN-03
    validar_disponibilidad(habitacion, pedido.ingreso, pedido.egreso)     # 3. RN-02
    _controlar_limite_de_pedidos(pedido)                                  # 4. antiabuso
    pedido.total_visto = cotizar(habitacion, pedido.ingreso, pedido.egreso)["total"]
    pedido.save()
    return pedido


def _controlar_limite_de_pedidos(pedido):
    """2 pedidos sin responder por teléfono; los de fecha pasada no cuentan."""
    vigentes = Pedido.objects.filter(
        estado=Pedido.NUEVO, ingreso__gte=timezone.localdate(), telefono=pedido.telefono,
    )
    if vigentes.count() >= MAX_PEDIDOS_POR_TELEFONO:
        raise ValidationError(
            "Ya tenemos varios pedidos tuyos esperando respuesta. "
            "Escribinos por WhatsApp y lo resolvemos más rápido."
        )


def pedidos_sin_responder():
    """Los pedidos nuevos con ingreso de hoy en adelante, el más viejo primero."""
    return (
        Pedido.objects.filter(estado=Pedido.NUEVO, ingreso__gte=timezone.localdate())
        .select_related("habitacion").order_by("creado", "pk")
    )


def _pedido_sin_responder(pedido):
    """El pedido tal como está ahora en la base (bloqueado); error si ya se respondió."""
    pedido = Pedido.objects.select_for_update().get(pk=pedido.pk)
    if pedido.estado != Pedido.NUEVO:
        raise ValidationError("Este pedido ya se respondió.")
    return pedido


@transaction.atomic
def aceptar_pedido(pedido, habitacion, horas):
    """El personal acepta un pedido: nace una reserva pendiente con plazo. Todo o nada.

    Vuelve a leer el pedido, busca o crea al huésped, anota sus alergias y crea la reserva
    (que controla otra vez la capacidad y el lugar). El total sale de acá, no de `total_visto`.
    Si algo falla no queda ni el huésped nuevo.
    """
    pedido = _pedido_sin_responder(pedido)
    huesped = Huesped.por_telefono(pedido.nombre, pedido.telefono)
    if pedido.alergias:
        huesped.tiene_alergias = True
        huesped.alergias = pedido.alergias
        huesped.full_clean()
        huesped.save()
    reserva = crear_reserva(
        huesped, habitacion, pedido.ingreso, pedido.egreso, pedido.personas,
        forma_pago=pedido.forma_pago, horas=horas,
    )
    pedido.estado = Pedido.ACEPTADO
    pedido.reserva = reserva
    pedido.respondido = timezone.now()
    pedido.full_clean()
    pedido.save()
    return reserva


@transaction.atomic
def rechazar_pedido(pedido):
    """El personal responde que no hay lugar: el pedido queda como "Sin lugar"."""
    pedido = _pedido_sin_responder(pedido)
    pedido.estado = Pedido.RECHAZADO
    pedido.respondido = timezone.now()
    pedido.full_clean()
    pedido.save()
    return pedido


# ---------------------------------------------------------------- llegada, salida y cambios (D-93, D-94)

@transaction.atomic
def registrar_llegada(reserva):
    """Marca que el huésped llegó. Hace falta su documento y su país (el hostel los registra)."""
    reserva = _releer(reserva)
    if not reserva.puede_llegar:
        if reserva.llegada:
            raise ValidationError("Ya se registró la llegada de esta reserva.")
        if reserva.estado != Reserva.CONFIRMADA:
            raise ValidationError("Solo se puede registrar la llegada de una reserva confirmada: primero hay que cobrarla.")
        raise ValidationError("Hoy no es un día de la estadía: no se puede registrar la llegada.")
    if reserva.huesped.datos_incompletos:
        raise ValidationError("Antes de registrar la llegada hay que cargar el documento y el país del huésped.")
    reserva.llegada = timezone.now()
    reserva.full_clean()
    reserva.save()
    return reserva


def noches_que_se_liberan(reserva):
    """Cuántas noches quedan libres si el huésped se va hoy: solo si ya pasó al menos una."""
    hoy = timezone.localdate()
    return (reserva.egreso - hoy).days if reserva.ingreso < hoy < reserva.egreso else 0


@transaction.atomic
def registrar_salida(reserva):
    """Marca que el huésped se fue. Si se va antes, las noches que no usa quedan libres.

    El total no cambia (lo pactado se mantiene) y con saldo pendiente igual se permite:
    la vista avisa cuánto falta cobrar.
    """
    reserva = _releer(reserva)
    if not reserva.puede_salir:
        if reserva.salida:
            raise ValidationError("Ya se registró la salida de esta reserva.")
        raise ValidationError("Todavía no se registró la llegada: no se puede registrar la salida.")
    if noches_que_se_liberan(reserva):
        reserva.egreso = timezone.localdate()
    reserva.salida = timezone.now()
    reserva.full_clean()
    reserva.save()
    # Hasta las HORA_INGRESO el panel ya la muestra en limpieza; si se va más tarde, hay que marcarla
    habitacion = reserva.habitacion
    if timezone.localtime(reserva.salida).hour >= settings.HORA_INGRESO and not habitacion.en_mantenimiento:
        habitacion.marcar_sucia()
    return reserva


@transaction.atomic
def mover_reserva(reserva, habitacion, ingreso, egreso, personas):
    """Cambia fechas, habitación o personas y recalcula el total con los precios de hoy.

    Si tenía un descuento, se mantiene (nunca más grande que el total nuevo).

    Controla capacidad y lugar sin chocar con la propia reserva. Si el huésped ya llegó, el
    ingreso no cambia. El plazo de una reserva pendiente no se toca. Si ya se cobró más que
    el total nuevo, `reserva.a_favor` dice cuánto.
    """
    reserva = _releer(reserva)
    descuento = reserva.descuento
    if not reserva.puede_moverse:
        raise ValidationError("Esta reserva ya no se puede cambiar: está cancelada, vencida o terminó.")
    habitacion = Habitacion.objects.select_for_update().get(pk=habitacion.pk)
    if reserva.llegada and ingreso != reserva.ingreso:
        raise ValidationError("El huésped ya llegó: la fecha de ingreso no se puede cambiar.")
    if ingreso != reserva.ingreso:  # fecha de ingreso nueva: no en el pasado ni muy lejos
        Reserva(ingreso=ingreso, egreso=egreso).clean()
    if habitacion.pk != reserva.habitacion_id and not habitacion.activo:
        raise ValidationError("Esa habitación está dada de baja: elegí otra.")
    reserva.habitacion = habitacion
    reserva.ingreso, reserva.egreso, reserva.personas = ingreso, egreso, personas
    reserva.full_clean(exclude=["total"])
    validar_capacidad(habitacion, personas)
    validar_disponibilidad(habitacion, ingreso, egreso, excluir=reserva)
    cargados = reserva.acompanantes.count()
    if cargados > reserva.lugares_para_acompanantes:
        raise ValidationError(
            f"Ya hay {cargados} {'acompañante cargado' if cargados == 1 else 'acompañantes cargados'}: "
            "quitá primero a quien no viene."
        )
    reserva.total_lista = calcular_total(reserva)
    reserva.total = max(reserva.total_lista - descuento, Decimal("0"))
    reserva.full_clean()
    reserva.save()
    return reserva


# ---------------------------------------------------------------- panel de habitaciones

def _momento(dia, hora):
    """Fecha y hora con zona horaria: el día dado a esa hora en punto."""
    return timezone.make_aware(datetime.combine(dia, time(hora)))


def _estado_de(habitacion, reservas, ahora, hoy):
    """Estado de una habitación en `ahora`: (estado, palabra, detalle, reserva). Orden de precedencia fijo.

    Las marcas de llegada y salida (D-93) solo adelantan lo que ya se calcula por horario:
    sin marcas el resultado es el de siempre.
    """
    if habitacion.en_mantenimiento:
        return "no_disponible", "No disponible", f"Hasta el {habitacion.excepcion_hasta:%d/%m}", None
    confirmadas = [r for r in reservas if r.estado == Reserva.CONFIRMADA]
    se_fueron = {r.pk for r in confirmadas if r.salida and r.salida <= ahora}
    for reserva in confirmadas:
        if reserva.pk in se_fueron:
            continue
        desde = _momento(reserva.ingreso, settings.HORA_INGRESO)
        if reserva.llegada:
            desde = min(desde, reserva.llegada)  # llegó antes de la hora: ya está ocupada
        if desde <= ahora < _momento(reserva.egreso, settings.HORA_EGRESO):
            # llega hoy, todavía no llegó y falta limpiarla: eso es lo que hay que ver
            if habitacion.excepcion == Habitacion.SUCIA and reserva.ingreso == hoy and not reserva.llegada:
                return "limpieza", "En limpieza", f"Llega hoy: {reserva.huesped.nombre.split()[0]}", reserva
            return "ocupada", "Ocupada", f"Se va el {reserva.egreso:%d/%m}", reserva
    for reserva in confirmadas:
        if reserva.pk in se_fueron:
            # se fue: en limpieza hasta las HORA_INGRESO del día de su salida
            if ahora < _momento(timezone.localdate(reserva.salida), settings.HORA_INGRESO):
                return "limpieza", "En limpieza", "Se fue hoy", reserva
        elif reserva.egreso == hoy and _momento(hoy, settings.HORA_EGRESO) <= ahora < _momento(hoy, settings.HORA_INGRESO):
            return "limpieza", "En limpieza", "Se fue hoy", reserva
    if habitacion.excepcion == Habitacion.SUCIA:
        return "limpieza", "En limpieza", "Para limpiar", None
    for reserva in reservas:
        if reserva.pk in se_fueron:
            continue
        if reserva.ingreso == hoy and reserva.estado == Reserva.CONFIRMADA:
            return "disponible", "Disponible", f"Llega hoy: {reserva.huesped.nombre.split()[0]}", reserva
        if reserva.estado == Reserva.PENDIENTE and reserva.vence_en > ahora and reserva.ingreso <= hoy < reserva.egreso:
            plazo = timezone.localtime(reserva.vence_en)
            hasta = f"las {plazo:%H:%M}" if plazo.date() == hoy else f"el {plazo:%d/%m} {plazo:%H:%M}"
            return "disponible", "Disponible", f"Guardada hasta {hasta}", reserva
    return "disponible", "Disponible", "", None


def estado_de_habitaciones(ahora=None):
    """Cómo está cada habitación activa en `ahora`, ordenadas por número. Usa 2 consultas en total.

    Precedencia: no disponible, ocupada, en limpieza, disponible. Una reserva ocupa
    de las HORA_INGRESO del ingreso a las HORA_EGRESO del egreso.
    """
    ahora = ahora or timezone.now()
    hoy = timezone.localdate(ahora)
    habitaciones = list(Habitacion.objects.filter(activo=True).order_by("numero"))
    reservas = (
        Reserva.objects.filter(
            Q(estado=Reserva.CONFIRMADA) | Q(estado=Reserva.PENDIENTE, vence_en__gt=ahora),
            ingreso__lte=hoy, egreso__gte=hoy,
        ).select_related("huesped")
    )
    por_habitacion = {}
    for reserva in reservas:
        por_habitacion.setdefault(reserva.habitacion_id, []).append(reserva)
    panel = []
    for habitacion in habitaciones:
        estado, palabra, detalle, reserva = _estado_de(
            habitacion, por_habitacion.get(habitacion.pk, []), ahora, hoy
        )
        panel.append({
            "habitacion": habitacion, "estado": estado, "palabra": palabra,
            "detalle": detalle, "reserva": reserva,
        })
    return panel


def estado_de_habitacion(habitacion, ahora=None):
    """El mismo estado que muestra el panel, pero de una sola habitación: (estado, palabra, detalle, reserva)."""
    ahora = ahora or timezone.now()
    hoy = timezone.localdate(ahora)
    reservas = list(
        Reserva.objects.filter(
            Q(estado=Reserva.CONFIRMADA) | Q(estado=Reserva.PENDIENTE, vence_en__gt=ahora),
            habitacion=habitacion, ingreso__lte=hoy, egreso__gte=hoy,
        ).select_related("huesped")
    )
    return _estado_de(habitacion, reservas, ahora, hoy)


def aviso_al_marcar(habitacion, ahora=None):
    """Qué conviene saber antes de cambiar el estado de una habitación (D-111).

    Devuelve None si no hay nada que avisar, o {"ocupada", "reserva"}: `ocupada` es True si se supone
    que hay alguien adentro (llegó y no se registró su salida, o está en fecha) y False si es alguien que llega hoy.
    """
    ahora = ahora or timezone.now()
    hoy = timezone.localdate(ahora)
    candidatas = Reserva.objects.filter(
        habitacion=habitacion, estado=Reserva.CONFIRMADA, ingreso__lte=hoy, egreso__gte=hoy, salida__isnull=True,
    ).select_related("huesped").order_by("ingreso")
    llega = None
    for reserva in candidatas:
        if reserva.llegada or (reserva.ingreso < hoy and ahora < _momento(reserva.egreso, settings.HORA_EGRESO)):
            return {"ocupada": True, "reserva": reserva}
        if reserva.ingreso == hoy:
            llega = {"ocupada": False, "reserva": reserva}
    return llega


def reservas_durante_mantenimiento(habitacion, hasta):
    """Las reservas que ya guardan esa habitación entre hoy y `hasta`: hay que avisarles."""
    return list(
        reservas_que_se_cruzan(timezone.localdate(), hasta + timedelta(days=1))
        .filter(habitacion=habitacion).select_related("huesped")
    )


@transaction.atomic
def marcar_mantenimiento(habitacion, hasta):
    """Pone la habitación en mantenimiento y devuelve las reservas que quedan en esas noches.

    No las cancela: solo devuelve la lista para avisar a quien corresponda.
    """
    habitacion = Habitacion.objects.select_for_update().get(pk=habitacion.pk)
    habitacion.marcar_mantenimiento(hasta)  # lanza ValidationError si la fecha ya pasó
    return reservas_durante_mantenimiento(habitacion, hasta)


# ---------------------------------------------------------------- consultas para las pantallas

def reservas_para_el_listado():
    """Primero las que vienen (la más cercana arriba), después las terminadas y al final las canceladas."""
    hoy = timezone.localdate()
    return Reserva.objects.select_related("huesped", "habitacion", "evento").annotate(
        orden=Case(
            When(estado=Reserva.CANCELADA, then=Value(3)),
            When(egreso__lte=hoy, then=Value(2)),
            default=Value(1),
        ),
    ).order_by("orden", Case(When(orden=1, then="ingreso")), "-ingreso", "pk")


def habitaciones_mas_reservadas(cantidad=3):
    """Prueba social honesta: las habitaciones activas con más reservas confirmadas."""
    return (
        Habitacion.objects.filter(activo=True)
        .annotate(veces=Count("reservas", filter=Q(reservas__estado=Reserva.CONFIRMADA)))
        .filter(veces__gt=0)
        .prefetch_related("comodidades")
        .order_by("-veces", "numero")[:cantidad]
    )


def precio_desde(personas):
    """El precio por noche más barato donde entran esas personas, o None si no hay habitación para tantas."""
    habitaciones = Habitacion.objects.filter(activo=True, capacidad__gte=personas)
    return habitaciones.aggregate(minimo=Min("precio_noche"))["minimo"]


def lugares_en_total():
    """Cuántas personas entran en el hostel lleno (solo habitaciones activas)."""
    return Habitacion.objects.filter(activo=True).aggregate(total=Sum("capacidad"))["total"] or 0


def resumen_de_hoy():
    """Datos del panel "Hoy" del personal: habitaciones, pedidos, llegadas, salidas, plazos y desayunos."""
    ahora = timezone.now()
    hoy = timezone.localdate()
    confirmadas = Reserva.objects.filter(estado=Reserva.CONFIRMADA).select_related("huesped", "habitacion", "evento")
    pendientes = Reserva.objects.filter(estado=Reserva.PENDIENTE).select_related("huesped", "habitacion", "evento")
    # Duermen acá esta noche: confirmadas dentro de la estadía y que no se fueron antes.
    en_casa = list(confirmadas.filter(ingreso__lte=hoy, egreso__gt=hoy, salida__isnull=True))
    activas = Habitacion.objects.filter(activo=True).count()
    ocupadas = len({reserva.habitacion_id for reserva in en_casa})
    habitaciones = estado_de_habitaciones(ahora)
    conteo = {"disponible": 0, "ocupada": 0, "limpieza": 0, "no_disponible": 0}
    for fila in habitaciones:
        conteo[fila["estado"]] += 1
    alergias = [
        {"huesped": r.huesped, "habitacion": r.habitacion, "alergias": r.huesped.alergias}
        for r in sorted(en_casa, key=lambda r: r.habitacion.numero)
        if r.huesped.tiene_alergias and r.huesped.alergias
    ]
    return {
        "hoy": hoy,
        "manana": hoy + timedelta(days=1),
        "hora_ingreso": settings.HORA_INGRESO,
        "habitaciones": habitaciones,
        "conteo": conteo,
        "pedidos": list(pedidos_sin_responder()),
        "por_vencer": pendientes.filter(vence_en__gt=ahora).order_by("vence_en"),
        "vencidas": pendientes.filter(
            vence_en__lte=ahora, vence_en__gte=ahora - timedelta(days=2), ingreso__gte=hoy,
        ).order_by("-vence_en"),
        "llegadas": confirmadas.filter(ingreso=hoy, llegada__isnull=True).prefetch_related("pagos"),
        "salidas": confirmadas.filter(egreso=hoy, salida__isnull=True).prefetch_related("pagos"),
        "en_casa": en_casa,
        "desayunos": {"personas": sum(r.personas for r in en_casa), "alergias": alergias},
        "personas_esta_noche": sum(r.personas for r in en_casa),
        "habitaciones_activas": activas,
        "habitaciones_ocupadas": ocupadas,
        "ocupacion": round(ocupadas * 100 / activas) if activas else 0,
        "proximas": confirmadas.filter(ingreso__gt=hoy).order_by("ingreso")[:6],
    }


# ---------------------------------------------------------------- opiniones verificadas (D-96)

def enlace_para_opinar(reserva):
    """Ruta secreta para que el huésped opine: lleva la reserva firmada, no se puede adivinar."""
    token = signing.dumps(reserva.pk, salt="resena")
    return reverse("reservas:opinar", args=[token])


def reserva_del_enlace(token):
    """La reserva que corresponde al enlace, o None si está alterado o la reserva no existe."""
    try:
        pk = signing.loads(token, salt="resena")
    except signing.BadSignature:
        return None
    if not isinstance(pk, int):
        return None
    return Reserva.objects.select_related("huesped", "habitacion").filter(pk=pk).first()


@transaction.atomic
def crear_resena(reserva, datos):
    """Guarda la opinión de una estadía terminada. Una sola por reserva; nace sin revisar.

    `datos` trae nombre, puntaje y texto. No toca la reserva ni los pagos.
    """
    reserva = _releer(reserva)  # bloquea la fila: dos envíos a la vez no pasan los dos
    if Resena.objects.filter(reserva=reserva).exists():
        raise ValidationError("Ya recibimos tu opinión sobre esta estadía. ¡Gracias!")
    resena = Resena(
        reserva=reserva, nombre=datos["nombre"], puntaje=datos["puntaje"], texto=datos["texto"],
    )
    resena.full_clean()
    resena.save()
    return resena


@transaction.atomic
def revisar_opinion(resena, estado):
    """El dueño publica u oculta una opinión. El puntaje y el texto no se tocan."""
    if estado not in (Resena.PUBLICADA, Resena.OCULTA):
        raise ValidationError("Elegí si la opinión se publica o se oculta.")
    resena = Resena.objects.select_for_update().get(pk=resena.pk)
    resena.estado = estado
    resena.full_clean()
    resena.save()
    return resena


def opiniones_publicadas():
    """Las opiniones publicadas, la más nueva primero."""
    return (
        Resena.objects.filter(estado=Resena.PUBLICADA)
        .select_related("reserva", "reserva__habitacion").order_by("-creada", "-pk")
    )


def opiniones_sin_revisar():
    """Las opiniones nuevas que todavía nadie revisó, la más vieja primero."""
    return Resena.objects.filter(estado=Resena.NUEVA).select_related("reserva", "reserva__habitacion").order_by("creada", "pk")


def resumen_de_opiniones():
    """{"cantidad", "promedio"} de las publicadas; el promedio lleva un decimal o es None sin opiniones."""
    datos = Resena.objects.filter(estado=Resena.PUBLICADA).aggregate(cantidad=Count("pk"), promedio=Avg("puntaje"))
    promedio = datos["promedio"]
    return {
        "cantidad": datos["cantidad"],
        "promedio": round(Decimal(str(promedio)), 1) if promedio is not None else None,
    }


def hoja_del_dia(dia):
    """Lo que el personal se lleva impreso para un día (D-112): llegadas, salidas, quién duerme, limpieza y desayunos."""
    confirmadas = (
        Reserva.objects.filter(estado=Reserva.CONFIRMADA)
        .select_related("huesped", "habitacion").prefetch_related("pagos").order_by("habitacion__numero", "ingreso")
    )
    llegan = list(confirmadas.filter(ingreso=dia))
    se_van = list(confirmadas.filter(egreso=dia))
    duermen = list(confirmadas.filter(ingreso__lte=dia, egreso__gt=dia, salida__isnull=True))
    quien_llega = {reserva.habitacion_id: reserva for reserva in llegan}
    limpieza = {
        reserva.habitacion_id: {"habitacion": reserva.habitacion, "motivo": "Se van"} for reserva in se_van
    }
    if dia == timezone.localdate():  # la marca "para limpiar" es de ahora, no sirve para mañana
        for habitacion in Habitacion.objects.filter(activo=True, excepcion=Habitacion.SUCIA):
            limpieza.setdefault(habitacion.pk, {"habitacion": habitacion, "motivo": "Marcada para limpiar"})
    for pk, fila in limpieza.items():
        fila["llega"] = quien_llega.get(pk)
    return {
        "llegan": llegan,
        "se_van": se_van,
        "duermen": duermen,
        "personas": sum(reserva.personas for reserva in duermen),
        "alergias": [r for r in duermen if r.huesped.tiene_alergias and r.huesped.alergias],
        # Primero las que hoy reciben a alguien: son las que apuran
        "limpieza": sorted(limpieza.values(), key=lambda f: (f["llega"] is None, f["habitacion"].numero)),
    }
