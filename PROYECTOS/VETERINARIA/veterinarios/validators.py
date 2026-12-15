import re

from django.core.exceptions import ValidationError


def validar_matricula(valor):
    # Se valida después de pasar a mayúsculas: solo letras, números, guion, punto y barra.
    if valor and not re.fullmatch(r'[A-Z0-9][A-Z0-9 ./-]*', valor):
        raise ValidationError(
            'La matrícula solo puede tener letras, números, guiones, puntos y barras.'
        )