"""
Validadores personalizados para la aplicación usuarios.

Separa las expresiones regulares y validaciones de credenciales administrativas
cumpliendo con los criterios Backend-First de la cátedra.
"""

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

# Validador para Documento Nacional de Identidad (7 u 8 dígitos numéricos)
validador_dni_argentino = RegexValidator(
    regex=r'^\d{7,8}$',
    message='El DNI debe contener únicamente entre 7 y 8 dígitos numéricos sin puntos.',
    code='dni_invalido'
)

# Validador para nombres y apellidos (solo letras, espacios y tildes)
validador_nombre_persona = RegexValidator(
    regex=r'^[A-Za-zÁÉÍÓÚáéíóúÑñÜü\s\'-]{2,80}$',
    message='Este campo solo admite letras y espacios (mínimo 2 caracteres).',
    code='nombre_invalido'
)

# Validador para teléfono de contacto del usuario
validador_telefono_usuario = RegexValidator(
    regex=r'^\+?[\d\s\-()]{8,20}$',
    message='El teléfono debe contener entre 8 y 20 dígitos o símbolos telefónicos válidos.',
    code='telefono_usuario_invalido'
)

# Validador para legajo administrativo de Staff (Ej: ADM-1001 o SUP-0001)
validador_legajo_staff = RegexValidator(
    regex=r'^(ADM|SUP)-\d{4}$',
    message='El legajo administrativo debe tener el formato ADM-XXXX o SUP-XXXX (4 dígitos).',
    code='legajo_invalido'
)

# Validador para código de seguridad de staff
validador_codigo_staff = RegexValidator(
    regex=r'^[A-Z0-9\-]{6,30}$',
    message=(
        'El código de seguridad de staff debe tener entre 6 y 30 caracteres '
        'alfanuméricos en mayúsculas o guiones (ej: STAFF-2026).'
    ),
    code='codigo_staff_invalido'
)


def validar_jerarquia_creacion(usuario_operador, nivel_objetivo):
    """
    Verifica las restricciones estrictas de jerarquía al crear o modificar usuarios:
    - Nivel 1 (Usuario Común): No tiene permisos para crear ni modificar usuarios.
    - Nivel 2 (Administrador): Solo puede crear/eliminar Usuarios Comunes (Nivel 1).
      Prohibido crear, modificar o eliminar usuarios de Nivel 2 o Nivel 3.
    - Nivel 3 (Superadministrador): Puede crear/eliminar Administradores (Nivel 2)
      y Usuarios Comunes (Nivel 1).
    """
    if usuario_operador is None:
        return

    if usuario_operador.nivel_jerarquia == 1:
        raise ValidationError(
            'Un Usuario Común (Nivel 1) no posee permisos de administración de usuarios.'
        )

    if usuario_operador.nivel_jerarquia == 2 and nivel_objetivo >= 2:
        raise ValidationError(
            'Restricción de Jerarquía: Un Administrador (Nivel 2) solo tiene permitido '
            'crear o gestionar Usuarios Comunes (Nivel 1). No puede crear ni modificar '
            'Administradores ni Superadministradores (Nivel 3).'
        )
