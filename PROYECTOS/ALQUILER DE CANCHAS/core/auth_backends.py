from django.contrib.auth.backends import ModelBackend

from .auth import es_staff


class StaffFullAccessBackend(ModelBackend):
    """Da permisos Django globales a Staff sin duplicar roles ni datos."""

    def has_perm(self, user_obj, perm, obj=None):
        if es_staff(user_obj):
            return True
        return super().has_perm(user_obj, perm, obj)

    def has_module_perms(self, user_obj, app_label):
        if es_staff(user_obj):
            return True
        return super().has_module_perms(user_obj, app_label)
