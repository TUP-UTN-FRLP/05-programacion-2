"""Validadores de campo de la app reservas."""

import os

from django.core.exceptions import ValidationError
from PIL import Image

COMPROBANTE_MAXIMO_MB = 5
# Extensión permitida -> formato real que tiene que tener el contenido
FORMATOS_POR_EXTENSION = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
    ".pdf": "PDF",
}


def validar_monto_positivo(valor):
    """Todo monto de dinero tiene que ser mayor que 0."""
    if valor is not None and valor <= 0:
        raise ValidationError("El monto tiene que ser mayor que 0.")


def validar_comprobante(archivo):
    """Comprobante de pago: foto o PDF de hasta 5 MB cuyo contenido coincide con su extensión.

    No alcanza con mirar el nombre: un archivo HTML renombrado a .jpg se rechaza
    porque el contenido real no es una imagen.
    """
    extension = os.path.splitext(archivo.name)[1].lower()
    if extension not in FORMATOS_POR_EXTENSION:
        raise ValidationError("El comprobante tiene que ser una foto (JPG, PNG o WEBP) o un PDF.")
    if archivo.size > COMPROBANTE_MAXIMO_MB * 1024 * 1024:
        raise ValidationError(f"El comprobante pesa más de {COMPROBANTE_MAXIMO_MB} MB. Subí uno más liviano.")
    archivo.seek(0)
    if extension == ".pdf":
        formato = "PDF" if archivo.read(5) == b"%PDF-" else None
    else:
        try:
            imagen = Image.open(archivo)
            formato = imagen.format
            imagen.verify()  # lee la imagen entera: falla si el archivo está roto o es otra cosa
        except Exception:  # Pillow lanza distintos errores según qué esté mal
            formato = None
    archivo.seek(0)  # dejar el archivo listo para guardarse
    if formato != FORMATOS_POR_EXTENSION[extension]:
        raise ValidationError(
            "Ese archivo no es una foto ni un PDF válido, o está dañado. "
            "Pedí el comprobante de nuevo o sacale una foto a la pantalla."
        )
