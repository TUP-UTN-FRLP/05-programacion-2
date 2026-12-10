"""Utilidades comunes para que los formularios usen las clases de Bootstrap."""

import unicodedata

from django import forms
from django.contrib.auth.forms import AuthenticationForm


class BootstrapFormMixin:
    """Agrega a cada campo la clase CSS de Bootstrap que le corresponde
    y marca con 'is-invalid' los campos que tienen errores."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            widget = campo.widget
            if isinstance(widget, forms.CheckboxInput):
                clase = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                clase = "form-select"
            else:
                clase = "form-control"
            widget.attrs["class"] = f"{widget.attrs.get('class', '')} {clase}".strip()

    def full_clean(self):
        super().full_clean()
        for nombre in self.errors:
            if nombre in self.fields:
                widget = self.fields[nombre].widget
                widget.attrs["class"] = f"{widget.attrs.get('class', '')} is-invalid".strip()


class IngresoForm(BootstrapFormMixin, AuthenticationForm):
    """Formulario de ingreso: se entra con el legajo y la clave."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Legajo"
        self.fields["password"].label = "Clave"
        self.error_messages["invalid_login"] = "Legajo o clave incorrectos."
        self.fields["username"].widget.attrs.update({"placeholder": "Ej.: 10234", "inputmode": "numeric"})
        self.fields["password"].widget.attrs["placeholder"] = "Tu clave"


def sin_acentos(texto):
    """Pasa a minúsculas y quita los acentos, para ordenar alfabéticamente ("Área" va con la "A")."""
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def ordenar_opciones(campo, clave):
    """Ordena las opciones de un ModelChoiceField con la función ``clave``, sin acentos."""
    vacia = [("", campo.empty_label)] if campo.empty_label is not None else []
    objetos = sorted(campo.queryset, key=clave)
    campo.choices = vacia + [(obj.pk, campo.label_from_instance(obj)) for obj in objetos]
