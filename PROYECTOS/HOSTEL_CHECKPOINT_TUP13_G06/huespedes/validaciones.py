"""Validadores de campo de la app huespedes."""

import re

from django.core.exceptions import ValidationError


def validar_documento(valor):
    """RV-01: entre 6 y 15 letras o números, sin espacios ni símbolos."""
    if not re.fullmatch(r"[A-Za-z0-9]{6,15}", valor):
        raise ValidationError(
            "El documento tiene que tener entre 6 y 15 letras o números, sin espacios ni símbolos."
        )
