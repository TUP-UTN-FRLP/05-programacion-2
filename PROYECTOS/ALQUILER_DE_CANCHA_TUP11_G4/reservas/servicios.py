"""Servicios y reglas de negocio para la gestión de reservas."""

from datetime import datetime, time, timedelta

from django.core.exceptions import ValidationError

from reservas.models import Reserva

HORAS_MINIMAS = 1
HORAS_MAXIMAS = 3
HORA_APERTURA = time(8, 0)
HORA_CIERRE = time(0, 0)


def validar_horario_servicio(fecha, hora_inicio, horas):
    """Valida que la reserva esté dentro del horario de atención del predio."""
    inicio_dt, fin_dt = calcular_rango_horario(fecha, hora_inicio, horas)
    apertura_dt = datetime.combine(fecha, HORA_APERTURA)
    cierre_dt = datetime.combine(fecha + timedelta(days=1), HORA_CIERRE)

    if inicio_dt < apertura_dt or fin_dt > cierre_dt:
        raise ValidationError(
            f"El horario de atención del complejo es de "
            f"{HORA_APERTURA.strftime('%H:%M')} a "
            f"{HORA_CIERRE.strftime('%H:%M')} hs."
        )


def validar_duracion_horas(horas):
    """Valida que la duración sea un número entero entre 1 y 3 horas."""
    if isinstance(horas, bool) or not isinstance(horas, int):
        raise ValidationError(
            "La duración de la reserva debe ser un número entero de horas."
        )

    if horas < HORAS_MINIMAS or horas > HORAS_MAXIMAS:
        raise ValidationError(
            f"La duración de la reserva debe estar entre "
            f"{HORAS_MINIMAS} y {HORAS_MAXIMAS} horas."
        )


def calcular_rango_horario(fecha, hora_inicio, horas):
    # Devuelve la tupla (inicio_dt, fin_dt) a partir de fecha, hora y horas.
    inicio_dt = datetime.combine(fecha, hora_inicio)
    fin_dt = inicio_dt + timedelta(hours=horas)
    return inicio_dt, fin_dt


def hay_solapamiento_horario(
    inicio_a, fin_a, inicio_b, fin_b
):
    """Indica si dos rangos semiabiertos [inicio, fin) se superponen."""
    return inicio_a < fin_b and inicio_b < fin_a


def validar_disponibilidad_cancha(cancha):
    """Valida que la cancha esté disponible para recibir reservas."""
    if cancha is None:
        raise ValidationError("Debés seleccionar una cancha válida.")

    if not cancha.estado:
        raise ValidationError(
            f"La cancha '{cancha.nombre}' no está disponible para reservar."
        )


def validar_sin_solapamiento(
    cancha,
    fecha,
    hora_inicio,
    horas,
    excluir_reserva=None,
):
    # Valida que no existan reservas superpuestas en la misma cancha y fecha.
    if cancha is None or fecha is None or hora_inicio is None:
        return

    inicio_nuevo, fin_nuevo = calcular_rango_horario(
        fecha, hora_inicio, horas
    )

    reservas_existentes = Reserva.objects.filter(
        cancha=cancha,
        fecha=fecha,
    )
    if excluir_reserva is not None and excluir_reserva.pk is not None:
        reservas_existentes = reservas_existentes.exclude(
            pk=excluir_reserva.pk)

    for existente in reservas_existentes:
        inicio_existente, fin_existente = calcular_rango_horario(
            existente.fecha,
            existente.hora_inicio,
            existente.horas,
        )
        if hay_solapamiento_horario(
            inicio_nuevo,
            fin_nuevo,
            inicio_existente,
            fin_existente,
        ):
            raise ValidationError(
                f"El horario {inicio_nuevo.strftime('%H:%M')} a "
                f"{fin_nuevo.strftime('%H:%M')} se superpone con una reserva "
                f"existente de {inicio_existente.strftime('%H:%M')} a "
                f"{fin_existente.strftime('%H:%M')} en '{cancha.nombre}'."
            )


def validar_reserva(
    cliente,
    cancha,
    fecha,
    hora_inicio,
    horas,
    excluir_reserva=None,
):
    """Ejecuta todas las reglas de negocio para una reserva."""
    if cliente is None:
        raise ValidationError("Debés seleccionar un cliente válido.")

    validar_duracion_horas(horas)
    validar_disponibilidad_cancha(cancha)

    if fecha is not None and hora_inicio is not None:
        validar_horario_servicio(fecha, hora_inicio, horas)
        validar_sin_solapamiento(
            cancha=cancha,
            fecha=fecha,
            hora_inicio=hora_inicio,
            horas=horas,
            excluir_reserva=excluir_reserva,
        )


def crear_reserva(
    *,
    cliente,
    cancha,
    fecha,
    hora_inicio,
    horas,
    estado=Reserva.ESTADO_RESERVADO,
):
    """Valida y crea una nueva reserva aplicando las reglas de negocio."""
    validar_reserva(
        cliente=cliente,
        cancha=cancha,
        fecha=fecha,
        hora_inicio=hora_inicio,
        horas=horas,
    )
    return Reserva.objects.create(
        cliente=cliente,
        cancha=cancha,
        fecha=fecha,
        hora_inicio=hora_inicio,
        horas=horas,
        estado=estado,
    )


def actualizar_reserva(
    reserva,
    *,
    cliente,
    cancha,
    fecha,
    hora_inicio,
    horas,
    estado,
):
    """Valida y actualiza una reserva existente evitando autocolisión."""
    validar_reserva(
        cliente=cliente,
        cancha=cancha,
        fecha=fecha,
        hora_inicio=hora_inicio,
        horas=horas,
        excluir_reserva=reserva,
    )
    reserva.cliente = cliente
    reserva.cancha = cancha
    reserva.fecha = fecha
    reserva.hora_inicio = hora_inicio
    reserva.horas = horas
    reserva.estado = estado
    reserva.save()
    return reserva
