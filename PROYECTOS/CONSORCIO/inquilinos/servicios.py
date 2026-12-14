"""Reglas de negocio de inquilinos e invitaciones."""
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Prefetch
from django.utils import timezone

from consorcio.permisos import puede_gestionar_inquilinos

from .models import Inquilino, Invitacion

MENSAJE_USUARIO_EN_USO = 'Ese nombre de usuario ya está en uso.'


def inquilino_activo(unidad):
    return unidad.inquilinos.filter(activo=True).first()


def con_inquilino_activo(unidades):
    """
    Agrega a cada unidad del queryset su inquilino activo en una sola consulta extra
    (lo lee la propiedad Unidad.inquilino_activo), para los listados.
    """
    return unidades.prefetch_related(Prefetch(
        'inquilinos',
        queryset=Inquilino.objects.filter(activo=True).select_related('usuario'),
        to_attr='inquilinos_activos',
    ))


def historial_de_unidad(unidad):
    """Inquilinos anteriores (dados de baja), del más reciente al más antiguo."""
    return unidad.inquilinos.filter(activo=False).order_by('-fecha_alta', '-pk')


def puede_volver_a_registrarse(usuario, dni):
    """
    Regla del re-registro: un ex inquilino recupera SU usuario solo si está
    desactivado (se lo dio de baja), no es staff ni propietario, no tiene otro
    alquiler activo y su último alquiler fue con el mismo DNI.
    """
    if usuario.is_active or usuario.is_staff or usuario.is_superuser:
        return False
    if getattr(usuario, 'propietario', None) is not None:
        return False
    if usuario.inquilinos.filter(activo=True).exists():
        return False
    ultimo = usuario.inquilinos.order_by('-fecha_alta', '-pk').first()
    return ultimo is not None and ultimo.dni == dni


def usuario_para_registro(username, dni, bloquear=False):
    """
    None si el nombre de usuario está libre; el User si es un ex inquilino que se
    puede reactivar. Si no, ValidationError en el campo username (el mismo mensaje
    en todos los casos: no revela si el usuario es de un staff o de otra persona).
    """
    usuarios = get_user_model().objects.filter(username__iexact=username)
    if bloquear:
        usuarios = usuarios.select_for_update()
    usuario = usuarios.first()
    if usuario is None:
        return None
    if puede_volver_a_registrarse(usuario, dni):
        return usuario
    raise ValidationError({'username': MENSAJE_USUARIO_EN_USO})


def invitacion_vigente(unidad):
    return unidad.invitaciones.filter(usada_por__isnull=True, vence__gt=timezone.now()).first()


def normalizar_codigo(codigo):
    """Acepta el código con minúsculas, espacios o guiones ('abcd-2345')."""
    return ''.join(c for c in (codigo or '') if c.isalnum()).upper()


@transaction.atomic
def generar_invitacion(unidad, usuario):
    """
    Regla: solo se invita a una unidad sin inquilino activo. Generar un código nuevo
    anula los vigentes anteriores de esa unidad (queda uno solo para compartir).
    """
    if not puede_gestionar_inquilinos(usuario, unidad):
        raise PermissionDenied('No podés gestionar inquilinos de esta unidad.')
    if inquilino_activo(unidad) is not None:
        raise ValidationError(f'La unidad {unidad} ya tiene un inquilino activo.')
    unidad.invitaciones.filter(usada_por__isnull=True, vence__gt=timezone.now()).delete()
    return Invitacion.objects.create(unidad=unidad, creada_por=usuario)


@transaction.atomic
def registrar_inquilino(codigo, datos):
    """
    Alta de un inquilino con un código de invitación. Crea el usuario (o reactiva el
    de un ex inquilino con el mismo DNI) y un Inquilino nuevo, y marca la invitación
    como usada: si algo falla, no queda nada a medias.
    datos: nombre, dni, email, telefono, username, password.
    """
    # select_for_update: si dos personas usan el mismo código a la vez, la segunda
    # espera a que termine la primera (y entonces lo encuentra usado).
    invitacion = (
        Invitacion.objects.select_for_update().select_related('unidad')
        .filter(codigo=normalizar_codigo(codigo)).first()
    )
    if invitacion is None:
        raise ValidationError('El código de invitación no existe.')
    if invitacion.usada_por_id is not None:
        raise ValidationError('Este código de invitación ya fue usado.')
    if not invitacion.vigente:
        raise ValidationError('El código de invitación venció. Pedile uno nuevo al propietario.')
    if inquilino_activo(invitacion.unidad) is not None:
        raise ValidationError('La unidad de este código ya tiene un inquilino activo.')

    usuario = usuario_para_registro(datos['username'], datos['dni'], bloquear=True)
    if usuario is None:
        usuario = get_user_model().objects.create_user(
            username=datos['username'], email=datos['email'], password=datos['password'],
        )
    else:
        # Re-registro: el mismo usuario vuelve, con la clave y el email nuevos.
        usuario.is_active = True
        usuario.email = datos['email']
        usuario.set_password(datos['password'])
        usuario.save(update_fields=['is_active', 'email', 'password'])
    inquilino = Inquilino(
        usuario=usuario,
        unidad=invitacion.unidad,
        nombre=datos['nombre'],
        dni=datos['dni'],
        email=datos['email'],
        telefono=datos.get('telefono', ''),
    )
    inquilino.full_clean()   # DNI válido y "un inquilino activo por unidad"
    inquilino.save()
    invitacion.usada_por = usuario
    invitacion.save(update_fields=['usada_por'])
    return inquilino


@transaction.atomic
def dar_de_baja_inquilino(inquilino, usuario):
    """
    Deja de ser inquilino activo y su usuario queda desactivado: no puede volver a
    entrar, y Django invalida sus sesiones abiertas (no autentica usuarios inactivos).
    La unidad queda libre para invitar a otro.
    """
    if not puede_gestionar_inquilinos(usuario, inquilino.unidad):
        raise PermissionDenied('No podés gestionar inquilinos de esta unidad.')
    if not inquilino.activo:
        raise ValidationError('El inquilino ya está dado de baja.')
    inquilino.activo = False
    inquilino.save(update_fields=['activo'])
    inquilino.usuario.is_active = False
    inquilino.usuario.save(update_fields=['is_active'])
    return inquilino


def estado_inquilinos(unidades):
    """Para la tarjeta "Mis inquilinos": por unidad, el inquilino activo o el código vigente."""
    return [
        {
            'unidad': unidad,
            'inquilino': inquilino_activo(unidad),
            'invitacion': invitacion_vigente(unidad),
        }
        for unidad in unidades
    ]
