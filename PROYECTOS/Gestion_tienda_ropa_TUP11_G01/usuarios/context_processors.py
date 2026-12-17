"""Context processors de la app usuarios.

Un context processor es una función que Django ejecuta en cada request que
renderiza una plantilla. Lo que devuelve (un diccionario) se agrega al contexto
de TODAS las plantillas, sin que cada vista tenga que pasarlo.
Se registra en settings.TEMPLATES['OPTIONS']['context_processors'].
"""

# Vistas de la app productos que pertenecen a la sección "Inventario"
# de la navegación (ver productos/urls.py). El resto de productos es "Productos".
VISTAS_INVENTARIO = {
    'stock_bajo',
    'ingresar_stock',
    'historial_movimientos',
    'ajustar_stock',
}


def navegacion(request):
    """Datos del menú lateral para la página actual.

    Devuelve:
    - 'seccion_activa': 'resumen', 'productos', 'inventario', 'ventas' o None.
    - 'puede_ver_resumen': si se muestra el enlace "Resumen". Usa la MISMA
      regla que la vista del dashboard (rol + permisos de lectura), así nadie
      ve un enlace que lo lleve a un 403.
    """
    # Import local: la regla vive en la vista del dashboard (no se duplica).
    from .views import puede_ver_dashboard

    usuario = getattr(request, 'user', None)
    puede_ver_resumen = usuario is not None and puede_ver_dashboard(usuario)

    match = getattr(request, 'resolver_match', None)
    if match is None:
        # Por ejemplo, una página 404: no hay vista resuelta.
        return {'seccion_activa': None, 'puede_ver_resumen': puede_ver_resumen}

    if match.url_name == 'dashboard':
        seccion = 'resumen'
    elif match.url_name in VISTAS_INVENTARIO:
        seccion = 'inventario'
    else:
        # Módulo de la vista, por ejemplo 'productos.views' -> 'productos'.
        app = match.func.__module__.split('.')[0]
        seccion = app if app in ('productos', 'ventas') else None

    return {'seccion_activa': seccion, 'puede_ver_resumen': puede_ver_resumen}


def rol(request):
    """Nombre del rol del usuario actual, para mostrarlo en la barra lateral.

    Devuelve 'rol_usuario': 'Superusuario', el nombre de su grupo (por ejemplo
    'Administrador' o 'Empleado'), o None si no tiene sesión ni grupo.
    """
    usuario = getattr(request, 'user', None)
    if usuario is None or not usuario.is_authenticated:
        return {'rol_usuario': None}
    if usuario.is_superuser:
        return {'rol_usuario': 'Superusuario'}
    grupos = ', '.join(usuario.groups.order_by('name').values_list('name', flat=True))
    return {'rol_usuario': grupos or None}
