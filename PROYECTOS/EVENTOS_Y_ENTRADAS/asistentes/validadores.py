from django.core.validators import RegexValidator


validador_nombre = RegexValidator(
    regex=r'^[^\W\d_]+(?:[ \'\-][^\W\d_]+)*$',
    message='Este campo solo admite letras y espacios.',
    code='nombre_invalido'
)

validador_dni = RegexValidator(
    regex=r'^\d{7,8}$',
    message='El DNI debe contener únicamente entre 7 y 8 dígitos numéricos sin puntos.',
    code='dni_invalido'
)
