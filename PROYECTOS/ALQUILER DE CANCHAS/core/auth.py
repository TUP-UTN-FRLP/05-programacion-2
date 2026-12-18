"""Reglas de autorización compartidas del proyecto."""

from django.contrib.auth.decorators import user_passes_test
from django.contrib.auth.mixins import UserPassesTestMixin


def es_staff(usuario):
    """Un Staff activo administra el sistema completo."""
    return bool(usuario.is_authenticated and usuario.is_active and usuario.is_staff)


def staff_required(view_func=None, *, login_url='/ingresar/'):
    """Protege vistas administrativas usando la regla única de Staff."""
    decorator = user_passes_test(es_staff, login_url=login_url)
    if view_func is None:
        return decorator
    return decorator(view_func)


class StaffRequiredMixin(UserPassesTestMixin):
    """Equivalente para vistas basadas en clases."""

    login_url = '/ingresar/'

    def test_func(self):
        return es_staff(self.request.user)
