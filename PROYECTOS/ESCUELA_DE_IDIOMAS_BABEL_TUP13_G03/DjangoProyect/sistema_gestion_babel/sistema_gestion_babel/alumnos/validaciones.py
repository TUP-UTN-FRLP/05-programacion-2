import re
from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator as _DjangoEmailValidator

__PATRON_NOMBRE = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$", re.UNICODE)
__PATRON_DNI = re.compile(r"^[0-9]{7,8}$")
__PATRON_NUMERO_CUENTA = re.compile(r"^[0-9]{14}$")
__PATRON_CUIT = re.compile(r"^[0-9]{11}$")
__VALIDADOR_EMAIL_DJANGO = _DjangoEmailValidator(
    message="El email no es válido."
)
__PATRON_TELEFONO = re.compile(r"^\+?[0-9][0-9\s\-]{5,18}[0-9]$")


def validar_dni(valor):
    if not isinstance(valor, str):
        raise ValidationError("El DNI tiene que ser un DNI válido.")
    limpio = valor.strip()
    if not __PATRON_DNI.match(limpio):
        raise ValidationError("El DNI no es válido (7 u 8 dígitos).")
    return limpio


def validar_edad(valor):
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ValidationError("La edad debe ser un número entero.")
    if valor not in range(18, 121):
        raise ValidationError("La edad debe estar entre 18 y 120.")


def validar_telefono(valor):
    if not isinstance(valor, str):
        raise ValidationError("El teléfono debe ser una cadena de texto.")

    limpio = valor.strip()

    if not limpio:
        raise ValidationError("El teléfono no puede estar vacío.")

    if not __PATRON_TELEFONO.match(limpio):
        raise ValidationError(
            "El teléfono no es válido. Solo dígitos, espacios, guiones "
            "y un '+' opcional al inicio (7 a 20 caracteres)."
        )

    solo_digitos = re.sub(r"\D", "", limpio)
    if not (6 <= len(solo_digitos) <= 15):
        raise ValidationError("El teléfono debe tener entre 6 y 15 dígitos.")

    return limpio


def validar_email(valor):
    if not isinstance(valor, str):
        raise ValidationError("El email debe ser una cadena de texto.")

    limpio = valor.strip()

    if not limpio:
        raise ValidationError("El email no puede estar vacío.")

    __VALIDADOR_EMAIL_DJANGO(limpio)
    return limpio


def validar_nombre(valor):
    if not isinstance(valor, str):
        raise ValidationError("El nombre solo puede tener letras.")
    limpio = re.sub(r"\s+", " ", valor.strip())
    if not limpio:
        raise ValidationError("El nombre no puede estar vacío.")
    if not __PATRON_NOMBRE.match(limpio):
        raise ValidationError("El nombre no es válido.")
    return limpio.title()


def validar_apellido(valor):
    if not isinstance(valor, str):
        raise ValidationError("El apellido solo puede tener letras.")
    limpio = re.sub(r"\s+", " ", valor.strip())
    if not limpio:
        raise ValidationError("El apellido no puede estar vacío.")
    if not __PATRON_NOMBRE.match(limpio):
        raise ValidationError("El apellido no es válido.")
    return limpio.title()


def validar_email_normalizado(valor):
    """Versión que además normaliza (minúsculas, sin espacios).
    Usar desde clean() y reasignar con setattr()."""
    validar_email(valor)
    return valor.strip().lower()
