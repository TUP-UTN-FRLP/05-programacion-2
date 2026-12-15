from django.db import migrations


def convertir_estados_antiguos(apps, schema_editor):
    Reserva = apps.get_model("reservas", "Reserva")
    db_alias = schema_editor.connection.alias

    Reserva.objects.using(db_alias).filter(estado="RESERVADO").update(
        estado="PENDIENTE_SENA"
    )
    Reserva.objects.using(db_alias).filter(estado="IMPAGO").update(
        estado="RESERVADO_SENA"
    )


class Migration(migrations.Migration):

    dependencies = [
        ("reservas", "0007_alter_configuracionhorario_whatsapp_contacto_and_more"),
    ]

    operations = [
        migrations.RunPython(
            convertir_estados_antiguos,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
