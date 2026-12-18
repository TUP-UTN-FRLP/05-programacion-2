import json

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import (
    CommonPasswordValidator,
    MinimumLengthValidator,
    NumericPasswordValidator,
    UserAttributeSimilarityValidator,
    get_default_password_validators,
)
from django.forms.boundfield import BoundField

from .permisos import es_usuario_portal


class CampoBootstrap(BoundField):
    """
    Un campo que se dibuja con 'is-invalid' cuando tiene errores (borde rojo de
    Bootstrap). Django ya agrega aria-invalid y aria-describedby al id del error;
    acá se suma el id del checklist de contraseña, para los lectores de pantalla.
    """

    def build_widget_attrs(self, attrs, widget=None):
        attrs = super().build_widget_attrs(attrs, widget)
        if self.errors:
            widget = widget or self.field.widget
            clase = attrs.get('class', widget.attrs.get('class', ''))
            attrs['class'] = f'{clase} is-invalid'.strip()
        return attrs

    @property
    def aria_describedby(self):
        ids = super().aria_describedby
        if ids is not None and self.name == getattr(self.form, 'campo_checklist', None):
            ids = f'{ids} {self.auto_id}_checklist'.strip()
        return ids


class EstiloBootstrapMixin:
    """Aplica las clases de Bootstrap a todos los campos del formulario."""

    bound_field_class = CampoBootstrap

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            widget = campo.widget
            if isinstance(widget, forms.CheckboxInput):
                clase = 'form-check-input'
            elif isinstance(widget, forms.Select):
                clase = 'form-select'
            else:
                clase = 'form-control'
            widget.attrs['class'] = clase


class FormularioLogin(EstiloBootstrapMixin, AuthenticationForm):
    """
    El login de Django con el estilo del sitio y una regla más: solo entran usuarios
    staff, propietarios e inquilinos activos. Un usuario sin rol no llega a iniciar sesión.
    """

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)  # rechaza usuarios inactivos
        if not user.is_staff and not es_usuario_portal(user):
            raise forms.ValidationError(
                'Tu usuario no tiene acceso al sistema. Consultá con la administración.',
                code='sin_acceso',
            )


# ---------------------------------------------------------------------------
# Contraseña nueva: checklist en vivo con las MISMAS reglas del servidor
# ---------------------------------------------------------------------------

def reglas_de_contrasena(con_confirmacion=True):
    """
    Las reglas que se muestran salen de AUTH_PASSWORD_VALIDATORS (settings): si
    mañana se cambia el largo mínimo o se quita un validador, el checklist cambia
    solo. 'verificable' = False: el navegador no la puede chequear (la lista de
    contraseñas comunes está en el servidor).
    """
    reglas = {}
    for validador in get_default_password_validators():
        if isinstance(validador, MinimumLengthValidator):
            reglas['largo'] = {'texto': f'Tiene al menos {validador.min_length} caracteres',
                               'valor': validador.min_length}
        elif isinstance(validador, NumericPasswordValidator):
            reglas['numerico'] = {'texto': 'No es solo números'}
        elif isinstance(validador, UserAttributeSimilarityValidator):
            reglas['similitud'] = {'texto': 'No se parece a tu usuario, nombre o email'}
        elif isinstance(validador, CommonPasswordValidator):
            reglas['comun'] = {'texto': 'No es una contraseña muy común', 'verificable': False}
    if con_confirmacion:
        reglas['coincide'] = {'texto': 'Las dos contraseñas coinciden'}
    orden = ['largo', 'numerico', 'similitud', 'comun', 'coincide']
    return [
        {'clave': clave, 'verificable': True, **reglas[clave]}
        for clave in orden if clave in reglas
    ]


class ChecklistContrasenaMixin:
    """
    Le pasa al JS (static/js/contrasenas.js), con atributos data-* del widget, todo
    lo que necesita: dónde está la lista, cuál es el campo de confirmación, el largo
    mínimo y de qué campos (o valores) sacar el usuario y el email. El JS no adivina
    ids. El texto de ayuda de Django se reemplaza por el checklist.
    """
    campo_checklist = 'password1'
    campo_confirmacion = 'password2'
    campos_datos_usuario = ('username', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.reglas_contrasena = reglas_de_contrasena()
        self.fields[self.campo_checklist].help_text = ''
        self.fields[self.campo_confirmacion].help_text = ''

        attrs = self.fields[self.campo_checklist].widget.attrs
        attrs['data-checklist'] = f'{self.id_de_campo(self.campo_checklist)}_checklist'
        attrs['data-confirmacion'] = self.id_de_campo(self.campo_confirmacion)
        for regla in self.reglas_contrasena:
            if regla['clave'] == 'largo':
                attrs['data-largo-minimo'] = regla['valor']
        ids = [self.id_de_campo(nombre) for nombre in self.campos_datos_usuario if nombre in self.fields]
        if ids:
            attrs['data-campos-usuario'] = ' '.join(ids)
        valores = [valor for valor in self.datos_usuario_conocidos() if valor]
        if valores:
            attrs['data-valores-usuario'] = json.dumps(valores)

    def id_de_campo(self, nombre):
        """
        El id HTML del campo (respeta prefix y auto_id). No usa self[nombre]: ese
        BoundField queda cacheado con el help_text de ese momento, y un form hijo
        que lo cambie después de este __init__ no se vería reflejado.
        """
        return self.fields[nombre].get_bound_field(self, nombre).auto_id

    def datos_usuario_conocidos(self):
        """Usuario/email que no son campos del form (p. ej. al cambiar la contraseña)."""
        return []
