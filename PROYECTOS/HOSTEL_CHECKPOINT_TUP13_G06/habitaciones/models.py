"""Modelos de habitaciones: Comodidad, Habitacion, Temporada y FotoHabitacion."""

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from .validaciones import validar_precio_positivo, validar_tamano_foto

PLAZAS_MAXIMAS = 6  # D-66: ninguna habitación pasa de 6 camas ni de 6 personas


class Comodidad(models.Model):
    """Algo que ofrece una habitación (wifi, lockers). Es la N:M del filtro del catálogo."""

    # Íconos de Bootstrap Icons que se pueden elegir (D-59). Con choices, Django
    # rechaza cualquier otro valor: nadie puede meter una clase CSS inventada.
    ICONOS = [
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
        ("bi-fire", "Fuego (parrilla, fogón)"),
        ("bi-water", "Olas (vista al lago)"),
        ("bi-car-front", "Auto (estacionamiento)"),
        ("bi-egg-fried", "Plato (desayuno)"),
        ("bi-bicycle", "Bicicleta"),
        ("bi-people", "Personas (espacio común)"),
    ]

    nombre = models.CharField(max_length=50, unique=True)
    icono = models.CharField(
        "ícono", max_length=40, choices=ICONOS, blank=True,
        help_text="Se muestra al lado del nombre en el catálogo.",
    )

    class Meta:
        verbose_name = "comodidad"
        verbose_name_plural = "comodidades"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre}"

    def clean(self):
        """Quita espacios y evita repetidas sin distinguir mayúsculas (Wifi / WiFi)."""
        self.nombre = (self.nombre or "").strip()
        if not self.nombre:
            raise ValidationError({"nombre": "Escribí el nombre de la comodidad."})
        repetida = Comodidad.objects.filter(nombre__iexact=self.nombre).exclude(pk=self.pk)
        if repetida.exists():
            raise ValidationError({"nombre": "Ya existe esa comodidad."})

    @property
    def icono_o_generico(self):
        """El ícono elegido o un tilde si no se eligió ninguno."""
        return self.icono or "bi-check2"


class Habitacion(models.Model):
    """Recurso que se reserva: su capacidad limita las personas y su precio da el total."""

    # Marca de excepción: lo único que Recepción toca a mano (D-71)
    SUCIA = "sucia"
    MANTENIMIENTO = "mantenimiento"
    EXCEPCIONES = [(SUCIA, "Para limpiar"), (MANTENIMIENTO, "En mantenimiento")]

    numero = models.PositiveSmallIntegerField(
        "número", unique=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(999, "El número de habitación no puede superar 999."),
        ],
    )
    camas = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(1),
            MaxValueValidator(PLAZAS_MAXIMAS, f"Como máximo {PLAZAS_MAXIMAS} camas por habitación."),
        ]
    )
    # D-58: personas separadas de camas (una cama matrimonial = 1 cama y 2 personas).
    capacidad = models.PositiveSmallIntegerField(
        "capacidad (personas)", blank=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(PLAZAS_MAXIMAS, f"Como máximo {PLAZAS_MAXIMAS} personas por habitación."),
        ],
        help_text="Cuántas personas entran. Una cama matrimonial suma 2. "
                  "Si lo dejás vacío, se toma una persona por cama.",
    )
    precio_noche = models.DecimalField(
        "precio por noche", max_digits=10, decimal_places=2,
        validators=[validar_precio_positivo],
        help_text="Precio de la habitación completa por noche.",
    )
    descripcion = models.TextField(
        "descripción", blank=True,
        help_text="La primera línea es el título en el catálogo (por ejemplo: Dormitorio mixto con lockers).",
    )
    # D-57: foto propia. Si está vacía, el template muestra una foto de ejemplo.
    foto = models.ImageField(
        upload_to="habitaciones/", blank=True, validators=[validar_tamano_foto],
        help_text="JPG o PNG de hasta 3 MB. Si no subís una, se muestra una foto de ejemplo.",
    )
    comodidades = models.ManyToManyField(
        Comodidad, blank=True, related_name="habitaciones"
    )
    activo = models.BooleanField(default=True)
    excepcion = models.CharField(
        "marca especial", max_length=14, choices=EXCEPCIONES, blank=True,
    )
    excepcion_hasta = models.DateField(
        "no disponible hasta", null=True, blank=True,
        help_text="Último día fuera de servicio, inclusive.",
    )

    class Meta:
        verbose_name = "habitación"
        verbose_name_plural = "habitaciones"
        ordering = ["numero"]

    def __str__(self):
        palabra = "cama" if self.camas == 1 else "camas"
        return f"Habitación {self.numero} ({self.camas} {palabra})"

    def clean(self):
        """Capacidad entre camas y 2 × camas; mantenimiento exige fecha, las otras marcas no."""
        if self.excepcion == self.MANTENIMIENTO and not self.excepcion_hasta:
            raise ValidationError({"excepcion_hasta": "Indicá hasta qué día está en mantenimiento."})
        if self.excepcion != self.MANTENIMIENTO:
            self.excepcion_hasta = None
        if not self.capacidad:
            self.capacidad = self.camas
        if self.camas and self.capacidad:
            if self.capacidad < self.camas:
                raise ValidationError({
                    "capacidad": f"Con {self.camas} camas entran por lo menos {self.camas} personas."
                })
            if self.capacidad > self.camas * 2:
                raise ValidationError({
                    "capacidad": f"Con {self.camas} camas entran como máximo {self.camas * 2} personas "
                                 "(cada cama es para 1 o 2)."
                })

    def save(self, *args, **kwargs):
        """Si no se cargó la capacidad, se asume una persona por cama (D-58)."""
        if not self.capacidad:
            self.capacidad = self.camas
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("habitaciones:detalle_habitacion", args=[self.pk])

    @property
    def titulo(self):
        """Primera línea de la descripción, o 'Habitación N' si no hay descripción."""
        lineas = (self.descripcion or "").strip().splitlines()
        return lineas[0].strip() if lineas else f"Habitación {self.numero}"

    @property
    def texto_descripcion(self):
        """La descripción sin la primera línea (que ya se muestra como título)."""
        lineas = (self.descripcion or "").strip().splitlines()
        return "\n".join(lineas[1:]).strip()

    @property
    def precio_por_persona(self):
        """Precio por noche dividido entre la capacidad (solo para mostrar, no se guarda)."""
        return self.precio_noche / self.capacidad

    @property
    def en_mantenimiento(self):
        """True si tiene la marca y el último día todavía no pasó (vence sola)."""
        return (
            self.excepcion == self.MANTENIMIENTO
            and self.excepcion_hasta is not None
            and self.excepcion_hasta >= timezone.localdate()
        )

    def marcar_sucia(self):
        """Marca la habitación como 'para limpiar'."""
        self.excepcion = self.SUCIA
        self.excepcion_hasta = None
        self.save()

    def marcar_mantenimiento(self, hasta):
        """Pone la habitación en mantenimiento hasta el día indicado (inclusive)."""
        if hasta is None or hasta < timezone.localdate():
            raise ValidationError({"excepcion_hasta": "La fecha no puede estar en el pasado. Elegí hoy o un día futuro."})
        self.excepcion = self.MANTENIMIENTO
        self.excepcion_hasta = hasta
        self.save()

    def quitar_excepcion(self):
        """Saca la marca (limpia o terminó el mantenimiento)."""
        self.excepcion = ""
        self.excepcion_hasta = None
        self.save()

    def dar_de_baja(self):
        """Baja lógica: sale del catálogo, las reservas existentes se conservan."""
        self.activo = False
        self.save()

    def reactivar(self):
        """Vuelve a dejar la habitación activa."""
        self.activo = True
        self.save()


class Temporada(models.Model):
    """Período con un ajuste de precio en porcentaje (alta, baja, fin de semana largo)."""

    nombre = models.CharField(max_length=60)
    desde = models.DateField()
    hasta = models.DateField(help_text="Último día de la temporada, inclusive.")
    ajuste = models.SmallIntegerField(
        "ajuste de precio (%)",
        validators=[
            MinValueValidator(-50, "El ajuste no puede bajar más de 50 %%."),
            MaxValueValidator(200, "El ajuste no puede subir más de 200 %%."),
        ],
        help_text="Positivo sube el precio, negativo lo baja.",
    )

    class Meta:
        verbose_name = "temporada"
        verbose_name_plural = "temporadas"
        ordering = ["desde"]

    def __str__(self):
        return f"{self.nombre} ({self.ajuste:+d} %)"

    def clean(self):
        """La temporada no puede terminar antes de empezar."""
        if self.desde and self.hasta and self.hasta < self.desde:
            raise ValidationError({"hasta": "La fecha final no puede ser anterior a la inicial."})

    @property
    def dias(self):
        """Cantidad de días de la temporada, con el último incluido."""
        return (self.hasta - self.desde).days + 1

    @property
    def en_palabras(self):
        """El ajuste dicho para cualquiera: '25 % más caro', '15 % más barato' o 'Mismo precio'."""
        if self.ajuste > 0:
            return f"{self.ajuste} % más caro"
        if self.ajuste < 0:
            return f"{-self.ajuste} % más barato"
        return "Mismo precio"


class FotoHabitacion(models.Model):
    """Foto extra de la galería de una habitación (la principal sigue en Habitacion.foto)."""

    habitacion = models.ForeignKey(
        Habitacion, on_delete=models.CASCADE, related_name="fotos"
    )
    foto = models.ImageField(upload_to="habitaciones/", validators=[validar_tamano_foto])
    orden = models.PositiveSmallIntegerField(default=1)

    class Meta:
        verbose_name = "foto de habitación"
        verbose_name_plural = "fotos de habitación"
        ordering = ["orden", "pk"]

    def __str__(self):
        return f"Foto {self.orden} de la habitación {self.habitacion.numero}"
