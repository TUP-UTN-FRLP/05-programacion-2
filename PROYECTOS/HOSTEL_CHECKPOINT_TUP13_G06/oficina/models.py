"""Modelos de oficina: personal, gastos, historial, caja y lo que se publica en la página (D-65, D-68, D-69, D-119, D-120)."""
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone

from habitaciones.models import Temporada
from habitaciones.precios import en_pesos

from .tematicas import OPCIONES, SIEMPRE, TEMATICAS
from .validaciones import normalizar_texto, validar_dni, validar_monto_positivo

# Palabras que no se pueden usar como categoría: los sueldos se calculan solos (D-85)
PALABRAS_DE_SUELDO = {"sueldo", "sueldos", "salario", "salarios"}


class Empleado(models.Model):
    """Una persona que trabaja en el hostel. Puede tener (o no) un usuario para entrar al sistema."""

    DUENIO = "duenio"
    RECEPCION = "recepcion"
    LIMPIEZA = "limpieza"
    MANTENIMIENTO = "mantenimiento"
    DESAYUNO = "desayuno"
    PUESTOS = [
        (DUENIO, "Dueño"),
        (RECEPCION, "Recepción"),
        (LIMPIEZA, "Limpieza"),
        (MANTENIMIENTO, "Mantenimiento"),
        (DESAYUNO, "Desayuno"),
    ]

    nombre = models.CharField("nombre y apellido", max_length=100)
    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name="empleado",
    )
    dni = models.CharField("DNI", max_length=8, unique=True, validators=[validar_dni])
    puesto = models.CharField(max_length=15, choices=PUESTOS)
    # El sueldo con el que entró. Los aumentos se cargan aparte, en CambioSueldo (D-84).
    sueldo_mensual = models.DecimalField(
        "sueldo al ingresar", max_digits=12, decimal_places=2, validators=[MinValueValidator(0)],
        help_text="El dueño puede no tener sueldo (0).",
    )
    fecha_ingreso = models.DateField("fecha de ingreso")
    fecha_egreso = models.DateField("fecha de egreso", null=True, blank=True)
    art = models.CharField("ART o seguro", max_length=80)
    poliza = models.CharField("número de póliza", max_length=40, blank=True)
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "empleado"
        verbose_name_plural = "empleados"
        ordering = ["nombre"]
        permissions = [
            ("ver_oficina", "Puede ver empleados, sueldos, gastos, números e historial"),
        ]

    def __str__(self):
        return f"{self.nombre} ({self.get_puesto_display()})"

    def clean(self):
        """Nombre con texto y fechas coherentes con el estado (activo / dado de baja)."""
        errores = {}
        self.nombre = (self.nombre or "").strip()
        if not self.nombre:
            errores["nombre"] = "Escribí el nombre y apellido."
        if self.fecha_ingreso and self.fecha_egreso and self.fecha_egreso < self.fecha_ingreso:
            errores["fecha_egreso"] = "El egreso no puede ser anterior al ingreso."
        elif self.activo and self.fecha_egreso:
            errores["fecha_egreso"] = "Quien trabaja hoy no puede tener fecha de egreso."
        elif not self.activo and not self.fecha_egreso:
            errores["fecha_egreso"] = "Indicá desde cuándo ya no trabaja."
        if self.pk and self.fecha_ingreso:
            anterior = self.cambios_sueldo.filter(desde__lt=self.fecha_ingreso).exists()
            if anterior:
                errores["fecha_ingreso"] = "Hay aumentos de sueldo anteriores a esa fecha. Elegí una fecha más temprana."
        if errores:
            raise ValidationError(errores)

    def get_absolute_url(self):
        return reverse("oficina:detalle_empleado", args=[self.pk])

    def sueldo_en(self, dia):
        """El sueldo por mes que cobraba ese día: el del último aumento hasta esa fecha."""
        vigente = self.sueldo_mensual
        for cambio in self.cambios_sueldo.all():  # vienen por fecha; sirve con prefetch_related
            if cambio.desde > dia:
                break
            vigente = cambio.sueldo
        return vigente

    @property
    def sueldo_actual(self):
        """El sueldo por mes de hoy."""
        return self.sueldo_en(timezone.localdate())

    def dar_de_baja(self, fecha=None):
        """Baja lógica: queda el historial, se anota el egreso (hoy si no se indica)."""
        self.activo = False
        self.fecha_egreso = fecha or timezone.localdate()
        self.full_clean()
        self.save()

    def reactivar(self):
        """Vuelve a trabajar: se borra el egreso."""
        self.activo = True
        self.fecha_egreso = None
        self.full_clean()
        self.save()

    @property
    def primer_nombre(self):
        """Primera palabra del nombre."""
        partes = self.nombre.split()
        return partes[0] if partes else ""

    @property
    def iniciales(self):
        """Hasta 2 letras para el círculo."""
        return "".join(p[0] for p in self.nombre.split()[:2]).upper()


class CambioSueldo(models.Model):
    """Un aumento (o cambio) de sueldo desde un día. El sueldo de un mes pasado no se toca (D-84)."""

    empleado = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="cambios_sueldo")
    desde = models.DateField("desde qué día")
    sueldo = models.DecimalField(
        "sueldo por mes", max_digits=12, decimal_places=2, validators=[MinValueValidator(0)],
    )
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "cambio de sueldo"
        verbose_name_plural = "cambios de sueldo"
        ordering = ["desde"]
        constraints = [
            models.UniqueConstraint(
                fields=["empleado", "desde"], name="un_cambio_de_sueldo_por_dia",
                violation_error_message="Ya hay un cambio de sueldo para ese día.",
            ),
        ]

    def __str__(self):
        return f"{self.empleado.nombre}: {en_pesos(self.sueldo)} desde el {self.desde:%d/%m/%Y}"

    def clean(self):
        """No se puede cambiar el sueldo de alguien antes de que entrara."""
        if self.empleado_id and self.desde and self.desde < self.empleado.fecha_ingreso:
            raise ValidationError({
                "desde": f"{self.empleado.primer_nombre} entró el {self.empleado.fecha_ingreso:%d/%m/%Y}. "
                         "Elegí esa fecha o una posterior."
            })


class CategoriaGasto(models.Model):
    """Para qué fue un gasto: Supermercado, Luz y gas, Mantenimiento…"""

    nombre = models.CharField(max_length=40, unique=True)

    class Meta:
        verbose_name = "categoría de gasto"
        verbose_name_plural = "categorías de gasto"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre}"

    def clean(self):
        """Junta los espacios, rechaza repetidas (sin mirar mayúsculas ni acentos) y la palabra "Sueldos"."""
        self.nombre = " ".join((self.nombre or "").split())
        if not self.nombre:
            raise ValidationError({"nombre": "Escribí el nombre de la categoría."})
        clave = normalizar_texto(self.nombre)
        if clave in PALABRAS_DE_SUELDO:
            raise ValidationError({
                "nombre": "Los sueldos se suman solos desde Empleados. No hace falta cargarlos acá."
            })
        for otra in CategoriaGasto.objects.exclude(pk=self.pk):
            if normalizar_texto(otra.nombre) == clave:
                raise ValidationError({"nombre": f"Ya existe la categoría «{otra.nombre}»."})


class Gasto(models.Model):
    """Plata que salió del hostel. No se borra: se anula, y queda a la vista (D-86)."""

    fecha = models.DateField(default=timezone.localdate)
    categoria = models.ForeignKey(
        CategoriaGasto, on_delete=models.PROTECT, related_name="gastos", verbose_name="categoría",
    )
    detalle = models.CharField(max_length=120, blank=True)
    monto = models.DecimalField(max_digits=12, decimal_places=2, validators=[validar_monto_positivo])
    anulado = models.BooleanField(default=False)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "gasto"
        verbose_name_plural = "gastos"
        ordering = ["-fecha", "-pk"]

    def __str__(self):
        return f"{en_pesos(self.monto)} en {self.categoria.nombre} ({self.fecha:%d/%m/%Y})"

    def clean(self):
        """Un gasto es algo que ya pasó: la fecha no puede ser futura."""
        self.detalle = " ".join((self.detalle or "").split())
        if self.fecha and self.fecha > timezone.localdate():
            raise ValidationError({"fecha": "La fecha no puede ser futura. Poné hoy o un día anterior."})

    def anular(self):
        """Lo marca como anulado (no se borra, queda la prueba). Si ya estaba anulado, avisa."""
        if self.anulado:
            raise ValidationError("Este gasto ya estaba anulado.")
        self.anulado = True
        self.full_clean()
        self.save()


class RegistroCambio(models.Model):
    """Una línea del historial: quién cargó, cambió o eliminó algo, y cuándo (D-88)."""

    ALTA = "alta"
    CAMBIO = "cambio"
    BORRADO = "borrado"
    ACCIONES = [(ALTA, "Cargó"), (CAMBIO, "Cambió"), (BORRADO, "Eliminó")]

    fecha = models.DateTimeField(auto_now_add=True)
    quien = models.CharField("quién", max_length=100)  # queda escrito aunque se borre el usuario
    accion = models.CharField("qué hizo", max_length=10, choices=ACCIONES)
    objeto = models.CharField("con qué", max_length=200)

    class Meta:
        verbose_name = "registro del historial"
        verbose_name_plural = "historial"
        ordering = ["-fecha", "-pk"]
        indexes = [models.Index(fields=["fecha"], name="historial_por_fecha")]

    def __str__(self):
        return self.frase

    @property
    def frase(self):
        """Una frase para el historial: Paula Quiroga cambió reserva: Ana Ruiz · Habitación 3."""
        return f"{self.quien} {self.get_accion_display().lower()} {self.objeto}"


class Actividad(models.Model):
    """Algo que el hostel organiza para quienes se alojan: asado, caminata, noche de juegos (D-97)."""

    nombre = models.CharField(max_length=80)
    descripcion = models.CharField("descripción", max_length=300, blank=True)
    dia = models.DateField("día", help_text="Si se repite, es el primer día.")
    hora = models.TimeField()
    lugar = models.CharField(max_length=80)
    precio = models.DecimalField(
        max_digits=10, decimal_places=2, default=0, validators=[MinValueValidator(0)],
        help_text="Por persona. Poné 0 si está incluida en la estadía.",
    )
    semanal = models.BooleanField("se repite todas las semanas", default=False)
    activa = models.BooleanField(default=True)  # baja lógica: se quita sin borrar

    class Meta:
        verbose_name = "actividad"
        verbose_name_plural = "actividades"
        ordering = ["dia", "hora"]

    def __str__(self):
        return f"{self.nombre}"

    def clean(self):
        """Nombre y lugar con texto; una actividad nueva de un solo día no puede ser del pasado."""
        errores = {}
        self.nombre = " ".join((self.nombre or "").split())
        self.lugar = " ".join((self.lugar or "").split())
        if not self.nombre:
            errores["nombre"] = "Escribí el nombre de la actividad."
        if not self.lugar:
            errores["lugar"] = "Escribí dónde se hace."
        if not self.semanal and self.dia and self.dia < timezone.localdate():
            # Una que ya pasó se puede corregir (el texto, por ejemplo), pero no llevar otra a un día pasado.
            if not Actividad.objects.filter(pk=self.pk, semanal=False, dia=self.dia).exists():
                errores["dia"] = "Ese día ya pasó. Elegí hoy o un día que viene."
        if errores:
            raise ValidationError(errores)

    @property
    def es_gratis(self):
        return self.precio == 0

    def proxima(self, desde=None):
        """La próxima fecha en que se hace, contando desde ese día (hoy si no se indica); None si ya pasó."""
        desde = desde or timezone.localdate()
        if not self.semanal:
            return self.dia if self.dia >= desde else None
        base = max(desde, self.dia)
        # Los días que faltan para que caiga el mismo día de la semana que `dia`
        faltan = (self.dia.weekday() - base.weekday()) % 7
        return base + timedelta(days=faltan)


class Promocion(models.Model):
    """Un descuento por fechas para ofrecer a quienes ya se alojaron (D-114).

    El precio no se calcula acá: al crearla se carga una Temporada con el precio más barato, que es
    de donde salen todos los precios. Por eso el descuento vale solo, en la página y en recepción.
    """

    nombre = models.CharField(max_length=40, help_text="Por ejemplo: Escapada de otoño.")
    descuento = models.PositiveSmallIntegerField(
        "descuento (%)",
        validators=[
            MinValueValidator(5, "El descuento mínimo es 5 %%."),
            MaxValueValidator(40, "El descuento máximo es 40 %%."),
        ],
    )
    desde = models.DateField("primera noche")
    hasta = models.DateField("última noche")
    mensaje = models.CharField(
        "mensaje (opcional)", max_length=200, blank=True,
        help_text="Una frase para sumar a lo que se manda. Las fechas, el descuento y el link van solos.",
    )
    # Vacía = la promoción se quitó (o alguien borró ese precio en "Precios por fechas")
    temporada = models.OneToOneField(
        Temporada, on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="promocion",
    )
    creada = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "promoción"
        verbose_name_plural = "promociones"
        ordering = ["-desde", "-pk"]

    def __str__(self):
        return f"{self.nombre} ({self.descuento} % menos)"

    def clean(self):
        """El nombre con texto, y las fechas en orden y de hoy en adelante."""
        errores = {}
        self.nombre = " ".join((self.nombre or "").split())
        self.mensaje = " ".join((self.mensaje or "").split())
        if not self.nombre:
            errores["nombre"] = "Ponele un nombre a la promoción."
        if self.desde and self.hasta and self.hasta < self.desde:
            errores["hasta"] = "La última noche no puede ser anterior a la primera."
        if self.pk is None and self.desde and self.desde < timezone.localdate():
            errores["desde"] = "Ese día ya pasó. Elegí hoy o un día que viene."
        if errores:
            raise ValidationError(errores)

    @property
    def vigente(self):
        """True si el precio sigue puesto y todavía no terminó."""
        return self.temporada_id is not None and self.hasta >= timezone.localdate()

    @property
    def estado(self):
        """En palabras: Activa, Terminada o Quitada."""
        if self.temporada_id is None:
            return "Quitada"
        return "Activa" if self.vigente else "Terminada"


class PaginaWeb(models.Model):
    """Lo que el personal puede cambiar de la portada: la temática, el título y el texto (D-119). Hay una sola."""

    tema = models.CharField("temática", max_length=12, choices=OPCIONES, default=SIEMPRE)
    hasta = models.DateField(
        "hasta qué día", null=True, blank=True,
        help_text="Después de ese día vuelve sola la portada de siempre. Vacío: queda hasta que la cambies.",
    )
    titulo = models.CharField(
        "título (opcional)", max_length=60, blank=True, help_text="Vacío: va el título de la temática.",
    )
    texto = models.CharField(
        "texto (opcional)", max_length=220, blank=True, help_text="Vacío: va el texto de la temática.",
    )

    class Meta:
        verbose_name = "portada de la página"
        verbose_name_plural = "portada de la página"

    def __str__(self):
        return f"Temática {self.get_tema_display()}"

    def clean(self):
        """El último día no puede haber pasado, salvo que ya estuviera guardado así."""
        self.titulo = " ".join((self.titulo or "").split())
        self.texto = " ".join((self.texto or "").split())
        if self.hasta and self.hasta < timezone.localdate():
            if not PaginaWeb.objects.filter(pk=self.pk, hasta=self.hasta).exists():
                raise ValidationError({"hasta": "Ese día ya pasó. Elegí hoy o un día que viene."})

    def save(self, *args, **kwargs):
        """Siempre es la misma fila: no puede haber dos portadas."""
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def actual(cls):
        """La portada guardada, o la de siempre si nadie la cambió."""
        return cls.objects.first() or cls()

    def para_mostrar(self):
        """La foto, el saludo y los textos que van hoy."""
        if self.hasta and self.hasta < timezone.localdate():
            return {"clave": SIEMPRE, **TEMATICAS[SIEMPRE]}
        tema = TEMATICAS[self.tema]
        return {
            **tema, "clave": self.tema, "titulo": self.titulo or tema["titulo"], "texto": self.texto or tema["texto"],
        }


class FechaEspecial(models.Model):
    """Una invitación para unos días: "Pasá la Navidad con nosotros" (D-119). Lleva al buscador con esas fechas."""

    titulo = models.CharField("título", max_length=60, help_text="Por ejemplo: Pasá la Navidad con nosotros.")
    texto = models.CharField("qué incluye", max_length=220, help_text="Por ejemplo: cena, brindis y desayuno especial.")
    ingreso = models.DateField("llegada")
    egreso = models.DateField("salida")
    activa = models.BooleanField(default=True)  # baja lógica: se quita sin borrar

    class Meta:
        verbose_name = "fecha especial"
        verbose_name_plural = "fechas especiales"
        ordering = ["ingreso", "pk"]

    def __str__(self):
        return f"{self.titulo} ({self.ingreso:%d/%m/%Y} al {self.egreso:%d/%m/%Y})"

    def clean(self):
        """Textos completos y fechas que se puedan reservar."""
        errores = {}
        self.titulo = " ".join((self.titulo or "").split())
        self.texto = " ".join((self.texto or "").split())
        if not self.titulo:
            errores["titulo"] = "Escribí el título."
        if not self.texto:
            errores["texto"] = "Contá qué incluye."
        if self.ingreso and self.egreso and self.egreso <= self.ingreso:
            errores["egreso"] = "La salida tiene que ser posterior a la llegada."
        if self.pk is None and self.ingreso and self.ingreso < timezone.localdate():
            errores["ingreso"] = "Ese día ya pasó. Elegí hoy o un día que viene."
        if errores:
            raise ValidationError(errores)

    @property
    def ya_paso(self):
        return self.ingreso < timezone.localdate()


class CierreCaja(models.Model):
    """El efectivo contado al final del día contra lo que se registró (D-120). Las transferencias no pasan por acá."""

    creado = models.DateTimeField("cerrada", auto_now_add=True)
    desde = models.DateTimeField()  # lo que entró desde acá es lo que se contó
    esperado = models.DecimalField("efectivo registrado", max_digits=12, decimal_places=2)
    contado = models.DecimalField(
        "efectivo contado", max_digits=12, decimal_places=2,
        validators=[MinValueValidator(0, "El monto no puede ser menor que 0.")],
    )
    nota = models.CharField(max_length=160, blank=True)
    quien = models.CharField("quién", max_length=100)  # queda escrito aunque se borre el usuario

    class Meta:
        verbose_name = "cierre de caja"
        verbose_name_plural = "cierres de caja"
        ordering = ["-creado", "-pk"]

    def __str__(self):
        return f"{en_pesos(self.contado)} en efectivo · {self.resultado}"

    def clean(self):
        """Si no coincide, hay que decir por qué: es lo que después se pregunta."""
        self.nota = " ".join((self.nota or "").split())
        if self.contado is not None and self.diferencia and not self.nota:
            raise ValidationError({"nota": f"{self.resultado}. Contá en pocas palabras por qué."})

    @property
    def diferencia(self):
        """Lo contado menos lo registrado: negativo si falta."""
        return self.contado - self.esperado

    @property
    def resultado(self):
        """En palabras: "Coincide", "Faltan $ 500" o "Sobran $ 500"."""
        if not self.diferencia:
            return "Coincide"
        return f"{'Faltan' if self.diferencia < 0 else 'Sobran'} {en_pesos(abs(self.diferencia))}"
