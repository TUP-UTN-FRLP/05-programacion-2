from django.core.exceptions import ValidationError
import re

# Permite letras (incluyendo acentos y ñ), espacios, guiones y apóstrofes.
# No permite números, guiones bajos ni símbolos especiales.
PATRON_NOMBRE = r"^[^\W\d_]+(?:[ '-][^\W\d_]+)*$"
PATRON_TELEFONO = r"^\+?[\d\s\-]+$"


def validar_nombre(valor):
    if not isinstance(valor, str):
        raise ValidationError("El nombre debe ser una cadena de texto.")

    limpio = " ".join(valor.split())
    if len(limpio) < 3:
        raise ValidationError("El nombre debe tener al menos 3 caracteres.")

    if not re.fullmatch(PATRON_NOMBRE, limpio):
        raise ValidationError(
            "El nombre contiene caracteres inválidos."
        )


def validar_telefono(valor):
    if not isinstance(valor, str):
        raise ValidationError("El teléfono debe ser una cadena de texto.")

    limpio = valor.strip()
    if not limpio:
        raise ValidationError("El teléfono no puede estar vacío.")

    if not re.fullmatch(PATRON_TELEFONO, limpio):
        raise ValidationError("El teléfono contiene caracteres inválidos.")

    digitos = re.sub(r"\D", "", limpio)
    if len(digitos) < 8 or len(digitos) > 15:
        raise ValidationError("El teléfono debe contener entre 8 y 15 números")


def validar_dni(valor):
    if not isinstance(valor, str):
        raise ValidationError("El DNI debe ser una cadena de texto.")

    dni_limpio = valor.strip()
    if not dni_limpio.isdigit():
        raise ValidationError("El DNI debe contener únicamente números.")

    if not (7 <= len(dni_limpio) <= 8):
        raise ValidationError("El DNI debe tener 7 u 8 dígitos.")
