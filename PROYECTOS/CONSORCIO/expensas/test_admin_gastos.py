from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import Expensa, Gasto, ItemExpensa


def datos_del_admin(respuesta):
    """
    Arma el POST que mandaría el navegador desde una pantalla de edición del admin:
    los valores actuales del formulario principal y de cada inline (con su
    "management form"). Los tests después cambian lo que quieren probar.
    """
    datos = {}

    def agregar(form):
        for campo in form:
            valor = campo.value()
            if isinstance(valor, bool):
                if valor:
                    datos[campo.html_name] = 'on'   # un checkbox destildado no se manda
            elif valor is not None:
                datos[campo.html_name] = valor

    agregar(respuesta.context['adminform'].form)
    for inline in respuesta.context['inline_admin_formsets']:
        agregar(inline.formset.management_form)
        for form in inline.formset.forms:
            agregar(form)
    return datos


class AdminTestCase(TestCase):
    """
    Superusuario logueado. Tres unidades:
    - 0 A (50%): expensa de 03/2026 CON detalle (impaga) y una de 02/2026 pagada.
    - 1 A (50%): expensa de 03/2026 con detalle, pagada.
    """

    def setUp(self):
        self.client.force_login(User.objects.create_superuser('admin', 'admin@mail.com', 'clave'))
        self.titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.otro = Propietario.objects.create(nombre='Beto', dni='28333444', email='b@b.com')
        self.unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=50, titular=self.titular)
        self.unidad2 = Unidad.objects.create(piso=1, depto='A', porcentaje=50, titular=self.titular)
        self.gasto = Gasto.objects.create(mes=3, anio=2026, categoria='agua', monto=Decimal('1000'))
        servicios.generar_expensas_del_mes(3, 2026)
        self.con_detalle = self.unidad.expensas.get(mes=3)
        self.pagada_con_detalle = self.unidad2.expensas.get(mes=3)
        servicios.registrar_pago(self.pagada_con_detalle)
        self.pagada = Expensa.objects.create(unidad=self.unidad, mes=2, anio=2026, monto=Decimal('900'),
                                             pagada=True, fecha_pago=date(2026, 2, 10))
        self.impaga_manual = Expensa.objects.create(unidad=self.unidad, mes=1, anio=2026, monto=Decimal('100'))

    def url_expensa(self, expensa):
        return reverse('admin:expensas_expensa_change', args=[expensa.pk])

    def editar_expensa(self, expensa, **cambios):
        url = self.url_expensa(expensa)
        datos = datos_del_admin(self.client.get(url))
        for campo, valor in cambios.items():
            if valor is None:
                datos.pop(campo, None)        # p. ej. destildar "pagada"
            else:
                datos[campo] = valor
        return self.client.post(url, datos)

    def errores(self, respuesta):
        return respuesta.context['adminform'].form.non_field_errors()


class GastoAdminTests(AdminTestCase):
    def datos(self, **cambios):
        datos = {'mes': 3, 'anio': 2026, 'categoria': 'luz', 'descripcion': '', 'monto': '10'}
        datos.update(cambios)
        return datos

    def test_alta_en_periodo_abierto(self):
        respuesta = self.client.post(reverse('admin:expensas_gasto_add'), self.datos(mes=4))
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(Gasto.objects.filter(mes=4).exists())

    def test_otros_sin_descripcion_falla(self):
        respuesta = self.client.post(reverse('admin:expensas_gasto_add'), self.datos(mes=4, categoria='otros'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('descripcion', respuesta.context['adminform'].form.errors)

    def test_alta_en_periodo_emitido_es_mensaje_y_no_crea(self):
        respuesta = self.client.post(reverse('admin:expensas_gasto_add'), self.datos())
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('ya se generaron', self.errores(respuesta)[0])
        self.assertEqual(Gasto.objects.count(), 1)

    def test_edicion_en_periodo_emitido_es_mensaje_y_no_cambia(self):
        url = reverse('admin:expensas_gasto_change', args=[self.gasto.pk])
        respuesta = self.client.post(url, self.datos(categoria='agua', monto='1'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('ya se generaron', self.errores(respuesta)[0])
        self.gasto.refresh_from_db()
        self.assertEqual(self.gasto.monto, Decimal('1000'))

    def test_no_se_saca_un_gasto_de_un_periodo_emitido(self):
        url = reverse('admin:expensas_gasto_change', args=[self.gasto.pk])
        respuesta = self.client.post(url, self.datos(mes=5, categoria='agua', monto='1000'))
        self.assertEqual(respuesta.status_code, 200)
        self.gasto.refresh_from_db()
        self.assertEqual(self.gasto.mes, 3)

    def test_borrar_en_periodo_emitido_esta_prohibido(self):
        url = reverse('admin:expensas_gasto_delete', args=[self.gasto.pk])
        self.assertEqual(self.client.post(url, {'post': 'yes'}).status_code, 403)
        self.assertTrue(Gasto.objects.filter(pk=self.gasto.pk).exists())

    def test_borrar_en_periodo_abierto(self):
        abierto = Gasto.objects.create(mes=4, anio=2026, categoria='luz', monto=1)
        self.client.post(reverse('admin:expensas_gasto_delete', args=[abierto.pk]), {'post': 'yes'})
        self.assertFalse(Gasto.objects.filter(pk=abierto.pk).exists())

    def test_sin_borrado_masivo(self):
        respuesta = self.client.get(reverse('admin:expensas_gasto_changelist'))
        self.assertNotContains(respuesta, 'value="delete_selected"')
        respuesta = self.client.post(reverse('admin:expensas_gasto_changelist'), {
            'action': 'delete_selected', '_selected_action': [self.gasto.pk], 'post': 'yes',
        })
        self.assertTrue(Gasto.objects.filter(pk=self.gasto.pk).exists())


class ExpensaAdminTests(AdminTestCase):
    def test_pagada_no_se_edita(self):
        respuesta = self.editar_expensa(self.pagada, monto='1')
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('No se puede modificar una expensa pagada.', self.errores(respuesta))
        self.pagada.refresh_from_db()
        self.assertEqual(self.pagada.monto, Decimal('900'))

    def test_pagada_no_pasa_a_impaga(self):
        for expensa in (self.pagada, self.pagada_con_detalle):
            with self.subTest(expensa=str(expensa)):
                respuesta = self.editar_expensa(expensa, pagada=None, fecha_pago=None)
                self.assertEqual(respuesta.status_code, 200)
                expensa.refresh_from_db()
                self.assertTrue(expensa.pagada)
                self.assertIsNotNone(expensa.fecha_pago)

    def test_pagada_no_se_borra(self):
        for expensa in (self.pagada, self.pagada_con_detalle):
            with self.subTest(expensa=str(expensa)):
                url = reverse('admin:expensas_expensa_delete', args=[expensa.pk])
                self.assertEqual(self.client.post(url, {'post': 'yes'}).status_code, 403)
                self.assertTrue(Expensa.objects.filter(pk=expensa.pk).exists())

    def test_pagada_sin_cambios_se_puede_guardar(self):
        respuesta = self.editar_expensa(self.pagada)
        self.assertEqual(respuesta.status_code, 302)

    def test_con_detalle_no_cambia_unidad_periodo_ni_monto(self):
        cambios = [{'monto': '1'}, {'mes': 4}, {'anio': 2027}, {'unidad': self.unidad2.pk}]
        for cambio in cambios:
            with self.subTest(cambio=cambio):
                respuesta = self.editar_expensa(self.con_detalle, **cambio)
                self.assertEqual(respuesta.status_code, 200)
                self.assertIn('detalle de gastos', self.errores(respuesta)[0])
        self.con_detalle.refresh_from_db()
        self.assertEqual((self.con_detalle.unidad, self.con_detalle.mes, self.con_detalle.monto),
                         (self.unidad, 3, Decimal('500.00')))

    def test_impaga_con_detalle_se_puede_marcar_pagada(self):
        respuesta = self.editar_expensa(self.con_detalle, pagada='on', fecha_pago='2026-03-10')
        self.assertEqual(respuesta.status_code, 302)
        self.con_detalle.refresh_from_db()
        self.assertTrue(self.con_detalle.pagada)

    def test_impaga_manual_se_sigue_editando(self):
        self.assertEqual(self.editar_expensa(self.impaga_manual, monto='150').status_code, 302)
        self.impaga_manual.refresh_from_db()
        self.assertEqual(self.impaga_manual.monto, Decimal('150'))

    def test_impaga_con_detalle_se_borra_con_sus_items(self):
        url = reverse('admin:expensas_expensa_delete', args=[self.con_detalle.pk])
        self.assertEqual(self.client.post(url, {'post': 'yes'}).status_code, 302)
        self.assertFalse(ItemExpensa.objects.filter(expensa_id=self.con_detalle.pk).exists())

    def test_items_de_solo_lectura(self):
        respuesta = self.client.get(self.url_expensa(self.con_detalle))
        self.assertContains(respuesta, 'Detalle de gastos')
        self.assertNotContains(respuesta, 'name="items-0-monto"')
        self.assertNotContains(respuesta, 'items-0-DELETE')

    def test_acciones_sin_borrado_masivo_y_con_marcar_pagadas(self):
        respuesta = self.client.get(reverse('admin:expensas_expensa_changelist'))
        self.assertNotContains(respuesta, 'value="delete_selected"')
        self.assertContains(respuesta, 'value="marcar_como_pagadas"')
        self.client.post(reverse('admin:expensas_expensa_changelist'), {
            'action': 'delete_selected', '_selected_action': [self.impaga_manual.pk], 'post': 'yes',
        })
        self.assertTrue(Expensa.objects.filter(pk=self.impaga_manual.pk).exists())

    def test_marcar_como_pagadas_sigue_andando_con_detalle(self):
        self.client.post(reverse('admin:expensas_expensa_changelist'), {
            'action': 'marcar_como_pagadas', '_selected_action': [self.con_detalle.pk],
        })
        self.con_detalle.refresh_from_db()
        self.assertTrue(self.con_detalle.pagada)


class InlineDeUnidadTests(AdminTestCase):
    def url(self):
        return reverse('admin:unidades_unidad_change', args=[self.unidad.pk])

    def indice(self, datos, expensa):
        return next(k.split('-')[1] for k, v in datos.items()
                    if k.startswith('expensas-') and k.endswith('-id') and v == expensa.pk)

    def test_guardar_la_unidad_sin_tocar_las_expensas_funciona(self):
        datos = datos_del_admin(self.client.get(self.url()))
        datos['titular'] = self.otro.pk
        respuesta = self.client.post(self.url(), datos)
        self.assertEqual(respuesta.status_code, 302)
        self.unidad.refresh_from_db()
        self.assertEqual(self.unidad.titular, self.otro)

    def test_no_edita_una_pagada(self):
        datos = datos_del_admin(self.client.get(self.url()))
        datos[f'expensas-{self.indice(datos, self.pagada)}-monto'] = '1'
        respuesta = self.client.post(self.url(), datos)
        self.assertEqual(respuesta.status_code, 200)
        self.pagada.refresh_from_db()
        self.assertEqual(self.pagada.monto, Decimal('900'))

    def test_no_pasa_una_pagada_a_impaga(self):
        datos = datos_del_admin(self.client.get(self.url()))
        i = self.indice(datos, self.pagada)
        datos.pop(f'expensas-{i}-pagada')
        datos.pop(f'expensas-{i}-fecha_pago')
        self.assertEqual(self.client.post(self.url(), datos).status_code, 200)
        self.pagada.refresh_from_db()
        self.assertTrue(self.pagada.pagada)

    def test_no_cambia_el_monto_de_una_con_detalle(self):
        datos = datos_del_admin(self.client.get(self.url()))
        datos[f'expensas-{self.indice(datos, self.con_detalle)}-monto'] = '1'
        self.assertEqual(self.client.post(self.url(), datos).status_code, 200)
        self.con_detalle.refresh_from_db()
        self.assertEqual(self.con_detalle.monto, Decimal('500.00'))

    def test_no_borra_expensas_aunque_manden_delete(self):
        respuesta = self.client.get(self.url())
        self.assertNotContains(respuesta, 'expensas-0-DELETE')
        datos = datos_del_admin(respuesta)
        for expensa in (self.pagada, self.impaga_manual):
            datos[f'expensas-{self.indice(datos, expensa)}-DELETE'] = 'on'
        self.client.post(self.url(), datos)
        self.assertTrue(Expensa.objects.filter(pk=self.pagada.pk).exists())
        self.assertTrue(Expensa.objects.filter(pk=self.impaga_manual.pk).exists())
