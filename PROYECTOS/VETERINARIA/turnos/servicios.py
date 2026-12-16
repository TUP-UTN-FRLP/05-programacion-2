"""Reglas de negocio de los turnos: horarios libres, reservar y cancelar.

Los valores de configuración se leen de settings.py:
    DURACION_TURNO_MINUTOS, HORA_APERTURA_TURNOS, HORA_CIERRE_TURNOS
    y HORAS_CANCELACION_TURNO (si no existe, vale 24).
"""
from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Turno


def _horario():
    return (
        getattr(settings, 'HORA_APERTURA_TURNOS', 9),
        getattr(settings, 'HORA_CIERRE_TURNOS', 18),
        settings.DURACION_TURNO_MINUTOS,
    )


def _hora_local(fecha_hora):
    if timezone.is_aware(fecha_hora):
        return timezone.localtime(fecha_hora)
    return fecha_hora


def turnos_visibles(usuario):
    """El personal ve todos los turnos; un dueño, solo los de sus mascotas."""
    if usuario.is_staff:
        return Turno.objects.all()
    return Turno.objects.filter(mascota__duenios__personafisica__user=usuario)


def horarios_libres(veterinario, fecha, ahora=None):
    """Lista los inicios de bloque libres de un veterinario en una fecha.

    Un bloque no está libre si ya tiene un turno (aunque esté cancelado, porque
    la base impide repetir veterinario y hora) o si ya pasó.
    """
    if fecha.weekday() == 6:  # 6 = domingo
        return []
    
    ahora = ahora or timezone.now()
    apertura, cierre, duracion = _horario()
    zona = timezone.get_current_timezone()

    inicio = timezone.make_aware(datetime.combine(fecha, time(apertura)), zona)
    fin = timezone.make_aware(datetime.combine(fecha, time(cierre)), zona)

    ocupados = set(
        Turno.objects.filter(veterinario=veterinario, fecha_hora__gte=inicio, fecha_hora__lt=fin)
        .exclude(estado=Turno.Estado.CANCELADO)
        .values_list('fecha_hora', flat=True)
    )

    libres = []
    bloque = inicio
    while bloque + timedelta(minutes=duracion) <= fin:
        if bloque >= ahora and bloque not in ocupados:
            libres.append(bloque)
        bloque += timedelta(minutes=duracion)
    return libres


def reservar_turno(*, mascota, veterinario, fecha_hora, motivo, creado_por=None):
    """Reserva un turno validando el horario de atención y que el bloque esté libre."""
    apertura, cierre, duracion = _horario()
    local = _hora_local(fecha_hora)
    if local.weekday() == 6:  # 6 = domingo
        raise ValidationError('La veterinaria no atiende los domingos.')

    inicio_min = local.hour * 60 + local.minute
    if inicio_min < apertura * 60 or inicio_min + duracion > cierre * 60:
        raise ValidationError(
            f'Los turnos se dan entre las {apertura}:00 y las {cierre}:00 horas.'
        )

    turno = Turno(
        mascota=mascota, veterinario=veterinario, fecha_hora=fecha_hora,
        motivo=motivo, creado_por=creado_por,
    )
    try:
        turno.full_clean()  # grilla, hora no pasada, mascota activa y bloque único
    except ValidationError as error:
        # La base impide repetir veterinario y hora: mostramos un mensaje claro.
        codigos = [e.code for lista in getattr(error, 'error_dict', {}).values() for e in lista]
        if 'unique_together' in codigos:
            raise ValidationError('Ese horario ya está ocupado. Elegí otro.')
        raise
    try:
        with transaction.atomic():
            turno.save()
    except IntegrityError:
        raise ValidationError('Ese horario acaba de ocuparse. Elegí otro.')
    return turno


def _es_responsable(usuario, mascota):
    """Un usuario es responsable de la mascota si su persona física figura entre sus dueños."""
    return mascota.mascota_duenios.filter(duenio__personafisica__user=usuario).exists()


def cancelar_turno(turno, usuario=None, ahora=None):
    """Cancela un turno pendiente.

    - El personal (is_staff) cancela siempre.
    - El dueño solo cancela turnos de sus mascotas y hasta HORAS_CANCELACION_TURNO
      horas antes (24 por defecto).
    """
    ahora = ahora or timezone.now()

    if turno.estado != Turno.Estado.PENDIENTE:
        raise ValidationError('Solo se puede cancelar un turno pendiente.')

    if usuario is not None and not usuario.is_staff:
        if not _es_responsable(usuario, turno.mascota):
            raise PermissionDenied('Solo podés cancelar turnos de tus mascotas.')
        horas = getattr(settings, 'HORAS_CANCELACION_TURNO', 24)
        if ahora > turno.fecha_hora - timedelta(hours=horas):
            raise ValidationError(
                f'Solo se puede cancelar hasta {horas} horas antes del turno.'
            )
    turno.estado = Turno.Estado.CANCELADO
    turno.save(update_fields=['estado'])

def crear_turno_guardia(*, mascota, veterinario, motivo, creado_por):
    """Registra una atención de guardia: un turno que empieza ahora.

    No usa la grilla de bloques, pero respeta que no se atiende los domingos
    y atiende en un horario más amplio que los turnos comunes
    (HORA_APERTURA_GUARDIA y HORA_CIERRE_GUARDIA en settings.py).
    """
    ahora = timezone.now()
    local = timezone.localtime(ahora)

    if local.weekday() == 6:  # 6 = domingo
        raise ValidationError('La veterinaria no atiende los domingos, tampoco por guardia.')

    apertura = getattr(settings, 'HORA_APERTURA_GUARDIA', 8)
    cierre = getattr(settings, 'HORA_CIERRE_GUARDIA', 21)
    if not apertura <= local.hour < cierre:
        raise ValidationError(
            f'La guardia atiende de lunes a sábado entre las {apertura}:00 y las {cierre}:00 horas.'
        )

    turno = Turno(
        mascota=mascota, veterinario=veterinario, fecha_hora=ahora,
        motivo=motivo, creado_por=creado_por, es_guardia=True,
    )
    turno.full_clean()  # sigue validando, por ejemplo, que la mascota esté activa
    turno.save()
    return turno