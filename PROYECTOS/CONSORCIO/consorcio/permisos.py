"""
Reglas de acceso por rol, en un solo lugar.

- Staff (administración del consorcio): todo el sistema de gestión.
- Propietario (vecino con usuario asociado): solo "Mi cuenta", de solo lectura.

Con UserPassesTestMixin: si no hay sesión, redirige al login; si hay sesión
pero no cumple la regla, responde 403 (PermissionDenied).
"""
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


def es_staff(usuario):
    return usuario.is_authenticated and usuario.is_staff


def propietario_de(usuario):
    """El Propietario asociado al usuario, o None."""
    if not usuario.is_authenticated:
        return None
    return getattr(usuario, 'propietario', None)


class SoloStaffMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Vistas de administración: solo usuarios staff."""

    def test_func(self):
        return es_staff(self.request.user)


class SoloPropietarioMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Vistas del portal: solo usuarios con un propietario asociado."""

    def test_func(self):
        return propietario_de(self.request.user) is not None

    @property
    def propietario(self):
        return propietario_de(self.request.user)
