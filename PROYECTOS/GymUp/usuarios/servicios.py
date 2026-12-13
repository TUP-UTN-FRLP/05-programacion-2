"""
Capa de servicios de GymUp.

Acá están las reglas de negocio, separadas de las vistas: la vista recibe
el pedido, llama a estas funciones y muestra el resultado. Si una regla
no se cumple, se lanza ValidationError con un mensaje para el usuario.
"""
from django.core.exceptions import ValidationError

from .models import Cuota


def generar_cuota(cuota):
    """
    Guarda una cuota nueva aplicando las reglas de negocio:

    - Regla 1: no se generan cuotas para un socio dado de baja.
    - Regla 2: un socio no puede tener dos cuotas del mismo período.
    """
    socio = cuota.socio
    if not socio.activo:
        raise ValidationError(
            f"No se pueden generar cuotas para {socio.nombre} {socio.apellido} porque está dado de baja."
        )
    if Cuota.objects.filter(socio=socio, periodo=cuota.periodo).exists():
        raise ValidationError(
            f"{socio.nombre} {socio.apellido} ya tiene la cuota del período {cuota.periodo}."
        )
    cuota.full_clean()
    cuota.save()
    return cuota


def registrar_pago(cuota):
    """
    Registra el pago de una cuota con la fecha de hoy.

    - Regla 3: una cuota que ya está pagada no se vuelve a cobrar.
    """
    if cuota.pagada:
        raise ValidationError(f"La cuota '{cuota.periodo}' ya figuraba como pagada.")
    cuota.registrar_pago()
    return cuota
