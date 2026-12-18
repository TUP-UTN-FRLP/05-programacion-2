from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError

from mesas.models import Mesa
from platos.models import Plato

from .models import Pedido
from .servicios import validar_mesa


class PedidoAdminForm(forms.ModelForm):
    def clean_mesa(self):
        mesa = Mesa.objects.select_for_update().filter(pk=self.cleaned_data['mesa'].pk).first()
        validar_mesa(mesa)
        return mesa

    def clean_plato(self):
        plato = Plato.objects.select_for_update().filter(pk=self.cleaned_data['plato'].pk, activo=True).first()
        if plato is None:
            raise ValidationError('El plato ya no está disponible.')
        return plato

    def clean_estado(self):
        estado = self.cleaned_data['estado']
        if self.instance._state.adding:
            if estado != Pedido.Estado.PENDIENTE:
                raise ValidationError('Un pedido nuevo debe empezar en Pendiente.')
            return estado

        pedido = Pedido.objects.select_for_update().get(pk=self.instance.pk)
        if estado != pedido.estado and (
            pedido.estado == Pedido.Estado.ENTREGADO or estado != pedido.siguiente_estado()
        ):
            raise ValidationError('El pedido solo puede pasar al siguiente estado.')
        return estado


class PedidoAdmin(admin.ModelAdmin):
    form = PedidoAdminForm
    list_display = ['mesa', 'plato', 'cantidad', 'estado', 'creado']
    list_filter = ['estado']
    readonly_fields = ['creado', 'precio_unitario', 'indicaciones', 'extras', 'alergia_informada']

    def get_readonly_fields(self, request, obj=None):
        if obj is not None:
            return [*self.readonly_fields, 'mesa', 'plato']
        return self.readonly_fields

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == 'mesa':
            kwargs['queryset'] = Mesa.objects.filter(abierta=True, personas__gt=0, ocupada_desde__isnull=False)
        elif db_field.name == 'plato':
            kwargs['queryset'] = Plato.objects.filter(activo=True)
        return super().formfield_for_foreignkey(db_field, request, **kwargs)

    def save_model(self, request, obj, form, change):
        if not change:
            obj.ocupada_desde = obj.mesa.ocupada_desde
            obj.precio_unitario = obj.plato.precio
        super().save_model(request, obj, form, change)


admin.site.register(Pedido, PedidoAdmin)
