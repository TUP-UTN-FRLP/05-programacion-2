"""Validadores de campo de la app habitaciones."""

from django.core.exceptions import ValidationError

FOTO_TAMANO_MAXIMO_MB = 3


def validar_precio_positivo(valor):
    """El precio por noche tiene que ser mayor que 0 (no alcanza con 'desde 0,01')."""
    if valor <= 0:
        raise ValidationError("El precio por noche tiene que ser mayor que 0.")


def validar_tamano_foto(archivo):
    """La foto de la habitación no puede pesar más de 3 MB (D-57)."""
    if archivo.size > FOTO_TAMANO_MAXIMO_MB * 1024 * 1024:
        raise ValidationError(
            f"La foto pesa más de {FOTO_TAMANO_MAXIMO_MB} MB. Subí una más liviana (JPG o PNG)."
        )
