"""Validadores de campo de la app oficina."""

import re
import unicodedata

from django.core.exceptions import ValidationError


def validar_dni(valor):
    """El DNI tiene 7 u 8 dígitos, sin puntos ni letras."""
    if not re.fullmatch(r"\d{7,8}", valor or ""):
        raise ValidationError("El DNI tiene que tener 7 u 8 números, sin puntos.")


def validar_monto_positivo(valor):
    """Un gasto no puede ser de cero ni negativo."""
    if valor is not None and valor <= 0:
        raise ValidationError("El monto tiene que ser mayor que 0.")


def normalizar_texto(texto):
    """Para comparar nombres: sin acentos, sin mayúsculas y con un solo espacio entre palabras."""
    descompuesto = unicodedata.normalize("NFD", texto or "")
    sin_acentos = "".join(letra for letra in descompuesto if unicodedata.category(letra) != "Mn")
    return " ".join(sin_acentos.casefold().split())
