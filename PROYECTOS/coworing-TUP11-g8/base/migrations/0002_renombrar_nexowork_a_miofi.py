"""
Migración de datos: renombra la marca NexoWork a MiOfi en la base de datos.

La base SQLite no se versiona en git, así que cada integrante la tiene con los
datos viejos. Al correr `manage.py migrate`, esta migración reemplaza el nombre
en todos los textos guardados (configuración de la empresa, usuarios, espacios
y peticiones), incluido el dominio de los correos (nexowork.com.ar -> miofi.com.ar).
"""

from django.db import migrations, models

# Orden importante: primero la forma larga, para que "NexoWork Hub" quede "MiOfi".
REEMPLAZOS = [
    ('NexoWork Hub', 'MiOfi'),
    ('NexoWork', 'MiOfi'),
    ('nexowork', 'miofi'),
]

MODELOS = [
    ('base', 'ConfiguracionEmpresa'),
    ('usuarios', 'CustomUser'),
    ('espacios', 'EspacioTrabajo'),
    ('peticiones', 'Peticion'),
]


def _renombrar(texto):
    for viejo, nuevo in REEMPLAZOS:
        texto = texto.replace(viejo, nuevo)
    return texto


def renombrar_marca(apps, schema_editor):
    for app_label, nombre_modelo in MODELOS:
        Modelo = apps.get_model(app_label, nombre_modelo)
        campos = [
            campo.name
            for campo in Modelo._meta.concrete_fields
            if isinstance(campo, (models.CharField, models.TextField))
        ]
        for objeto in Modelo.objects.all():
            cambiados = []
            for campo in campos:
                valor = getattr(objeto, campo)
                if valor and 'nexowork' in valor.lower():
                    setattr(objeto, campo, _renombrar(valor))
                    cambiados.append(campo)
            if cambiados:
                objeto.save(update_fields=cambiados)


class Migration(migrations.Migration):

    dependencies = [
        ('base', '0001_initial'),
        ('usuarios', '0003_etiquetas_de_rol'),
        ('espacios', '0001_initial'),
        ('peticiones', '0005_consultas_respondidas'),
    ]

    operations = [
        migrations.RunPython(renombrar_marca, migrations.RunPython.noop),
    ]
