from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Curso, Profesores
from inscripciones.servicios import validar_cupo_actualizado


@admin.register(Profesores)
class ProfesorAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'apellido', 'DNI', 'legajo', 'mail')
    search_fields = ('nombre', 'apellido', 'DNI', 'mail')


class CursoAdminForm(forms.ModelForm):
    class Meta:
        model = Curso
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        cupo = cleaned_data.get("cupo")
        if self.instance.pk is not None and cupo is not None:
            try:
                validar_cupo_actualizado(
                    curso=self.instance,
                    cupo=cupo,
                )
            except ValidationError as exc:
                self.add_error("cupo", exc.message_dict["cupo"])
        return cleaned_data


@admin.register(Curso)
class CursoAdmin(admin.ModelAdmin):
    form = CursoAdminForm
    list_display = ('nombre', 'idioma', 'nivel', 'cupo', 'cuota_mensual', 'profesor') # noqa
    search_fields = ('nombre', 'idioma', 'nivel')
    list_filter = ('idioma', 'nivel')
    readonly_fields = ('id_curso',)

    def save_model(self, request, obj, form, change):
        with transaction.atomic():
            if change:
                validar_cupo_actualizado(curso=obj, cupo=obj.cupo)
            super().save_model(request, obj, form, change)
