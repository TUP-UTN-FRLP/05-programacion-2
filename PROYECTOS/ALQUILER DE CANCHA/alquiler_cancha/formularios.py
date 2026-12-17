from django import forms


class EstiloBootstrapMixin:
    """Agrega las clases de Bootstrap a todos los campos del formulario.

    Así no repetimos class="form-control" en cada campo de cada formulario:
    si cambia el estilo, se cambia acá.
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
