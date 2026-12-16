from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from .models import Inscripcion
from .servicios import guardar_inscripcion, validar_reglas_inscripcion


class InscripcionAdminForm(forms.ModelForm):
    class Meta:
        model = Inscripcion
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        alumno = cleaned_data.get("alumno")
        curso = cleaned_data.get("curso")
        regularidad = cleaned_data.get("regularidad")

        if alumno is None or curso is None or regularidad is None:
            return cleaned_data

        try:
            validar_reglas_inscripcion(
                alumno=alumno,
                curso=curso,
                regularidad=regularidad,
                inscripcion=self.instance,
            )
        except ValidationError as exc:
            for campo, errores in exc.message_dict.items():
                self.add_error(campo, errores)

        return cleaned_data


@admin.register(Inscripcion)
class InscripcionAdmin(admin.ModelAdmin):
    form = InscripcionAdminForm
    list_display = ('alumno', 'curso', 'anio_lectivo', 'fecha_inscripcion', 'regularidad', 'nota_final')
    search_fields = ('alumno__nombre', 'alumno__apellido', 'curso__nombre')
    list_filter = ('regularidad', 'anio_lectivo')
    readonly_fields = ('id_inscripcion',)

    def save_model(self, request, obj, form, change):
        inscripcion = guardar_inscripcion(
            inscripcion=obj if change else None,
            alumno=obj.alumno,
            curso=obj.curso,
            fecha_inscripcion=obj.fecha_inscripcion,
            anio_lectivo=obj.anio_lectivo,
            regularidad=obj.regularidad,
            nota_final=obj.nota_final,
        )
        obj.pk = inscripcion.pk
