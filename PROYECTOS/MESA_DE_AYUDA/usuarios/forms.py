from django import forms
from django.contrib.auth.password_validation import validate_password

from mesaayuda.formularios import BootstrapFormMixin, ordenar_opciones, sin_acentos

from .models import Rol, Usuario


class UsuarioForm(BootstrapFormMixin, forms.ModelForm):
    """Alta y modificación de usuarios. En el alta la clave es obligatoria;
    al modificar, si se deja vacía se mantiene la actual."""

    clave1 = forms.CharField(label="Clave", widget=forms.PasswordInput, required=False)
    clave2 = forms.CharField(label="Repetir clave", widget=forms.PasswordInput, required=False)

    class Meta:
        model = Usuario
        fields = ["nombre", "legajo", "email", "rol"]
        labels = {"rol": "Rol / área"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["rol"].empty_label = "Elegí un rol…"
        ordenar_opciones(self.fields["rol"], lambda rol: (not rol.interno, sin_acentos(rol.nombre)))
        self.es_alta = self.instance.pk is None
        if self.es_alta:
            self.fields["clave1"].required = True
            self.fields["clave2"].required = True
        else:
            self.fields["clave1"].help_text = "Dejala vacía para no cambiarla."

    def clean(self):
        datos = super().clean()
        clave1, clave2 = datos.get("clave1"), datos.get("clave2")
        if clave1 or clave2:
            if clave1 != clave2:
                self.add_error("clave2", "Las claves no coinciden.")
            else:
                try:
                    validate_password(clave1)
                except forms.ValidationError as error:
                    self.add_error("clave1", error)
        return datos


class RolForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Rol
        fields = ["nombre", "interno", "descripcion"]
        labels = {"descripcion": "Descripción"}
        widgets = {"descripcion": forms.Textarea(attrs={"rows": 3})}
