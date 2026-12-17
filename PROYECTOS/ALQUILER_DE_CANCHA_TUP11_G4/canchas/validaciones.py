import re
from decimal import Decimal
from django.core.exceptions import ValidationError

# Permite letras (con acentos y ñ), números, espacios y guiones.
PATRON_NOMBRE_CANCHA = r"^[^\W_]+(?:(?:\s*-\s*|\s+)[^\W_]+)*$"


def validar_nombre_cancha(valor):
    if not isinstance(valor, str):
        raise ValidationError(
            "El nombre de la cancha debe ser una cadena de texto.")

    limpio = " ".join(valor.split())
    if len(limpio) < 3:
        raise ValidationError(
            "El nombre de la cancha debe tener al menos 3 caracteres.")

    if not re.fullmatch(PATRON_NOMBRE_CANCHA, limpio):
        raise ValidationError(
            "El nombre de la cancha solo puede contener letras, números, "
            "espacios y guiones."
        )


def validar_precio_hora(valor):
    if valor is None or valor <= Decimal("0"):
        raise ValidationError("El precio por hora debe ser mayor a 0.")


def validar_cantidad_jugadores_futbol(valor):
    if not isinstance(valor, int) or isinstance(valor, bool):
        raise ValidationError(
            "La cantidad de jugadores debe ser un número entero.")

    if valor < 10 or valor > 22 or valor % 2 != 0:
        raise ValidationError(
            "La cantidad de jugadores en fútbol debe ser un número par "
            "entre 10 y 22 (ej: 10, 14, 18, 22)."
        )
