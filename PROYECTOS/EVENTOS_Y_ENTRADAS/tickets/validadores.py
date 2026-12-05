from django.core.exceptions import ValidationError


def validar_coherencia_uso(usado, fecha_uso):
    if usado and fecha_uso is None:
        raise ValidationError(
            'Una entrada usada debe tener fecha de uso.',
            code='fecha_uso_faltante',
        )
    if not usado and fecha_uso is not None:
        raise ValidationError(
            'Una entrada sin usar no puede tener fecha de uso.',
            code='fecha_uso_sobrante',
        )
