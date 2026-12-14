"""Validadores de campo de la app habitaciones."""

from django.core.exceptions import ValidationError


def validar_precio_positivo(valor):
    """El precio por noche tiene que ser mayor que 0 (no alcanza con 'desde 0,01')."""
    if valor <= 0:
        raise ValidationError("El precio por noche tiene que ser mayor que 0.")
