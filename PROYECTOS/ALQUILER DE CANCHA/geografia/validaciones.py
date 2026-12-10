import re
from django.apps import apps
from django.core.exceptions import ValidationError

def validar_codigo_postal(value):
    """
    Valida que el código postal tenga un formato válido.
    El formato esperado es una cadena de 4 a 10 dígitos, opcionalmente con un guion y más dígitos.
    Ejemplos válidos: "1234", "12345", "1234-5678"
    """
    if not re.match(r'^\d{4,10}(-\d+)?$', value):
        raise ValidationError(
            f'El código postal debe ser de 4 a 10 dígitos, opcionalmente con un guion.'
        )


def validar_extension_nombre(value):
    """
    Valida que el nombre NO este vacio y tenga una extensión máxima de 100 caracteres.
    """
    if not value.strip():
        raise ValidationError(f'El nombre para {model_class.__name__} no puede estar vacío, '
                                f'o contener solo espacios en blanco.')
    if len(value) > 100:
        raise ValidationError(f'El nombre para {model_class.__name__} no debe exceder los 100 caracteres.')


def validar_extension_texto(value):
    """
    Valida que el texto NO este vacio y tenga una extensión máxima de 200 caracteres.
    """
    if not value.strip():
        raise ValidationError(f'El texto no puede estar vacío, '
                                f'o contener solo espacios en blanco.')
    if len(value) > 200:
        raise ValidationError(f'El texto no debe exceder los 200 caracteres.')

def validar_nombre_no_se_repite(value, model_class):
    """
    Valida que el nombre no se repita en la base de datos para la clase específica, sobre la cual se aplica.
    """
    if isinstance(model_class, str):
        model_class = apps.get_model('geografia', model_class)
    
    if model_class.objects.filter(nombre__iexact=value).exists():
        raise ValidationError(f'El nombre "{value}" ya existe en la base de datos para {model_class}.')