"""Eventos (D-116) y nombres de quienes se alojan (D-117).

Un evento es mucha gente, varias habitaciones y un solo titular. Cada habitación es una Reserva común: acá no
hay reglas nuevas sobre fechas, capacidad o precio, se usan las de servicios.py para cada una, todo o nada.
"""
from decimal import ROUND_DOWN, Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from habitaciones.models import Habitacion
from habitaciones.precios import en_pesos
from huespedes.mensajes import comparten_nombre
from huespedes.models import Huesped
from huespedes.validaciones import para_comparar

from . import servicios
from .models import Acompanante, Evento, Reserva

OPCIONES_A_MOSTRAR = 5
OPCIONES_A_COMPARAR = 40  # se buscan más de las que se muestran: muchas se descartan por parecidas


# ---------------------------------------------------------------- qué habitaciones ofrecer

def lugares_libres(ingreso, egreso):
    """Para cuánta gente hay lugar en esas fechas, usando todas las habitaciones libres."""
    return sum(f["habitacion"].capacidad for f in servicios.habitaciones_disponibles(ingreso, egreso, 1))


def _resumen(filas):
    """En palabras, de qué tamaño son las habitaciones: "2 para 6 · 3 para 4"."""
    capacidades = [f["habitacion"].capacidad for f in filas]
    return " · ".join(f"{capacidades.count(c)} para {c}" for c in sorted(set(capacidades), reverse=True))


def _menos_habitaciones(ingreso, egreso, personas):
    """La opción con todos más juntos: las habitaciones más grandes y, entre iguales, las más baratas."""
    libres = servicios.habitaciones_disponibles(ingreso, egreso, 1)
    elegidas, lugares = [], 0
    for fila in sorted(libres, key=lambda f: (-f["habitacion"].capacidad, f["total"])):
        if lugares >= personas:
            break
        elegidas.append(fila)
        lugares += fila["habitacion"].capacidad
    return [f["habitacion"].pk for f in elegidas] if lugares >= personas else []


def armar_opcion(ingreso, egreso, personas, habitaciones):
    """La opción formada por esas habitaciones (sus números internos), si siguen libres y entran todos."""
    libres = [f for f in servicios.habitaciones_disponibles(ingreso, egreso, 1) if f["habitacion"].pk in habitaciones]
    if len(libres) != len(set(habitaciones)) or not libres:
        raise ValidationError("Alguna de esas habitaciones ya no está libre. Elegí otra opción.")
    if sum(f["habitacion"].capacidad for f in libres) < personas or len(libres) > personas:
        raise ValidationError("En esas habitaciones no entran todos. Elegí otra opción.")
    return _completar({
        "filas": servicios.repartir(libres, personas), "noches": (egreso - ingreso).days,
        "personas": personas, "total": sum((f["total"] for f in libres), Decimal("0")),
    })


def _completar(opcion):
    """Le suma a una combinación lo que se muestra para elegirla."""
    filas = opcion["filas"]
    lugares = sum(f["habitacion"].capacidad for f in filas)
    return {
        **opcion,
        "resumen": _resumen(filas),
        "sobran": lugares - opcion["personas"],
        "por_persona": opcion["total"] / opcion["personas"],
        "codigo": "-".join(str(f["habitacion"].pk) for f in filas),  # para elegirla desde la dirección
        "etiqueta": "",
    }


def opciones_para_evento(ingreso, egreso, personas):
    """Hasta 5 formas de alojar a todos, de la más barata a la más cara.

    Si la que usa menos habitaciones no está entre las más baratas, se agrega: a veces conviene pagar un poco
    más para estar todos juntos. Se descartan las que tienen una habitación de más y, entre las que juntan
    habitaciones del mismo tamaño, queda solo la más barata: así las opciones son distintas de verdad.
    """
    opciones = []
    vistas = set()
    for combinacion in servicios.combinaciones_de_habitaciones(ingreso, egreso, personas, OPCIONES_A_COMPARAR):
        opcion = _completar(combinacion)
        la_mas_chica = min(f["habitacion"].capacidad for f in opcion["filas"])
        if opcion["sobran"] < la_mas_chica and opcion["resumen"] not in vistas:
            vistas.add(opcion["resumen"])
            opciones.append(opcion)
    if not opciones:
        return []
    juntos = armar_opcion(ingreso, egreso, personas, _menos_habitaciones(ingreso, egreso, personas))
    elegidas = opciones[:OPCIONES_A_MOSTRAR]
    minimo = min(len(o["filas"]) for o in elegidas)
    if len(juntos["filas"]) < minimo:
        elegidas = elegidas[:OPCIONES_A_MOSTRAR - 1] + [juntos]
        minimo = len(juntos["filas"])
    elegidas.sort(key=lambda o: (o["total"], len(o["filas"])))
    if len(elegidas) > 1:
        next(o for o in elegidas if len(o["filas"]) == minimo)["etiqueta"] = "Menos habitaciones"
        elegidas[0]["etiqueta"] = "La más barata"
    return elegidas


# ---------------------------------------------------------------- crear y cobrar

@transaction.atomic
def crear_evento(datos, nombre, ingreso, egreso, personas, habitaciones):
    """Alta completa del evento: el titular, una reserva por habitación, los nombres y el pago. Todo o nada.

    `datos` es el cleaned_data de DatosReservaForm, el mismo de "Nueva reserva".
    """
    opcion = armar_opcion(ingreso, egreso, personas, habitaciones)
    evento = Evento(
        nombre=nombre, titular=servicios.huesped_del_formulario(datos),
        ingreso=ingreso, egreso=egreso, personas=personas,
    )
    evento.full_clean()
    evento.save()
    ya_pago = datos["pago"] == "ahora"
    for fila in opcion["filas"]:
        servicios.crear_reserva(
            evento.titular, fila["habitacion"], ingreso, egreso, fila["personas"],
            forma_pago=datos["forma_pago"], horas=None if ya_pago else int(datos["pago"]), evento=evento,
        )
    if datos.get("acompanantes"):
        resultado = cargar_personas(_releer(evento).activas, datos["acompanantes"])
        if resultado["no_entran"]:
            raise ValidationError(f"Hay más nombres que personas. No entran: {', '.join(resultado['no_entran'])}.")
    if ya_pago:
        registrar_pago(evento, datos.get("monto") or opcion["total"], datos["forma_pago"], datos.get("comprobante"))
    return _releer(evento)


def _releer(evento):
    """El evento tal como está ahora en la base (sin las reservas que ya se habían leído)."""
    return Evento.objects.select_for_update().select_related("titular").get(pk=evento.pk)


@transaction.atomic
def registrar_pago(evento, monto, medio, comprobante=None):
    """Reparte un pago entre las habitaciones, en proporción a lo que falta de cada una.

    Así todas reciben algo y quedan confirmadas con una sola seña. En la última va lo que resta del reparto.
    """
    evento = _releer(evento)
    if monto is None or monto <= 0:
        raise ValidationError("El monto tiene que ser mayor que 0.")
    if monto > evento.saldo:
        raise ValidationError(
            f"A este evento solo le faltan {en_pesos(evento.saldo)}: no se puede cobrar más que eso."
        )
    resta, falta = monto, evento.saldo
    for reserva in [r for r in evento.activas if r.saldo > 0]:
        parte = (resta * reserva.saldo / falta).quantize(Decimal("1"), rounding=ROUND_DOWN)
        parte = max(parte, resta - (falta - reserva.saldo))  # lo que sigue no puede recibir más que su saldo
        resta, falta = resta - parte, falta - reserva.saldo
        if parte <= 0:
            raise ValidationError("Es muy poca plata para repartir entre todas las habitaciones.")
        servicios.registrar_pago(reserva, parte, medio, comprobante)
        comprobante = None  # el archivo queda una sola vez, en el primer pago
    return _releer(evento)


@transaction.atomic
def registrar_devolucion(evento, monto, medio):
    """Devuelve plata del evento, sacándola de cada habitación hasta completar el monto."""
    evento = _releer(evento)
    cobrado = sum((r.pagado for r in evento.todas), Decimal("0"))
    if monto is None or monto <= 0:
        raise ValidationError("El monto tiene que ser mayor que 0.")
    if monto > cobrado:
        raise ValidationError(f"Solo se cobraron {en_pesos(cobrado)}: no se puede devolver más.")
    # Primero las canceladas: es la plata que seguro hay que devolver
    for reserva in sorted(evento.todas, key=lambda r: r.estado != Reserva.CANCELADA):
        parte = min(monto, reserva.pagado)
        if parte > 0:
            servicios.registrar_devolucion(reserva, parte, medio)
            monto -= parte
    return _releer(evento)


# ---------------------------------------------------------------- lo que se hace con todas las habitaciones juntas

@transaction.atomic
def cancelar_evento(evento):
    """Cancela todas las habitaciones. Si el titular no tiene otra reserva, queda de baja (D-118)."""
    evento = _releer(evento)
    if not evento.puede_cancelarse:
        raise ValidationError("Este evento ya no se puede cancelar: está cancelado, ya terminó o ya llegó alguien.")
    for reserva in evento.activas:
        servicios.cancelar_reserva(reserva)
    return _releer(evento)


@transaction.atomic
def recuperar_evento(evento, horas):
    """Da un plazo nuevo a las habitaciones que vencieron, si todas siguen libres."""
    evento = _releer(evento)
    vencidas = [r for r in evento.activas if r.vencida]
    if not vencidas:
        raise ValidationError("Este evento no está vencido.")
    for reserva in vencidas:
        servicios.recuperar_reserva(reserva, horas)
    return _releer(evento)


@transaction.atomic
def registrar_llegada(evento):
    """Marca la llegada de todas las habitaciones que faltan."""
    por_llegar = [r for r in _releer(evento).activas if r.puede_llegar]
    if not por_llegar:
        raise ValidationError("No hay ninguna llegada para registrar hoy.")
    for reserva in por_llegar:
        servicios.registrar_llegada(reserva)
    return len(por_llegar)


@transaction.atomic
def registrar_salida(evento):
    """Marca la salida de todas las habitaciones que siguen ocupadas."""
    por_salir = [r for r in _releer(evento).activas if r.puede_salir]
    if not por_salir:
        raise ValidationError("No hay ninguna salida para registrar.")
    for reserva in por_salir:
        servicios.registrar_salida(reserva)
    return len(por_salir)


def proximos_eventos():
    """Los eventos que todavía no terminaron, el más cercano primero."""
    return Evento.objects.filter(egreso__gte=timezone.localdate()).select_related("titular").order_by("ingreso", "pk")


def eventos_pasados():
    """Los que ya terminaron, el último primero."""
    return Evento.objects.filter(egreso__lt=timezone.localdate()).select_related("titular")


# ---------------------------------------------------------------- los nombres de quienes se alojan (D-117)

@transaction.atomic
def cargar_personas(reservas, personas):
    """Anota a los acompañantes en las habitaciones, en orden, hasta completar cada una.

    Se puede pegar la misma lista dos veces: a quien ya está no se lo repite (solo se le suma el documento, si
    faltaba), y el titular no cuenta como acompañante. Devuelve {"cargadas", "no_entran"}.
    """
    titular = reservas[0].huesped
    conocidos = {
        para_comparar(a.nombre): a for a in Acompanante.objects.filter(reserva__in=reservas)
    }
    lugares = {r.pk: r.lugares_para_acompanantes - r.acompanantes.count() for r in reservas}
    resultado = {"cargadas": 0, "no_entran": []}
    for persona in personas:
        nombre, documento = persona["nombre"], persona.get("documento") or ""
        if para_comparar(nombre) == para_comparar(titular.nombre) or (documento and documento == titular.documento):
            continue
        acompanante = conocidos.get(para_comparar(nombre))
        if acompanante is None:
            reserva = next((r for r in reservas if lugares[r.pk] > 0), None)
            if reserva is None:
                resultado["no_entran"].append(nombre)
                continue
            lugares[reserva.pk] -= 1
            acompanante = Acompanante(reserva=reserva, nombre=nombre)
            conocidos[para_comparar(nombre)] = acompanante
        elif acompanante.documento or not documento:
            continue
        acompanante.documento = documento
        acompanante.full_clean()
        acompanante.save()
        resultado["cargadas"] += 1
    return resultado


@transaction.atomic
def cargar_respuesta(reservas, respuesta):
    """Guarda lo que contestó el huésped: completa los datos que le faltaban al titular y anota al resto.

    `respuesta` viene de huespedes.mensajes.leer_respuesta. Lo que ya estaba cargado no se pisa.
    """
    titular = Huesped.objects.select_for_update().get(pk=reservas[0].huesped_id)
    personas = list(respuesta["personas"])
    nombre = respuesta["nombre"]
    if nombre and not comparten_nombre(nombre, titular.nombre):  # contestó otra persona: es un acompañante
        personas.insert(0, {"nombre": nombre, "documento": respuesta["documento"]})
        respuesta = {**respuesta, "documento": "", "pais": "", "alergias": ""}
    elif not nombre:  # solo mandó la lista: si está el titular, se toma su documento
        for persona in personas:
            if para_comparar(persona["nombre"]) == para_comparar(titular.nombre):
                respuesta = {**respuesta, "documento": respuesta["documento"] or persona["documento"]}
    antes = (titular.documento, titular.pais, titular.alergias)
    titular.documento = titular.documento or respuesta["documento"] or None
    titular.pais = titular.pais or respuesta["pais"]
    if respuesta["alergias"] and not titular.alergias:
        titular.tiene_alergias, titular.alergias = True, respuesta["alergias"]
    titular_completado = antes != (titular.documento, titular.pais, titular.alergias)
    if titular_completado:
        titular.full_clean()
        titular.save()
    return {**cargar_personas(reservas, personas), "titular": titular_completado, "sin_leer": respuesta["sin_leer"]}
