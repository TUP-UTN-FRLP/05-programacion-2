from django import forms
from PIL import Image, UnidentifiedImageError

from .models import Cancha, Deporte


class CanchaForm(forms.ModelForm):
    class Meta:
        model = Cancha
        fields = ["deporte", "tipo", "nombre", "imagen", "precio_hora", "estado"]
        labels = {
            "deporte": "Deporte",
            "tipo": "Tipo de cancha",
            "nombre": "Nombre",
            "imagen": "Fotografía",
            "precio_hora": "Precio por hora",
            "estado": "Estado",
        }
        widgets = {
            "imagen": forms.ClearableFileInput(
                attrs={"accept": ".jpg,.jpeg,.png,.webp", "class": "input-imagen"}
            ),
            "precio_hora": forms.NumberInput(
                attrs={"step": "0.01", "min": "0.01"}
            ),
        }

    def clean_imagen(self):
        imagen = self.cleaned_data.get("imagen")
        if not imagen:
            return imagen

        if imagen.size > 5 * 1024 * 1024:
            raise forms.ValidationError("La fotografía no puede superar los 5 MB.")

        try:
            imagen.seek(0)
            archivo = Image.open(imagen)
            archivo.verify()
            if archivo.format not in {"JPEG", "PNG", "WEBP"}:
                raise forms.ValidationError("Formato no permitido. Usá JPG, PNG o WEBP.")
            imagen.seek(0)
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise forms.ValidationError("El archivo seleccionado no es una imagen válida.") from exc
        return imagen


class DeporteForm(forms.ModelForm):
    class Meta:
        model = Deporte
        fields = ["nombre"]
        labels = {"nombre": "Nombre del deporte"}
        error_messages = {
            "nombre": {"required": "El nombre del deporte es obligatorio."},
        }
