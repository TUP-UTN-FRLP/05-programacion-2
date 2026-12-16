from django.contrib import admin

from .models import Rol, Usuario


@admin.register(Rol)
class RolAdmin(admin.ModelAdmin):
    list_display = ("nombre", "interno")
    list_filter = ("interno",)
    search_fields = ("nombre",)


@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ("nombre", "legajo", "email", "rol", "user")
    list_filter = ("rol", "rol__interno")
    search_fields = ("nombre", "legajo", "email")
    raw_id_fields = ("user",)
