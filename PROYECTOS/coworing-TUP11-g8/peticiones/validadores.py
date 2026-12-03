"""
Validadores personalizados para la aplicación peticiones.

Aplica criterios Backend-First para validar asuntos, descripciones,
capacidad de asistentes y nivel jerárquico del evaluador.
"""

from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator

# Validador para asunto de la petición (caracteres alfanuméricos y signos de puntuación estándar)
validador_asunto_peticion = RegexValidator(
    regex=r'^[A-Za-zÁÉÍÓÚáéíóúÑñÜü0-9\s.,:;()¿?¡!\'-]{5,120}$',
    message=(
        'El asunto de la petición debe tener entre 5 y 120 caracteres '
        'y no incluir símbolos especiales no permitidos.'
    ),
    code='asunto_invalido'
)


def validar_evaluador_autorizado(evaluador):
    """
    Garantiza que solo un usuario de Nivel 2 (Administrador) o
    Nivel 3 (Superadministrador) pueda aceptar o denegar peticiones.
    """
    if evaluador is None:
        raise ValidationError(
            'Toda petición resuelta (Aceptada o Denegada) debe registrar el '
            'Administrador o Superadministrador que tomó la decisión.'
        )

    if not evaluador.tiene_acceso_administrativo:
        raise ValidationError(
            'Violación de permisos: Un Usuario Común (Nivel 1) no tiene autorización '
            'para aceptar ni denegar peticiones.'
        )


def validar_horario_dentro_de_atencion(hora_inicio, hora_fin, configuracion):
    """
    Verifica que la franja reservada quede dentro del horario de atención de la sede.
    `hora_fin` es None cuando la reserva termina después de la medianoche.
    """
    if configuracion is None:
        return
    apertura = configuracion.hora_apertura
    cierre = configuracion.hora_cierre
    if hora_inicio < apertura or hora_fin is None or hora_fin > cierre:
        raise ValidationError(
            f'La reserva debe quedar dentro del horario de atención '
            f'({apertura:%H:%M} a {cierre:%H:%M} hs).'
        )


def validar_cupo_espacio(espacio, cantidad_personas):
    """Verifica que la cantidad de asistentes solicitada no supere la capacidad del espacio."""
    if espacio and cantidad_personas:
        if cantidad_personas > espacio.capacidad:
            raise ValidationError(
                f'La cantidad de personas solicitada ({cantidad_personas}) supera la '
                f'capacidad máxima de "{espacio.nombre}" ({espacio.capacidad} personas).'
            )
