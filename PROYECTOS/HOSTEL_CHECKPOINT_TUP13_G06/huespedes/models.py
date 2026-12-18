from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse

from .mensajes import comparten_nombre
from .validaciones import (
    limpiar_documento, normalizar_telefono, para_comparar, telefono_legible, validar_documento,
)


class Huesped(models.Model):
    """Persona que se aloja en el hostel; se identifica por su documento."""

    nombre = models.CharField("nombre y apellido", max_length=100)
    documento = models.CharField(
        max_length=15,
        unique=True,
        null=True,
        blank=True,
        validators=[validar_documento],
        help_text="DNI o pasaporte, sin puntos ni espacios",
    )
    pais = models.CharField("país", max_length=60, blank=True)
    telefono = models.CharField("teléfono (WhatsApp)", max_length=25, blank=True, db_index=True)
    email = models.EmailField(blank=True)
    tiene_alergias = models.BooleanField("¿Tiene alergias / condición alimentaria?", default=False)
    alergias = models.CharField(
        "¿Cuál?", max_length=30, blank=True, help_text="En pocas palabras, hasta 30 letras."
    )
    activo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "huésped"
        verbose_name_plural = "huéspedes"
        ordering = ["nombre"]

    def __str__(self):
        if self.documento:
            return f"{self.nombre} ({self.documento})"
        return f"{self.nombre} ({telefono_legible(self.telefono)})"

    def clean(self):
        """Valida y normaliza: sin teléfono, documento y país son obligatorios."""
        errores = {}
        # El "obligatorio" del nombre lo informa Django; acá solo el caso "solo espacios".
        if self.nombre and not self.nombre.strip():
            errores["nombre"] = "Escribí el nombre y apellido."
        self.nombre = (self.nombre or "").strip()
        self.pais = (self.pais or "").strip()
        self.documento = (self.documento or "").strip().upper() or None  # vacío = None (unique)
        if self.telefono and self.telefono.strip():
            try:
                self.telefono = normalizar_telefono(self.telefono)
            except ValidationError as error:
                errores["telefono"] = error.messages
        else:
            self.telefono = ""
            if not self.documento:
                errores["documento"] = "Escribí el documento, o por lo menos un teléfono."
            if not self.pais:
                errores["pais"] = "Indicá el país."
        if self.tiene_alergias:
            self.alergias = self.alergias.strip()
            if not self.alergias:
                errores["alergias"] = "Contanos cuál, en pocas palabras."
        else:
            self.alergias = ""
        if errores:
            raise ValidationError(errores)

    @property
    def datos_incompletos(self):
        """True si todavía falta el documento o el país."""
        return not self.documento or not self.pais

    @property
    def telefono_para_mostrar(self):
        """El teléfono con espacios para leerlo."""
        return telefono_legible(self.telefono)

    @property
    def para_elegir(self):
        """Cómo se lo muestra para elegirlo: el nombre y algo que lo distinga de otro con el mismo nombre."""
        return f"{self.nombre} · {self.telefono_para_mostrar or self.documento}"

    @classmethod
    def buscar(cls, texto):
        """Huéspedes activos que coinciden con lo que se escribió: nombre, teléfono o documento (D-110).

        No importan los acentos, las mayúsculas ni el orden: tienen que estar todas las palabras.
        Si el texto es justo el nombre completo o la opción de la lista, devuelve solo a quienes se llaman así.
        """
        texto = para_comparar(texto)
        if not texto:
            return []
        activos = list(cls.objects.filter(activo=True))
        exactos = [h for h in activos if texto in (para_comparar(h.nombre), para_comparar(h.para_elegir))]
        if exactos:
            return exactos
        digitos = "".join(letra for letra in texto if letra.isdigit())
        if len(digitos) >= 6 and digitos == "".join(c for c in texto if c not in " +-()."):
            return [h for h in activos if digitos in h.telefono or digitos in (h.documento or "")]
        palabras = texto.split()
        return [
            h for h in activos
            if all(p in para_comparar(f"{h.nombre} {h.documento or ''}") for p in palabras)
        ]

    @classmethod
    def por_telefono(cls, nombre, telefono, documento="", pais=""):
        """El huésped con ese documento, o con ese teléfono y ese nombre; si no está, uno nuevo.

        Compara también el nombre porque una familia puede compartir el teléfono. Completa los datos
        que faltaban y, si estaba de baja (reservó y no pagó), lo reactiva: volvió a mandar sus datos.
        """
        telefono = normalizar_telefono(telefono)
        nombre = " ".join(nombre.split())
        documento = limpiar_documento(documento)
        huesped = cls.objects.filter(documento=documento).first() if documento else None
        if huesped and not comparten_nombre(huesped.nombre, nombre):
            raise ValidationError(f"El documento {documento} ya está cargado a nombre de {huesped.nombre}. Revisalo.")
        if huesped is None:
            for conocido in cls.objects.filter(telefono=telefono).order_by("-activo", "pk"):
                mismo_nombre = para_comparar(conocido.nombre) == para_comparar(nombre)
                if mismo_nombre and not (documento and conocido.documento):  # con otro documento es otra persona
                    huesped = conocido
                    break
        if huesped is None:
            huesped = cls(nombre=nombre, telefono=telefono)
        antes = (huesped.pk, huesped.telefono, huesped.documento, huesped.pais, huesped.activo)
        huesped.telefono = telefono
        huesped.documento = huesped.documento or documento or None
        huesped.pais = huesped.pais or pais.strip()
        huesped.activo = True
        if antes != (huesped.pk, huesped.telefono, huesped.documento, huesped.pais, True) or huesped.pk is None:
            huesped.full_clean()
            huesped.save()
        return huesped

    def get_absolute_url(self):
        """URL del detalle del huésped."""
        return reverse("huespedes:detalle_huesped", args=[self.pk])

    def dar_de_baja(self):
        """Baja lógica: el huésped se conserva con su historial."""
        self.activo = False
        self.save()

    def reactivar(self):
        """Vuelve a dejar activo al huésped."""
        self.activo = True
        self.save()
