"""Servicios de usuarios: alta, modificación y baja con su cuenta de acceso.

Cada ``Usuario`` tiene una cuenta de Django (``User``) para poder ingresar.
El nombre de usuario de esa cuenta es el legajo. Estas funciones mantienen
las dos cosas sincronizadas.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Usuario

User = get_user_model()


def _legajo_libre(legajo, excepto_user=None):
    cuentas = User.objects.filter(username=legajo)
    if excepto_user is not None:
        cuentas = cuentas.exclude(pk=excepto_user.pk)
    if cuentas.exists():
        raise ValidationError({"legajo": "Ya existe una cuenta con ese legajo."})


@transaction.atomic
def crear_usuario(nombre, legajo, email, rol, clave):
    """Crea el Usuario y su cuenta para ingresar con legajo y clave."""
    usuario = Usuario(nombre=nombre, legajo=legajo, email=email, rol=rol)
    usuario.full_clean(exclude=["user"])
    _legajo_libre(usuario.legajo)
    validate_password(clave)

    usuario.user = User.objects.create_user(
        username=usuario.legajo,
        email=usuario.email,
        password=clave,
        first_name=usuario.nombre[:150],
    )
    usuario.save()
    return usuario


@transaction.atomic
def actualizar_usuario(usuario, clave=None):
    """Guarda los cambios de un Usuario y los copia a su cuenta.

    Si se indica ``clave`` también se cambia la contraseña.
    """
    usuario.full_clean()
    _legajo_libre(usuario.legajo, excepto_user=usuario.user)

    cuenta = usuario.user
    cuenta.username = usuario.legajo
    cuenta.email = usuario.email
    cuenta.first_name = usuario.nombre[:150]
    if clave:
        validate_password(clave, user=cuenta)
        cuenta.set_password(clave)
    cuenta.save()
    usuario.save()
    return usuario


@transaction.atomic
def eliminar_usuario(usuario, por):
    """Elimina el Usuario y su cuenta.

    Si tiene tickets o comentarios, Django lanza ``ProtectedError``.
    """
    if usuario.pk == por.pk:
        raise ValidationError("No podés eliminar tu propio usuario.")
    usuario.user.delete()  # borra en cascada el Usuario
