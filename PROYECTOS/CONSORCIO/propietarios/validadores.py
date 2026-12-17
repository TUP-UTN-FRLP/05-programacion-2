import re

from django.core.exceptions import ValidationError


def error_dni(valor):
    """Devuelve el motivo del error o None si el DNI es válido."""
    if not valor:
        return 'El DNI es obligatorio.'
    if not re.fullmatch(r'\d{7,8}', valor):
        return 'El DNI debe tener 7 u 8 dígitos, sin puntos.'
    return None


def validar_dni(valor):
    motivo = error_dni(valor)
    if motivo:
        raise ValidationError(motivo)