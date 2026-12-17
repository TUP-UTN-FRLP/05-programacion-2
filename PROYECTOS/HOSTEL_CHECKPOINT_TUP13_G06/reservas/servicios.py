"""Reglas de negocio de las reservas (RN-02, RN-03, RN-04).

Cada regla es una función que lanza ValidationError con un mensaje útil.
Las vistas solo llaman a crear_reserva y muestran el mensaje.
"""
from django.core.exceptions import ValidationError

from .models import Reserva


def validar_capacidad(habitacion, personas):
    """RN-03: la cantidad de personas no puede superar las camas de la habitación."""
    if personas > habitacion.camas:
        raise ValidationError(
            f"La habitación {habitacion.numero} tiene {habitacion.camas} "
            f"{'cama' if habitacion.camas == 1 else 'camas'}: no puede alojar a {personas} personas."
        )


def validar_disponibilidad(habitacion, ingreso, egreso):
    """RN-02: no puede haber otra reserva confirmada de la habitación que se cruce.

    Los intervalos son semiabiertos: se puede ingresar el día en que otra reserva egresa.
    """
    otra = (
        Reserva.objects.filter(
            habitacion=habitacion,
            estado=Reserva.CONFIRMADA,
            ingreso__lt=egreso,
            egreso__gt=ingreso,
        )
        .first()
    )
    if otra:
        raise ValidationError(
            f"La habitación {habitacion.numero} ya está reservada del "
            f"{otra.ingreso:%d/%m/%Y} al {otra.egreso:%d/%m/%Y}. "
            "Probá con otras fechas o con otra habitación."
        )


def calcular_total(reserva):
    """RN-04: total = noches x precio por noche de la habitación."""
    return reserva.habitacion.precio_noche * reserva.noches


def crear_reserva(huesped, habitacion, ingreso, egreso, personas):
    """Crea una reserva confirmada si cumple las reglas RN-01 a RN-04."""
    reserva = Reserva(
        huesped=huesped, habitacion=habitacion,
        ingreso=ingreso, egreso=egreso, personas=personas,
    )
    reserva.full_clean(exclude=["total"])                # 1. validaciones del modelo
    validar_capacidad(habitacion, personas)              # 2. RN-03
    validar_disponibilidad(habitacion, ingreso, egreso)  # 3. RN-02
    reserva.total = calcular_total(reserva)              # 4. RN-04
    reserva.full_clean()                                 # 5. defensa en profundidad (incluye total)
    reserva.save()                                       # 6. recién acá se guarda
    return reserva
