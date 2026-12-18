# Escrita por el Director el 2026-12-14 (D-57, D-58, D-59).
# Suma capacidad, foto e ícono. El paso RunPython copia camas -> capacidad en las
# habitaciones que ya existían, para que la regla RN-03 siga dando lo mismo que antes.

import django.core.validators
from django.db import migrations, models

import habitaciones.validaciones


def copiar_camas_a_capacidad(apps, schema_editor):
    """Una persona por cama: el mismo criterio que usaba RN-03 hasta ahora."""
    Habitacion = apps.get_model("habitaciones", "Habitacion")
    for habitacion in Habitacion.objects.all():
        habitacion.capacidad = habitacion.camas
        habitacion.save(update_fields=["capacidad"])


class Migration(migrations.Migration):

    dependencies = [
        ("habitaciones", "0002_alter_habitacion_numero"),
    ]

    operations = [
        migrations.AddField(
            model_name="habitacion",
            name="capacidad",
            field=models.PositiveSmallIntegerField(
                blank=True,
                default=1,
                help_text="Cuántas personas entran. Una cama matrimonial suma 2. "
                          "Si lo dejás vacío, se toma una persona por cama.",
                validators=[
                    django.core.validators.MinValueValidator(1),
                    django.core.validators.MaxValueValidator(24),
                ],
                verbose_name="capacidad (personas)",
            ),
            preserve_default=False,
        ),
        migrations.RunPython(copiar_camas_a_capacidad, migrations.RunPython.noop),
        migrations.AddField(
            model_name="habitacion",
            name="foto",
            field=models.ImageField(
                blank=True,
                help_text="JPG o PNG de hasta 3 MB. Si no subís una, se muestra una foto de ejemplo.",
                upload_to="habitaciones/",
                validators=[habitaciones.validaciones.validar_tamano_foto],
            ),
        ),
        migrations.AlterField(
            model_name="habitacion",
            name="descripcion",
            field=models.TextField(
                blank=True,
                help_text="La primera línea es el título en el catálogo (por ejemplo: Dormitorio mixto con lockers).",
                verbose_name="descripción",
            ),
        ),
        migrations.AlterField(
            model_name="habitacion",
            name="precio_noche",
            field=models.DecimalField(
                decimal_places=2,
                help_text="Precio de la habitación completa por noche.",
                max_digits=10,
                validators=[habitaciones.validaciones.validar_precio_positivo],
                verbose_name="precio por noche",
            ),
        ),
        migrations.AddField(
            model_name="comodidad",
            name="icono",
            field=models.CharField(
                blank=True,
                choices=[
                    ("bi-wifi", "Wifi"),
                    ("bi-lock", "Candado (lockers)"),
                    ("bi-droplet", "Agua (baño, ducha)"),
                    ("bi-snow", "Frío (aire acondicionado)"),
                    ("bi-thermometer-sun", "Calor (calefacción)"),
                    ("bi-cup-hot", "Taza (desayuno, café)"),
                    ("bi-tv", "Televisor"),
                    ("bi-moon-stars", "Luna (descanso, blackout)"),
                    ("bi-plug", "Enchufe"),
                    ("bi-lamp", "Lámpara (luz de lectura)"),
                    ("bi-door-open", "Puerta (balcón, salida)"),
                    ("bi-building", "Edificios (vista a la ciudad)"),
                    ("bi-tree", "Árbol (vista al parque)"),
                    ("bi-laptop", "Computadora (escritorio)"),
                    ("bi-safe", "Caja fuerte"),
                    ("bi-star", "Estrella (premium)"),
                    ("bi-house-heart", "Casa (hogareño)"),
                    ("bi-check2-circle", "Tilde (genérico)"),
                ],
                help_text="Se muestra al lado del nombre en el catálogo.",
                max_length=40,
                verbose_name="ícono",
            ),
        ),
    ]
