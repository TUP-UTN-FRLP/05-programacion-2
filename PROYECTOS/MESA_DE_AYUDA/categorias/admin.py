from django.contrib import admin

from .models import Categoria


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "prioridad")
    list_filter = ("prioridad",)
    search_fields = ("nombre",)
