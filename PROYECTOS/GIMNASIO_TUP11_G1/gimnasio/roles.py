'''Roles del sistema: cada grupo de Django tiene sus permisos.

- Admin: el superusuario. Tiene todos los permisos y, desde /admin/,
  crea usuarios y elige a qué grupo pertenece cada uno.
- Staff: maneja socios, clases, inscripciones y avisos.
- Entrenadores: crean y editan clases, y mandan mensajes.
- Socios: no tienen grupo; entran a su propio sistema.

Los grupos se crean solos al correr "python manage.py migrate".
Para dar un rol, en /admin/ se marca al usuario como "Es staff"
y se lo agrega al grupo.'''

ROLES = {
    'Staff': [
        'socios.view_socio', 'socios.add_socio', 'socios.change_socio',
        'clases.view_clase', 'clases.add_clase', 'clases.elegir_entrenador',
        'clases.change_clase', 'clases.delete_clase',
        'inscripciones.view_inscripcion', 'inscripciones.add_inscripcion',
        'inscripciones.delete_inscripcion',
        'avisos.view_aviso', 'avisos.add_aviso', 'avisos.elegir_tipo',
    ],
    'Entrenadores': [
        'clases.view_clase', 'clases.add_clase', 'clases.change_clase',
        'clases.delete_clase',
        # Puede mandar avisos, pero solo del tipo "Mensaje"
        'avisos.add_aviso',
    ],
}


def crear_roles(**kwargs):
    # Se importa acá: cuando Django arranca, los modelos todavía no existen
    from django.contrib.auth.models import Group, Permission

    for nombre, permisos in ROLES.items():
        grupo, _ = Group.objects.get_or_create(name=nombre)
        encontrados = []
        for permiso in permisos:
            app, codigo = permiso.split('.')
            encontrados += Permission.objects.filter(
                content_type__app_label=app, codename=codigo
            )
        # Django crea los permisos de a una app: al final están todos
        grupo.permissions.set(encontrados)
