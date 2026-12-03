"""
Validadores personalizados para la aplicación espacios.

Valida códigos internos de sala, capacidades y tarifas de acuerdo con
las normas de cátedra Backend-First.
"""

from decimal import Decimal
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

# Validador para código de espacio (Ej: SALA-A01, OFI-B02, BOX-C10)
validador_codigo_espacio = RegexValidator(
    regex=r'^(SALA|OFI|BOX|AUD)-[A-Z]\d{2}$',
    message='El código del espacio debe seguir el formato SALA-X00, OFI-X00, BOX-X00 o AUD-X00.',
    code='codigo_espacio_invalido'
)


def validar_capacidad_segun_tipo(tipo_espacio, capacidad_personas):
    """Verifica que la capacidad máxima sea coherente con la categoría del espacio."""
    if capacidad_personas is None:
        return
    if capacidad_personas < 1:
        raise ValidationError('La capacidad del espacio debe ser de al menos 1 persona.')
    if tipo_espacio == 'PUESTO_FLEX' and capacidad_personas > 4:
        raise ValidationError(
            'Un Puesto Individual / Isla Flex no puede superar las 4 personas de capacidad.'
        )
    if tipo_espacio == 'AUDITORIO' and capacidad_personas < 10:
        raise ValidationError(
            'Un Auditorio de Eventos debe poseer una capacidad mínima de 10 personas.'
        )


def validar_tarifa_positiva(tarifa_hora):
    """Verifica que el valor por hora sea mayor que cero."""
    if tarifa_hora is not None and tarifa_hora <= Decimal('0.00'):
        raise ValidationError('La tarifa por hora del espacio debe ser mayor que $0,00.')
