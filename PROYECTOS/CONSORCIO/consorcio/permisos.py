"""
Reglas de acceso por rol, en un solo lugar.

- Staff (administración del consorcio): todo el sistema de gestión.
- Propietario (vecino con usuario asociado): el portal "Mi cuenta", con sus unidades;
  además puede invitar y dar de baja inquilinos de sus unidades.
- Inquilino activo: el portal, de solo lectura, solo con la unidad que alquila.

Con UserPassesTestMixin: si no hay sesión, redirige al login; si hay sesión
pero no cumple la regla, responde 403 (PermissionDenied).
"""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.db.models import Q


def es_staff(usuario):
    return usuario.is_authenticated and usuario.is_staff


def propietario_de(usuario):
    """El Propietario asociado al usuario, o None."""
    if not usuario.is_authenticated:
        return None
    return getattr(usuario, 'propietario', None)


def inquilino_de(usuario):
    """El Inquilino ACTIVO del usuario, o None (uno dado de baja ya no cuenta)."""
    if not usuario.is_authenticated:
        return None
    # Puede tener varios (historial); la base garantiza que como máximo uno está activo.
    return usuario.inquilinos.filter(activo=True).select_related('unidad').first()


def es_inquilino(usuario):
    return inquilino_de(usuario) is not None


def es_usuario_portal(usuario):
    """Puede usar el portal: es propietario o inquilino activo (ser staff no alcanza)."""
    return propietario_de(usuario) is not None or es_inquilino(usuario)


def unidades_visibles(usuario):
    """
    Las unidades que el usuario puede ver en el portal: las suyas si es propietario,
    la que alquila si es inquilino activo (o ambas, si fuera las dos cosas).
    Todo el portal filtra a partir de acá.
    """
    from unidades.models import Unidad

    filtro = Q(pk__in=[])          # ninguna, por defecto
    propietario = propietario_de(usuario)
    if propietario is not None:
        filtro |= Q(titular=propietario)
    inquilino = inquilino_de(usuario)
    if inquilino is not None:
        filtro |= Q(pk=inquilino.unidad_id)
    return Unidad.objects.filter(filtro)


def puede_pagar_en_el_portal(usuario, expensa):
    """Generar o pagar cupones: solo sobre expensas de sus unidades visibles (staff no)."""
    return es_usuario_portal(usuario) and unidades_visibles(usuario).filter(pk=expensa.unidad_id).exists()


def puede_gestionar_inquilinos(usuario, unidad):
    """Invitar o dar de baja inquilinos: el titular de la unidad o un staff."""
    if es_staff(usuario):
        return True
    propietario = propietario_de(usuario)
    return propietario is not None and unidad.titular_id == propietario.pk


class SoloStaffMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Vistas de administración: solo usuarios staff."""

    def test_func(self):
        return es_staff(self.request.user)


class SoloPortalMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Vistas del portal: propietarios e inquilinos activos (los staff no, por ser staff)."""

    def test_func(self):
        return es_usuario_portal(self.request.user)

    @property
    def unidades(self):
        return unidades_visibles(self.request.user)


class SoloPropietarioMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Acciones del portal reservadas al propietario (gestionar inquilinos)."""

    def test_func(self):
        return propietario_de(self.request.user) is not None

    @property
    def propietario(self):
        return propietario_de(self.request.user)
