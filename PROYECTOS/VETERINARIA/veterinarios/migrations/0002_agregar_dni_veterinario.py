from django.db import migrations, models
import duenios.validators


def rellenar_dni_existentes(apps, schema_editor):
    """Pone un DNI temporal a los veterinarios existentes que no tienen."""
    Veterinario = apps.get_model('veterinarios', 'Veterinario')
    for vet in Veterinario.objects.filter(dni__isnull=True):
        # Usa el id para generar un DNI temporal único de 8 dígitos.
        vet.dni = f'{10000000 + vet.pk}'
        vet.save(update_fields=['dni'])


class Migration(migrations.Migration):

    dependencies = [
        ('veterinarios', '0001_initial'),
    ]

    operations = [
        # 1) Agrega el campo como nullable.
        migrations.AddField(
            model_name='veterinario',
            name='dni',
            field=models.CharField(
                max_length=8, null=True, verbose_name='DNI',
                validators=[duenios.validators.validar_dni],
            ),
        ),
        # 2) Rellena los existentes.
        migrations.RunPython(rellenar_dni_existentes, migrations.RunPython.noop),
        # 3) Lo hace obligatorio y unique.
        migrations.AlterField(
            model_name='veterinario',
            name='dni',
            field=models.CharField(
                max_length=8, unique=True, verbose_name='DNI',
                validators=[duenios.validators.validar_dni],
            ),
        ),
        # 4) Hace el campo user no-editable desde formularios.
        migrations.AlterField(
            model_name='veterinario',
            name='user',
            field=models.OneToOneField(
                blank=True, null=True, editable=False,
                on_delete=models.deletion.PROTECT,
                related_name='veterinario',
                to='auth.user',  # Se ajusta si usás un User custom.
            ),
        ),
    ]
