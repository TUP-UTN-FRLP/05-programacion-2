"""
Validadores personalizados para la aplicación base.

Cumple con la Regla 3 de Cátedra (Backend-First y separación en validadores.py).
"""

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

# Validador de CUIT empresarial argentino (Formato XX-XXXXXXXX-X)
validador_cuit_empresa = RegexValidator(
    regex=r'^\d{2}-\d{8}-\d{1}$',
    message='El CUIT debe respetar el formato XX-XXXXXXXX-X (por ejemplo: 30-71234567-9).',
    code='cuit_invalido'
)

# Validador de teléfono institucional
validador_telefono_institucional = RegexValidator(
    regex=r'^\+?[\d\s\-()]{8,20}$',
    message='Ingrese un teléfono válido de entre 8 y 20 caracteres numéricos.',
    code='telefono_invalido'
)


def validar_horario_apertura_cierre(hora_apertura, hora_cierre):
    """Verifica que el horario de cierre sea estrictamente posterior al de apertura."""
    if hora_apertura and hora_cierre and hora_cierre <= hora_apertura:
        raise ValidationError(
            'El horario de cierre institucional debe ser posterior al horario de apertura.'
        )
