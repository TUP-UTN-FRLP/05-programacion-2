"""Servicios y reglas de negocio para la gestión de reservas."""

from datetime import datetime, time, timedelta

from django.core.exceptions import ValidationError

from reservas.models import ConfiguracionHorario, Reserva

HORAS_MINIMAS = 1
HORAS_MAXIMAS = 3
HORA_APERTURA = time(8, 0)
HORA_CIERRE = time(0, 0)


def _hora_a_minutos_desde_medianoche(hora, es_cierre=False):
    """Convierte time(HH, MM) a minutos desde las 00:00 del día."""
    if hora == time(0, 0) and es_cierre:
        return 24 * 60
    return hora.hour * 60 + hora.minute


def _minutos_a_datetime(fecha, minutos):
    """Convierte minutos desde las 00:00 de `fecha` en datetime."""
    base = datetime.combine(fecha, time(0, 0))
    return base + timedelta(minutes=minutos)


def obtener_bloques_horarios(fecha, config=None):
    """Devuelve lista de tuplas (inicio_dt, fin_dt) abiertas en `fecha`."""
    if config is None:
        config = ConfiguracionHorario.obtener_activa()

    inicio_min = _hora_a_minutos_desde_medianoche(
        config.hora_apertura, es_cierre=False
    )
    fin_min = _hora_a_minutos_desde_medianoche(
        config.hora_cierre, es_cierre=True
    )

    if fin_min <= inicio_min:
        raise ValidationError(
            "La hora de cierre debe ser posterior a la hora de apertura."
        )

    if config.abre_de_corrido:
        return [
            (
                _minutos_a_datetime(fecha, inicio_min),
                _minutos_a_datetime(fecha, fin_min),
            )
        ]

    if not config.cierre_mediodia or not config.apertura_tarde:
        raise ValidationError(
            "Si el complejo corta al mediodía, indicá cierre del mediodía "
            "y reapertura de la tarde."
        )

    corte_min = _hora_a_minutos_desde_medianoche(
        config.cierre_mediodia, es_cierre=False
    )
    tarde_min = _hora_a_minutos_desde_medianoche(
        config.apertura_tarde, es_cierre=False
    )

    if corte_min <= inicio_min:
        raise ValidationError(
            "El cierre del mediodía debe ser posterior a la apertura."
        )
    if tarde_min <= corte_min:
        raise ValidationError(
            "La reapertura de la tarde debe ser posterior al cierre del "
            "mediodía."
        )
    if fin_min <= tarde_min:
        raise ValidationError(
            "La hora de cierre debe ser posterior a la reapertura de la tarde."
        )

    return [
        (
            _minutos_a_datetime(fecha, inicio_min),
            _minutos_a_datetime(fecha, corte_min),
        ),
        (
            _minutos_a_datetime(fecha, tarde_min),
            _minutos_a_datetime(fecha, fin_min),
        ),
    ]


def obtener_horas_en_punto_disponibles(
    fecha, cancha=None, horas=HORAS_MINIMAS, excluir_reserva=None, config=None
):
    """Devuelve objetos `time(H, 0)` en punto válidos para iniciar reserva."""
    if fecha is None:
        return []

    if config is None:
        config = ConfiguracionHorario.obtener_activa()

    duracion = (
        horas
        if isinstance(horas, int)
        and not isinstance(horas, bool)
        and HORAS_MINIMAS <= horas <= HORAS_MAXIMAS
        else HORAS_MINIMAS
    )

    bloques = obtener_bloques_horarios(fecha, config=config)
    candidatos = []

    for inicio_bloque, fin_bloque in bloques:
        actual = inicio_bloque
        while actual + timedelta(hours=duracion) <= fin_bloque:
            if actual.minute == 0 and actual.second == 0:
                candidatos.append(actual.time())
            actual += timedelta(hours=1)

    if cancha is None:
        return candidatos

    reservas_existentes = Reserva.objects.filter(cancha=cancha, fecha=fecha)
    if excluir_reserva is not None and excluir_reserva.pk is not None:
        reservas_existentes = reservas_existentes.exclude(
            pk=excluir_reserva.pk
        )

    rangos_ocupados = [
        calcular_rango_horario(res.fecha, res.hora_inicio, res.horas)
        for res in reservas_existentes
    ]

    libres = []
    for hora_cand in candidatos:
        ini_cand, fin_cand = calcular_rango_horario(
            fecha, hora_cand, duracion
        )
        choca = any(
            hay_solapamiento_horario(ini_cand, fin_cand, ini_res, fin_res)
            for ini_res, fin_res in rangos_ocupados
        )
        if not choca:
            libres.append(hora_cand)

    return libres


def validar_hora_en_punto(hora_inicio):
    """Exige que las reservas comiencen en hora en punto (minutos == 0)."""
    if hora_inicio is None:
        return
    if hora_inicio.minute != 0 or hora_inicio.second != 0:
        raise ValidationError(
            "Las reservas deben iniciar en horarios en punto (ej: 09:00, "
            "10:00, 18:00)."
        )


def validar_horario_servicio(fecha, hora_inicio, horas, config=None):
    """Valida que el rango [inicio, fin) caiga dentro de un bloque abierto."""
    validar_hora_en_punto(hora_inicio)
    inicio_dt, fin_dt = calcular_rango_horario(fecha, hora_inicio, horas)
    bloques = obtener_bloques_horarios(fecha, config=config)

    dentro_de_bloque = any(
        inicio_dt >= inicio_bloque and fin_dt <= fin_bloque
        for inicio_bloque, fin_bloque in bloques
    )
    if not dentro_de_bloque:
        raise ValidationError(
            "El horario o la duración elegida queda fuera del horario de "
            "atención configurado para el complejo."
        )


def validar_duracion_horas(horas):
    """Valida que la duración sea un entero entre 1 y 3 horas."""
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
    """Devuelve (inicio_dt, fin_dt) a partir de fecha, hora y horas."""
    inicio_dt = datetime.combine(fecha, hora_inicio)
    fin_dt = inicio_dt + timedelta(hours=horas)
    return inicio_dt, fin_dt


def hay_solapamiento_horario(inicio_a, fin_a, inicio_b, fin_b):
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
    """Valida que no existan reservas superpuestas en cancha y fecha."""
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
            pk=excluir_reserva.pk
        )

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


def construir_grilla_diaria(fecha, canchas=None, config=None):
    """Construye filas, horas y reservas del día para grilla admin o pública"""
    if config is None:
        config = ConfiguracionHorario.obtener_activa()

    if canchas is None:
        from canchas.models import Cancha

        canchas = Cancha.objects.select_related(
            "canchabasquet", "canchafutbol"
        ).filter(estado=True)

    reservas_del_dia = list(
        Reserva.objects.filter(fecha=fecha, cancha__estado=True)
        .select_related("cliente", "cancha")
        .order_by("hora_inicio", "id")
    )

    bloques = obtener_bloques_horarios(fecha, config=config)
    horas_en_punto = []
    for inicio_b, fin_b in bloques:
        actual = inicio_b
        while actual < fin_b:
            if actual.minute == 0 and actual.second == 0:
                horas_en_punto.append(actual.time())
            actual += timedelta(hours=1)

    matriz_reservas = {}
    for res in reservas_del_dia:
        h_inicio = res.hora_inicio
        for i in range(res.horas):
            h_actual = (
                datetime.combine(fecha, h_inicio) + timedelta(hours=i)
            ).time()
            matriz_reservas[(res.cancha_id, h_actual)] = {
                "reserva": res,
                "es_inicio": (i == 0),
                "duracion": res.horas,
            }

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

    return {
        "canchas": canchas,
        "reservas_del_dia": reservas_del_dia,
        "filas_grilla": filas_grilla,
    }


def obtener_duraciones_disponibles(fecha, cancha, hora_inicio,
                                   excluir_reserva=None, config=None):
    """Devuelve lista de duraciones (1..3) válidas desde `hora_inicio`
                    sin chocar ni pasarse."""
    if fecha is None or cancha is None or hora_inicio is None:
        return [HORAS_MINIMAS, 2, HORAS_MAXIMAS]

    if config is None:
        config = ConfiguracionHorario.obtener_activa()

    bloques = obtener_bloques_horarios(fecha, config=config)
    inicio_dt = datetime.combine(fecha, hora_inicio)

    # Buscamos el bloque horario en el que cae inicio_dt
    fin_bloque_actual = None
    for inicio_b, fin_b in bloques:
        if inicio_b <= inicio_dt < fin_b:
            fin_bloque_actual = fin_b
            break

    if fin_bloque_actual is None:
        return []

    reservas_existentes = Reserva.objects.filter(cancha=cancha, fecha=fecha)
    if excluir_reserva is not None and excluir_reserva.pk is not None:
        reservas_existentes = reservas_existentes.exclude(
            pk=excluir_reserva.pk)

    rangos_ocupados = [
        calcular_rango_horario(res.fecha, res.hora_inicio, res.horas)
        for res in reservas_existentes
    ]

    duraciones_validas = []
    for dur in range(HORAS_MINIMAS, HORAS_MAXIMAS + 1):
        fin_cand = inicio_dt + timedelta(hours=dur)
        if fin_cand > fin_bloque_actual:
            break
        choca = any(
            hay_solapamiento_horario(inicio_dt, fin_cand, ini_res, fin_res)
            for ini_res, fin_res in rangos_ocupados
        )
        if choca:
            break
        duraciones_validas.append(dur)

    return duraciones_validas
