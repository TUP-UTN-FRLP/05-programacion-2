"""Alta de cuentas del portal hecha por el personal (no por el dueño).

Pensado para cuando un cliente llega a la veterinaria: se carga su ficha
(PersonaFisica) y, desde ahí, se le crea el acceso. Lo usan el admin de
Django (accesos/admin_mixins.py) y cualquier vista que lo necesite.
"""
import secrets

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import PerfilSeguridad

# Sin 0/O, 1/l/I: la clave se la dicta o se la imprime al cliente.
ALFABETO_CLAVE = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789'
LARGO_CLAVE_TEMPORAL = 10


def generar_clave_temporal(largo=LARGO_CLAVE_TEMPORAL):
    return ''.join(secrets.choice(ALFABETO_CLAVE) for _ in range(largo))


@transaction.atomic
def crear_acceso(persona):
    """Crea (o vincula) la cuenta de una PersonaFisica. Devuelve (user, clave_temporal).

    * Sin cuenta previa: crea el usuario con el DNI como nombre de usuario y
      una clave temporal al azar. `debe_cambiar_clave` queda en True: la
      persona la tiene que cambiar al primer ingreso.
      `clave_temporal` es el único momento en que se conoce: no se guarda.
    * Si ya existe un usuario con ese DNI sin ficha (por ejemplo, dado de alta
      a mano desde el admin), lo vincula a la ficha y devuelve `clave_temporal=None`: no toca
      su contraseña. Así el personal confirma que la cuenta es de esa persona.

    Levanta ValidationError si no se puede.
    """
    if persona.user_id:
        raise ValidationError('Esta persona ya tiene una cuenta.')

    User = get_user_model()
    existente = User.objects.filter(username=persona.dni).first()

    if existente is not None:
        if existente.is_staff or existente.is_superuser:
            raise ValidationError(
                f'El usuario {persona.dni} es de administración: no se puede vincular a una ficha.'
            )
        if hasattr(existente, 'persona_fisica'):
            raise ValidationError(f'El usuario {persona.dni} ya está vinculado a otra ficha.')
        persona.user = existente
        persona.save(update_fields=['user'])
        PerfilSeguridad.objects.get_or_create(user=existente, defaults={'debe_cambiar_clave': False})
        return existente, None

    clave = generar_clave_temporal()
    user = User.objects.create_user(
        username=persona.dni,
        password=clave,
        first_name=persona.nombre,
        last_name=persona.apellido,
        email=persona.email,
    )
    PerfilSeguridad.objects.create(user=user, debe_cambiar_clave=True)
    persona.user = user
    persona.save(update_fields=['user'])
    return user, clave
