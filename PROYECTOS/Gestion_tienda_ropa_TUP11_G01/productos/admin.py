from django.contrib import admin
from .models import Categoria, Producto, VarianteProducto, MovimientoStock

admin.site.register(Categoria)
admin.site.register(Producto)
admin.site.register(VarianteProducto)
admin.site.register(MovimientoStock)