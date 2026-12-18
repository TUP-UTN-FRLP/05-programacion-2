"""Validadores de campo de la app huespedes."""

import re
import unicodedata

from django.core.exceptions import ValidationError


def validar_documento(valor):
    """RV-01: entre 6 y 15 letras o números, sin espacios ni símbolos."""
    if not re.fullmatch(r"[A-Za-z0-9]{6,15}", valor):
        raise ValidationError(
            "El documento tiene que tener entre 6 y 15 letras o números, sin espacios ni símbolos."
        )


def limpiar_documento(valor):
    """El documento como se guarda: sin puntos, espacios ni guiones y en mayúsculas."""
    return re.sub(r"[\s.\-]", "", valor or "").upper()


def para_comparar(texto):
    """El texto en minúsculas, sin acentos ni espacios de más: "  PÉREZ " -> "perez"."""
    separado = unicodedata.normalize("NFD", texto or "")  # "é" queda como "e" + el acento aparte
    sin_acentos = "".join(letra for letra in separado if not unicodedata.combining(letra))
    return " ".join(sin_acentos.lower().split())


def normalizar_telefono(valor):
    """Deja el teléfono como lo necesita WhatsApp: "+", código de país y número.

    Acepta cómo lo escribe la gente en Argentina (con 0, con 15, con guiones). Si es de
    otro país, tiene que empezar con "+". Lanza ValidationError si no se entiende.
    """
    texto = (valor or "").strip()
    digitos = re.sub(r"\D", "", texto)
    if texto.startswith("+") or digitos.startswith("00"):
        digitos = digitos.removeprefix("00")
        if not digitos.startswith("54") and 8 <= len(digitos) <= 15:
            return f"+{digitos}"
    digitos = digitos.removeprefix("0")
    if digitos.startswith("54") and len(digitos) >= 12:
        digitos = digitos[2:].removeprefix("9").removeprefix("0")
    if len(digitos) == 12:  # código de área + 15 + número
        for largo in (2, 3, 4):
            if digitos[largo:largo + 2] == "15":
                digitos = digitos[:largo] + digitos[largo + 2:]
                break
    if len(digitos) != 10:
        raise ValidationError(
            "Escribí el número con código de área, por ejemplo 294 412 3456. "
            "Si es de otro país, empezá con + y el código."
        )
    return f"+549{digitos}"


def telefono_legible(telefono):
    """El teléfono guardado, con espacios para leerlo."""
    if telefono.startswith("+549") and len(telefono) == 14:
        local = telefono[4:]
        area = 2 if local.startswith("11") else 3
        return f"+54 9 {local[:area]} {local[area:-4]}-{local[-4:]}"
    return telefono
