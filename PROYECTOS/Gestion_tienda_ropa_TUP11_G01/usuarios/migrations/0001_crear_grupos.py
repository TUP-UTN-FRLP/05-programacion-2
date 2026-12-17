"""Migración de datos: crea los grupos Administrador y Empleado con sus permisos.

No crea tablas ni cambia modelos: solo agrega filas en auth_group y en la
tabla que relaciona grupos con permisos. Se aplica sola con "migrate".

Las listas de permisos están copiadas acá a propósito (y no importadas de
usuarios/permisos.py): una migración tiene que dar siempre el mismo resultado,
aunque permisos.py cambie en el futuro. El test
usuarios.tests.GruposTests.test_grupos_coinciden_con_permisos_py avisa si las
dos listas dejan de coincidir.
"""
from django.contrib.auth.management import create_permissions
from django.db import migrations

PERMISOS_POR_GRUPO = {
    'Administrador': [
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
    'Empleado': [
        'productos.view_producto',
        'productos.view_varianteproducto',
        'productos.view_categoria',
        'ventas.view_venta',
        'ventas.add_venta',
        'ventas.view_detalleventa',
        'ventas.add_detalleventa',
    ],
}


def crear_grupos(apps, schema_editor):
    alias = schema_editor.connection.alias

    # Django crea los permisos (view_, add_, ...) recién DESPUÉS de todas las
    # migraciones. En una base nueva todavía no existirían, así que los
    # creamos ahora con la misma función que usa Django (si ya existen, no
    # hace nada).
    for etiqueta in ('productos', 'ventas'):
        app_config = apps.get_app_config(etiqueta)
        app_config.models_module = True
        create_permissions(app_config, apps=apps, verbosity=0, using=alias)
        app_config.models_module = None

    Group = apps.get_model('auth', 'Group')
    Permission = apps.get_model('auth', 'Permission')

    for nombre, permisos in PERMISOS_POR_GRUPO.items():
        grupo, _ = Group.objects.using(alias).get_or_create(name=nombre)
        encontrados = []
        for permiso in permisos:
            app_label, codename = permiso.split('.')
            try:
                encontrados.append(
                    Permission.objects.using(alias).get(
                        content_type__app_label=app_label, codename=codename
                    )
                )
            except Permission.DoesNotExist:
                # Mejor fallar que crear un grupo con permisos incompletos.
                raise RuntimeError(f'No existe el permiso {permiso}')
        # set(): el grupo queda con EXACTAMENTE estos permisos.
        grupo.permissions.set(encontrados)


def eliminar_grupos(apps, schema_editor):
    """Deshace la migración (migrate usuarios zero): borra los dos grupos."""
    Group = apps.get_model('auth', 'Group')
    Group.objects.using(schema_editor.connection.alias).filter(
        name__in=PERMISOS_POR_GRUPO
    ).delete()


class Migration(migrations.Migration):

    # Tiene que correr después de que existan las tablas de auth y los
    # modelos de productos y ventas (para poder crear sus permisos).
    dependencies = [
        ('auth', '0012_alter_user_first_name_max_length'),
        ('contenttypes', '0002_remove_content_type_name'),
        ('productos', '0003_varianteproducto_archivada'),
        ('ventas', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(crear_grupos, eliminar_grupos),
    ]
