"""Crear el acceso al portal desde el admin de PersonaFisica.

Uso (en duenios/admin.py):

    class PersonaFisicaAdmin(AccesoPortalAdminMixin, admin.ModelAdmin): ...

Da dos caminos:
  * Al dar de alta a la persona: casilla "Crear acceso al portal".
  * Sobre personas ya cargadas: acción "Crear acceso al portal".
En los dos casos la clave temporal se muestra una sola vez en un mensaje.
"""
from django import forms
from django.contrib import admin, messages
from django.core.exceptions import ValidationError

from duenios.models import PersonaFisica
from duenios.validators import validar_dni

from .servicios import crear_acceso


def _es_dni(valor):
    try:
        validar_dni(valor)
    except ValidationError:
        return False
    return True


class PersonaFisicaAccesoForm(forms.ModelForm):
    crear_acceso = forms.BooleanField(
        required=False,
        label='Crear acceso al portal',
        help_text=(
            'Crea un usuario con el DNI y una contraseña temporal, que se muestra '
            'una sola vez al guardar. La persona tiene que cambiarla al ingresar.'
        ),
    )

    class Meta:
        model = PersonaFisica
        fields = '__all__'

    # Datos que, si se elige un usuario existente, se toman de él en vez de volver a tipearlos.
    DESDE_EL_USUARIO = ('apellido', 'nombre', 'dni', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre in self.DESDE_EL_USUARIO:
            if nombre in self.fields:
                self.fields[nombre].required = False  # se exige en clean(), según haya usuario o no
        if 'user' in self.fields:
            self.fields['user'].label = 'Usuario'
            self.fields['user'].help_text = (
                'Si elegís un usuario ya creado, el apellido, nombre, DNI y email que dejes '
                'vacíos se toman de él.'
            )

    def clean(self):
        cleaned_data = super().clean()
        usuario = cleaned_data.get('user')
        if cleaned_data.get('crear_acceso') and usuario:
            self.add_error('crear_acceso', 'Ya elegiste un usuario: destildá esta opción.')
        self._completar_desde_el_usuario(cleaned_data, usuario)
        return cleaned_data

    def _completar_desde_el_usuario(self, cleaned_data, usuario):
        datos_del_usuario = {}
        if usuario:
            datos_del_usuario = {
                'apellido': usuario.last_name,
                'nombre': usuario.first_name,
                'dni': usuario.username if _es_dni(usuario.username) else '',
                'email': usuario.email,
            }
        for nombre in self.DESDE_EL_USUARIO:
            if nombre in self.errors or cleaned_data.get(nombre):
                continue
            cleaned_data[nombre] = datos_del_usuario.get(nombre, '')
            if cleaned_data[nombre] or nombre == 'email':  # el email es opcional
                continue
            etiqueta = self.fields[nombre].label or nombre
            if usuario:
                self.add_error(nombre, f'El usuario elegido no tiene {etiqueta.lower()} cargado: completalo acá.')
            else:
                self.add_error(nombre, 'Este campo es obligatorio.')


class AccesoPortalAdminMixin:
    form = PersonaFisicaAccesoForm
    actions = ['crear_acceso_portal']

    def get_fieldsets(self, request, obj=None):
        fieldsets = list(super().get_fieldsets(request, obj))
        if obj is None:  # la casilla es para el alta; después se usa la acción
            fieldsets.append(('Acceso al portal', {'fields': ('crear_acceso',)}))
        return fieldsets

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if form.cleaned_data.get('crear_acceso'):
            self._crear_y_avisar(request, obj)

    @admin.action(description='Crear acceso al portal (usuario con el DNI)', permissions=['change'])
    def crear_acceso_portal(self, request, queryset):
        for persona in queryset:
            self._crear_y_avisar(request, persona)

    def _crear_y_avisar(self, request, persona):
        try:
            user, clave = crear_acceso(persona)
        except ValidationError as error:
            self.message_user(request, f'{persona}: {" ".join(error.messages)}', messages.ERROR)
            return
        if clave:
            self.message_user(
                request,
                f'Acceso creado para {persona}. Usuario: {user.username} · '
                f'Contraseña temporal: {clave} · Se muestra una sola vez; '
                f'la persona deberá cambiarla al ingresar.',
                messages.SUCCESS,
            )
        else:
            self.message_user(
                request,
                f'Se vinculó la cuenta que ya existía con el DNI {user.username} a {persona}. '
                f'No se modificó su contraseña.',
                messages.SUCCESS,
            )
