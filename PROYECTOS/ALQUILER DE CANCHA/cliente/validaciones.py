import re
from django.core.exceptions import ValidationError


def validar_texto_no_vacio(valor):
    """El texto no puede ser None, '' ni tener solo espacios."""
    if valor is None:
        raise ValidationError('Este campo es obligatorio y '
                              'no puede estar vacío.')
    if not re.search(r'\S', valor):
        raise ValidationError('Este campo no puede estar vacío '
                              'ni contener solo espacios.')


def validar_nombre(valor):
    """Nombre: obligatorio y de hasta 100 caracteres."""
    validar_texto_no_vacio(valor)
    if len(valor) > 100:
        raise ValidationError('El nombre no puede tener '
                              'más de 100 caracteres.')


def validar_dni(valor):
    """DNI: entre 7 y 8 dígitos del 0 al 9, sin puntos, espacios ni letras."""
    validar_texto_no_vacio(valor)
    if not re.fullmatch(r'[0-9]{7,8}', valor):
        raise ValidationError('El DNI debe tener 7 u 8 dígitos numéricos, '
                              'sin puntos ni espacios.')


def validar_telefono(valor):
    """Teléfono: entre 6 y 20 caracteres, solo números, espacios y + - ( ),
    con al menos 6 dígitos reales."""
    validar_texto_no_vacio(valor)
    texto = valor.strip()
    if not re.fullmatch(r'[0-9 +\-()]{6,20}', texto):
        raise ValidationError('El teléfono debe tener entre 6 y 20 caracteres '
                              'y solo puede contener números, '
                              'espacios y los símbolos + - ( ).')
    if len(re.findall(r'[0-9]', texto)) < 6:
        raise ValidationError('El teléfono debe tener al menos 6 dígitos.')


def validar_cliente(cliente):
    """Validación a nivel de modelo; se llama desde Cliente.clean().

    - nombre, apellido, teléfono y DNI son obligatorios (sin espacios vacíos)
    - normaliza los textos quitando espacios sobrantes al principio y al final
    Lanza ValidationError con un diccionario {campo: mensaje}.
    """
    errores = {}
    for campo in ('nombre', 'apellido', 'telefono', 'dni'):
        try:
            validar_texto_no_vacio(getattr(cliente, campo))
        except ValidationError as e:
            errores[campo] = e.messages
    if errores:
        raise ValidationError(errores)

    cliente.nombre = cliente.nombre.strip()
    cliente.apellido = cliente.apellido.strip()
    cliente.telefono = cliente.telefono.strip()
    cliente.dni = cliente.dni.strip()
