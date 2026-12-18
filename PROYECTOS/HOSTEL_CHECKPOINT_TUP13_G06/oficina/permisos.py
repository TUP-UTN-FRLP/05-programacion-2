"""Roles del sistema: grupos Dueño y Recepción (D-68)."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied

GRUPO_DUENIO = "Dueño"
GRUPO_RECEPCION = "Recepción"
PERMISO = "oficina.ver_oficina"


def crear_grupos(**kwargs):
    """Crea los grupos sin duplicar. Se conecta a post_migrate (ver apps.py)."""
    from .models import Empleado

    tipo = ContentType.objects.get_for_model(Empleado)
    permiso, _ = Permission.objects.get_or_create(
        codename="ver_oficina", content_type=tipo,
        defaults={"name": "Puede ver empleados, sueldos, gastos, números e historial"},
    )
    # Ver comprobantes de pago: lo reciben los dos grupos (D-81)
    from reservas.models import Pago, Resena, Reserva

    ver_pago, _ = Permission.objects.get_or_create(
        codename="view_pago", content_type=ContentType.objects.get_for_model(Pago),
        defaults={"name": "Can view pago"},
    )
    # Publicar u ocultar opiniones: solo el Dueño (D-96)
    cambiar_resena, _ = Permission.objects.get_or_create(
        codename="change_resena", content_type=ContentType.objects.get_for_model(Resena),
        defaults={"name": "Can change opinión"},
    )
    # Hacer descuentos: solo el Dueño (D-109)
    hacer_descuento, _ = Permission.objects.get_or_create(
        codename="hacer_descuento", content_type=ContentType.objects.get_for_model(Reserva),
        defaults={"name": "Puede hacer descuentos"},
    )
    duenio, _ = Group.objects.get_or_create(name=GRUPO_DUENIO)
    duenio.permissions.add(permiso, ver_pago, cambiar_resena, hacer_descuento)
    recepcion, _ = Group.objects.get_or_create(name=GRUPO_RECEPCION)
    recepcion.permissions.add(ver_pago)


def solo_duenio(vista):
    """Anónimo va al login; con login y sin permiso, 403."""

    @login_required
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.has_perm(PERMISO):
            raise PermissionDenied
        return vista(request, *args, **kwargs)

    return envoltura
