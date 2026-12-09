from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm


class EstiloBootstrapMixin:
    """Agrega las clases de Bootstrap a todos los campos del formulario.
    """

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


def ayudar(form, ejemplos, tour=None):
    '''Pone el texto de ejemplo de cada campo y, si tiene, su paso del tour.'''
    for nombre, ejemplo in ejemplos.items():
        form.fields[nombre].widget.attrs['placeholder'] = ejemplo
    for nombre, texto in (tour or {}).items():
        form.fields[nombre].tour = texto


class IngresoForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].label = 'DNI o usuario'
        self.fields['password'].label = 'Contraseña'
        ayudar(self, {
            'username': 'Tu DNI o tu usuario',
            'password': 'Tu contraseña',
        })


class ClaveForm(PasswordChangeForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['old_password'].label = 'Contraseña actual'
        self.fields['new_password1'].label = 'Contraseña nueva'
        self.fields['new_password2'].label = 'Repetí la contraseña nueva'
        self.fields['new_password1'].help_text = (
            'Al menos 8 caracteres y que no sean solo números.'
        )
        self.fields['new_password2'].help_text = ''
        ayudar(self, {
            'old_password': 'La que usás ahora',
            'new_password1': 'Mínimo 8 caracteres, con letras',
            'new_password2': 'La misma de arriba',
        }, {'new_password1': 'No puede ser tu DNI ni una clave muy común.'})
