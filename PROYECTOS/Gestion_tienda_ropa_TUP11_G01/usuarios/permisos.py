"""Roles y permisos del sistema (etapa 7).

Este archivo es la ÚNICA fuente de verdad de los permisos. Lo usan:
  - usuarios/middleware.py, que controla cada pedido a productos y ventas;
  - la migración usuarios/migrations/0001_crear_grupos.py, que crea los grupos.

Los permisos son los cuatro que Django crea solo para cada modelo:
view_ (consultar), add_ (crear), change_ (modificar) y delete_ (eliminar),
con el formato "app.codename", por ejemplo "productos.add_producto".
"""

# Apps cuyas vistas controla el middleware de permisos. Las vistas de otras
# apps (login/logout de usuarios y el Django Admin) quedan afuera: el Admin
# tiene su propio control de acceso (is_staff y permisos por modelo).
APPS_CONTROLADAS = ('productos', 'ventas')

# Permisos que exige cada vista, por su nombre de ruta (name= en urls.py).
# Si una vista de productos o ventas NO figura acá, se bloquea para todos
# salvo el superusuario: así una vista nueva no queda abierta por olvido.
PERMISOS_POR_VISTA = {
    # --- Productos ---------------------------------------------------------
    'lista_productos': ['productos.view_producto'],
    'crear_producto': ['productos.add_producto'],
    'editar_producto': ['productos.change_producto'],
    'cambiar_estado_producto': ['productos.change_producto'],
    'eliminar_producto': ['productos.delete_producto'],

    # --- Variantes ---------------------------------------------------------
    'crear_variante': ['productos.add_varianteproducto'],
    'editar_variante': ['productos.change_varianteproducto'],
    # La vista "eliminar" archiva la variante (no la borra), pero para el
    # usuario es la acción de eliminar: se protege con delete_.
    'eliminar_variante': ['productos.delete_varianteproducto'],

    # --- Categorías --------------------------------------------------------
    'lista_categorias': ['productos.view_categoria'],
    'crear_categoria': ['productos.add_categoria'],
    'editar_categoria': ['productos.change_categoria'],
    'eliminar_categoria': ['productos.delete_categoria'],

    # --- Inventario --------------------------------------------------------
    'stock_bajo': ['productos.view_varianteproducto'],
    # Ingreso y ajuste registran un movimiento Y cambian el stock de la
    # variante: se exigen los dos permisos.
    'ingresar_stock': ['productos.add_movimientostock', 'productos.change_varianteproducto'],
    'ajustar_stock': ['productos.add_movimientostock', 'productos.change_varianteproducto'],
    'historial_movimientos': ['productos.view_movimientostock'],

    # --- Ventas ------------------------------------------------------------
    'historial_ventas': ['ventas.view_venta'],
    'detalle_venta': ['ventas.view_venta'],
    'crear_venta': ['ventas.add_venta', 'ventas.add_detalleventa'],
}

# Nombres de los grupos (roles).
ADMINISTRADOR = 'Administrador'
EMPLEADO = 'Empleado'

# Permisos de cada grupo. Ninguno incluye permisos de la app "auth"
# (usuarios, grupos, permisos): la gestión de usuarios queda solo para el
# superusuario, y nadie puede darse más privilegios a sí mismo.
# Tampoco se dan change_/delete_ sobre ventas ni movimientos: son registros
# históricos, y borrar una venta no devuelve el stock.
PERMISOS_POR_GRUPO = {
    ADMINISTRADOR: [
        'productos.view_producto',
        'productos.add_producto',
        'productos.change_producto',
        'productos.delete_producto',
        'productos.view_varianteproducto',
        'productos.add_varianteproducto',
        'productos.change_varianteproducto',
        'productos.delete_varianteproducto',
        'productos.view_categoria',
        'productos.add_categoria',
        'productos.change_categoria',
        'productos.delete_categoria',
        'productos.view_movimientostock',
        'productos.add_movimientostock',
        'ventas.view_venta',
        'ventas.add_venta',
        'ventas.view_detalleventa',
        'ventas.add_detalleventa',
    ],
    EMPLEADO: [
        'productos.view_producto',
        'productos.view_varianteproducto',
        'productos.view_categoria',
        'ventas.view_venta',
        'ventas.add_venta',
        'ventas.view_detalleventa',
        'ventas.add_detalleventa',
    ],
}
