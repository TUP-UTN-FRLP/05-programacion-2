from django.contrib import admin
from .models import Producto

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "talle", "precio", "stock")
    list_filter = ("talle",)
    search_fields = ("nombre",)
