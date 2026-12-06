from django.core.exceptions import ValidationError


def validar_dni(valor):
    if not valor.isdigit():
        raise ValidationError("El DNI solo puede tener numeros.")
    if not 7 <= len(valor) <= 8:
        raise ValidationError("El DNI debe tener 7 u 8 digitos.")