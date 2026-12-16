from functools import wraps

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def es_administrador(user):
    return bool(user.is_authenticated and (user.is_staff or user.is_superuser))


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return es_administrador(self.request.user)


def admin_required(view_func):
    """Igual que AdminRequiredMixin pero para vistas basadas en función."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not es_administrador(request.user):
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapper
