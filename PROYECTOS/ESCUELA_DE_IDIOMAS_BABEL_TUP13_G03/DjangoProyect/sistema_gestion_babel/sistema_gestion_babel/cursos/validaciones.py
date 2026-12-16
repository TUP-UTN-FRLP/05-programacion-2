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
    if not __PATRON_DNI.match(valor):
        raise ValidationError("El DNI no es válido (7 u 8 dígitos).")
    return valor.strip()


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

    # Solo dígitos, espacios, guiones y un '+' opcional al inicio
    if not __PATRON_TELEFONO.match(limpio):
        raise ValidationError(
            "El teléfono no es válido. Solo dígitos, espacios, guiones "
            "y un '+' opcional al inicio (7 a 20 caracteres)."
        )

    # Chequeo de cantidad real de dígitos (ignorando espacios/guiones/+)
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

    # EmailValidator de Django levanta ValidationError si no cumple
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


def validar_nombre_curso(valor):
    valor = (valor or "").strip()
    if len(valor) < 3:
        raise ValidationError("El nombre del curso debe tener al menos 3 caracteres.") # noqa
    if len(valor) > 150:
        raise ValidationError("El nombre del curso no puede superar los 150 caracteres.") # noqa
    if not re.match(r"^[\w\s\-áéíóúÁÉÍÓÚñÑ.,()]+$", valor):
        raise ValidationError("El nombre del curso contiene caracteres inválidos.") # noqa
    return valor.title()


def validar_idioma(valor):
    valor = (valor or "").strip()
    if len(valor) < 3:
        raise ValidationError("El idioma debe tener al menos 3 caracteres.")
    if len(valor) > 150:
        raise ValidationError("El idioma no puede superar los 150 caracteres.")
    if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñ\s]+$", valor):
        raise ValidationError("El idioma solo puede contener letras y espacios.") # noqa
    return valor.title()


def validar_nivel(valor):
    valor = (valor or "").strip()
    if len(valor) < 2:
        raise ValidationError("El nivel debe tener al menos 2 caracteres.")
    if len(valor) > 50:
        raise ValidationError("El nivel no puede superar los 50 caracteres.")
    if not re.match(r"^[A-Za-zÁÉÍÓÚáéíóúÑñ0-9\s\-]+$", valor):
        raise ValidationError("El nivel contiene caracteres inválidos.")
    return valor.title()


def validar_legajo(valor):
    valor = (valor or "").strip().upper()
    if not re.match(r"^[A-Z0-9]{4,8}$", valor):
        raise ValidationError("El legajo debe tener entre 4 y 8 caracteres alfanuméricos.") # noqa
    return valor


def validar_horario(horario):
    horario = horario.strip()
    if not horario:
        raise ValidationError("El horario es obligatorio.")

    # Acepta "HH:MM" o "HH:MM-HH:MM"
    patron = r'^([01]\d|2[0-3]):([0-5]\d)(?:\s*-\s*([01]\d|2[0-3]):([0-5]\d))?$' # noqa
    m = re.match(patron, horario)
    if not m:
        raise ValidationError(
            "Formato inválido. Usá HH:MM o HH:MM-HH:MM (ej: 14:00 o 14:00-16:00)." # noqa
        )

    # Si hay rango, la hora de fin tiene que ser posterior
    if m.group(3):
        inicio = int(m.group(1)) * 60 + int(m.group(2))
        fin = int(m.group(3)) * 60 + int(m.group(4))
        if fin <= inicio:
            raise ValidationError("La hora de fin debe ser posterior a la de inicio.") # noqa

    return horario
