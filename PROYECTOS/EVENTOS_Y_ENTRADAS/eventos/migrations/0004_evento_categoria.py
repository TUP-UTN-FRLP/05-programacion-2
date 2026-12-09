from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('eventos', '0003_evento_descripcion'),
    ]

    operations = [
        migrations.AddField(
            model_name='evento',
            name='categoria',
            field=models.CharField(
                choices=[
                    ('recitales', 'Recitales'),
                    ('fiesta', 'Fiesta/Disco'),
                    ('teatro', 'Teatro'),
                    ('standup', 'Stand Up'),
                    ('festivales', 'Festivales'),
                    ('otros', 'Otros'),
                ],
                default='otros',
                max_length=20,
            ),
        ),
    ]
