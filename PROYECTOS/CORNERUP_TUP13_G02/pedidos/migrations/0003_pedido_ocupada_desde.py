from django.db import migrations, models


def recuperar_visitas_actuales(apps, schema_editor):
    Mesa = apps.get_model('mesas', 'Mesa')
    Pedido = apps.get_model('pedidos', 'Pedido')
    alias = schema_editor.connection.alias
    mesas_ocupadas = (
        Mesa.objects.using(alias)
        .filter(personas__gt=0, ocupada_desde__isnull=False)
        .values_list('pk', 'ocupada_desde')
    )
    for mesa_id, desde in mesas_ocupadas.iterator():
        Pedido.objects.using(alias).filter(mesa_id=mesa_id, creado__gte=desde).update(ocupada_desde=desde)


class Migration(migrations.Migration):
    dependencies = [
        ('mesas', '0005_mesa_ocupada_desde'),
        ('pedidos', '0002_pedido_alergia_informada_pedido_envio_id_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='pedido',
            name='ocupada_desde',
            field=models.DateTimeField(null=True, blank=True, editable=False),
        ),
        migrations.RunPython(recuperar_visitas_actuales, migrations.RunPython.noop),
    ]
