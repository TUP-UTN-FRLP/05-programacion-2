"""Validadores de campo compartidos por las apps del proyecto.

Las validaciones viven en el modelo (no solo en el formulario), así se
aplican también desde el admin, los tests y el comando cargar_demo.
"""
import re

from django.core.exceptions import ValidationError


def validar_dni(valor):
    """El DNI tiene 7 u 8 dígitos, sin puntos."""
    if not re.fullmatch(r'\d{7,8}', valor or ''):
        raise ValidationError('El DNI debe tener 7 u 8 dígitos, sin puntos.')


def validar_telefono(valor):
    """Teléfono de 8 a 15 dígitos. Se permiten espacios, guiones y un + inicial."""
    limpio = re.sub(r'[\s-]', '', valor or '')
    if not re.fullmatch(r'\+?\d{8,15}', limpio):
        raise ValidationError(
            'Ingresá un teléfono válido: de 8 a 15 dígitos (ej: 221 555-1234).'
        )


def validar_nombre(valor):
    """Nombres de personas: solo letras, espacios, apóstrofos y guiones."""
    texto = (valor or '').strip()
    if len(texto) < 2:
        raise ValidationError('El nombre debe tener al menos 2 letras.')
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' -]+", texto):
        raise ValidationError('El nombre solo puede contener letras y espacios.')
