import re
from datetime import date, datetime
from decimal import Decimal
from django.core.validators import ValidationError

#PATTERN PARA VALIDAR NOMBRES Y APELLIDOS (SOLO LETRAS, ESPACIOS, APOSTROFES Y GUIONES)
_PATRON_NOMBRE = re.compile(r"^[^\d\W\d_]+(?:[ '\-][^\d\W\d_]+)*$", re.UNICODE)

#VALIDACIONES PARA SOCIOS
def validar_nombre(valor):
    """
    Normaliza un nombre o apellido quitando espacios y aplicando title()
    """
    if not isinstance(valor, str):
        raise ValidationError("El valor debe ser una cadena de texto")
    limpio = re.sub(r"\s+", " ", valor).strip()
    if not limpio:
        raise ValidationError("El nombre no puede estar vacío")
    if not _PATRON_NOMBRE.match(limpio):
        raise ValidationError(f"Nombre con caracteres no permitidos: {valor!r}")
    return limpio.title()

def validar_dni(valor):
    """
    Validación del dni para segurar tipo STR con 7 u 8 caracteres y se devuelve tal cual
    """
    if not isinstance(valor, str):
        raise ValidationError("El valor debe ser cadena de texto")
    if not re.fullmatch(r"[0-9]{7,8}", valor):
        raise ValidationError(f"DNI invalido: {valor!r} (Se esperan 7 u 8 digitos)")
    return valor

#VALIDACIONES PARA CUOTAS
def validar_monto(valor):
    """
    Validacion de un monto numerico y mayor a cero estricatamente
    """
    if not _es_numero(valor):
        raise ValidationError("El valor debe ser un numero")
    if valor <= 0:
        raise ValidationError(f"El monto {valor!r} debe ser mayor a cero")
    return valor

def validar_periodo(valor):
    """
    Validación del período con formato MM/AAAA (mes de 01 a 12), por ejemplo 12/2026
    """
    if not isinstance(valor, str) or not re.fullmatch(r"(0[1-9]|1[0-2])/[0-9]{4}", valor):
        raise ValidationError(f"Período inválido: {valor!r} (formato MM/AAAA, por ejemplo 12/2026)")
    return valor

#VALIDACIONES GENERALES
def _es_numero(valor):
    """
    Verificacion que se ingrese numero, descartando la subclase bool
    """
    return isinstance(valor, (int, float, Decimal)) and not isinstance(valor, bool)

def validar_fecha(valor):
    """
    Validación de la fecha para asegurar que sea un date, descartando subclase datetime y que no sea futura
    """
    if not isinstance(valor, date) or isinstance(valor, datetime):
        raise ValidationError("El valor debe ser un tipo fecha(date)")
    if not valor <= date.today():
        raise ValidationError(f"La fecha {valor!r} no puede ser futura")
    return valor