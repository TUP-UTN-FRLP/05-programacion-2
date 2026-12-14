from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin


def es_administrador(user):
    return bool(user.is_authenticated and (user.is_staff or user.is_superuser))


class AdminRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return es_administrador(self.request.user)
