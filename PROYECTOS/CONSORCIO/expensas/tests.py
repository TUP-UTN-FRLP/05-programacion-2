from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import Expensa, Gasto


def cargar_gastos(mes, anio, *montos):
    """Gastos del edificio del período: generar_expensas_del_mes usa su suma."""
    for monto in montos:
        Gasto.objects.create(mes=mes, anio=anio, categoria=Gasto.Categoria.AGUA, monto=Decimal(monto))


class GenerarExpensasDelMesTests(TestCase):
    def setUp(self):
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.u1 = Unidad.objects.create(piso=0, depto='A', porcentaje=Decimal('50'), titular=titular)
        self.u2 = Unidad.objects.create(piso=1, depto='A', porcentaje=Decimal('30'), titular=titular)
        self.u3 = Unidad.objects.create(piso=2, depto='A', porcentaje=Decimal('20'), titular=titular)

    def test_prorratea_segun_porcentaje(self):
        cargar_gastos(3, 2026, '60000', '40000')     # total del período: 100.000
        resultado = servicios.generar_expensas_del_mes(3, 2026)
        self.assertEqual(len(resultado.creadas), 3)
        montos = {e.unidad: e.monto for e in Expensa.objects.filter(mes=3, anio=2026)}
        self.assertEqual(montos[self.u1], Decimal('50000.00'))
        self.assertEqual(montos[self.u2], Decimal('30000.00'))
        self.assertEqual(montos[self.u3], Decimal('20000.00'))

    def test_las_expensas_nacen_impagas(self):
        cargar_gastos(3, 2026, '1000')
        servicios.generar_expensas_del_mes(3, 2026)
        self.assertFalse(Expensa.objects.filter(pagada=True).exists())

    def test_saltea_unidades_con_expensa_del_periodo_sin_pisarla(self):
        existente = servicios.crear_expensa(self.u1, 3, 2026, Decimal('1'))
        cargar_gastos(3, 2026, '100000')
        resultado = servicios.generar_expensas_del_mes(3, 2026)
        self.assertEqual(resultado.salteadas, [self.u1])
        self.assertEqual(len(resultado.creadas), 2)
        existente.refresh_from_db()
        self.assertEqual(existente.monto, Decimal('1.00'))

    def test_generar_dos_veces_no_duplica(self):
        cargar_gastos(3, 2026, '1000')
        servicios.generar_expensas_del_mes(3, 2026)
        resultado = servicios.generar_expensas_del_mes(3, 2026)
        self.assertEqual(resultado.creadas, [])
        self.assertEqual(Expensa.objects.count(), 3)

    def test_otro_periodo_no_cuenta_como_existente(self):
        cargar_gastos(3, 2026, '1000')
        cargar_gastos(4, 2026, '1000')
        servicios.generar_expensas_del_mes(3, 2026)
        resultado = servicios.generar_expensas_del_mes(4, 2026)
        self.assertEqual(len(resultado.creadas), 3)

    def test_unidad_con_porcentaje_cero_no_genera_expensa(self):
        self.u3.porcentaje = Decimal('0')
        self.u3.save()
        cargar_gastos(3, 2026, '1000')
        resultado = servicios.generar_expensas_del_mes(3, 2026)
        self.assertEqual(resultado.sin_porcentaje, [self.u3])
        self.assertFalse(self.u3.expensas.exists())

    def test_sin_gastos_es_error_y_no_crea_nada(self):
        # Antes: "gasto total 0 es error". Ahora el total sale de los gastos: el caso
        # equivalente es un período sin gastos (el monto 0 lo rechaza el propio Gasto).
        cargar_gastos(4, 2026, '1000')              # de OTRO período: no cuenta
        with self.assertRaisesMessage(ValidationError, 'No hay gastos cargados para 03/2026'):
            servicios.generar_expensas_del_mes(3, 2026)
        self.assertEqual(Expensa.objects.count(), 0)

    def test_si_una_falla_no_se_crea_ninguna(self):
        # Las dos primeras unidades se crean bien; la última (60%) supera el máximo
        # del campo monto (10 dígitos). La transacción tiene que deshacer las dos primeras.
        # (Un solo Gasto no puede pasar de 99.999.999,99: con dos se llega a ~200 millones.)
        Unidad.objects.filter(pk=self.u1.pk).update(porcentaje=Decimal('10'))
        Unidad.objects.filter(pk=self.u3.pk).update(porcentaje=Decimal('60'))
        cargar_gastos(3, 2026, '99999999.99', '99999999.99')
        with self.assertRaises(ValidationError):
            servicios.generar_expensas_del_mes(3, 2026)
        self.assertEqual(Expensa.objects.count(), 0)

    def test_calcular_monto_redondea_al_centavo(self):
        self.assertEqual(servicios.calcular_monto(Decimal('100'), Decimal('33.33')), Decimal('33.33'))
        self.assertEqual(servicios.calcular_monto(Decimal('0.05'), Decimal('50')), Decimal('0.03'))


class GenerarExpensasViewTests(TestCase):
    def setUp(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        Unidad.objects.create(piso=0, depto='A', porcentaje=Decimal('100'), titular=titular)
        self.url = reverse('expensas:generar')

    def test_get_muestra_formulario_y_suma_de_porcentajes(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context['suma_porcentajes'], Decimal('100'))

    def test_post_valido_genera_y_redirige(self):
        cargar_gastos(5, 2026, '1000', '500')
        respuesta = self.client.post(self.url, {'mes': 5, 'anio': 2026})
        self.assertRedirects(respuesta, reverse('expensas:lista'))
        self.assertEqual(Expensa.objects.get().monto, Decimal('1500.00'))

    def test_post_invalido_no_genera(self):
        respuesta = self.client.post(self.url, {'mes': 13, 'anio': 1999})
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context['form'].errors)
        self.assertEqual(Expensa.objects.count(), 0)


class EditarEliminarTestCase(TestCase):
    """Una expensa impaga y una pagada de la misma unidad; staff logueado."""

    def setUp(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))
        self.titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.unidad = Unidad.objects.create(piso=0, depto='A', porcentaje=50, titular=self.titular)
        self.otra_unidad = Unidad.objects.create(piso=1, depto='A', porcentaje=50, titular=self.titular)
        self.impaga = Expensa.objects.create(unidad=self.unidad, mes=3, anio=2026, monto=Decimal('1000'))
        self.pagada = Expensa.objects.create(
            unidad=self.unidad, mes=2, anio=2026, monto=Decimal('900'),
            pagada=True, fecha_pago=date(2026, 2, 10),
        )

    def datos(self, **cambios):
        datos = {'unidad': self.unidad.pk, 'mes': 3, 'anio': 2026, 'monto': '1000'}
        datos.update(cambios)
        return datos

    def mensajes(self, respuesta):
        return [str(m) for m in respuesta.context['messages']]


class EditarExpensaTests(EditarEliminarTestCase):
    def test_editar_impaga_cambia_el_monto(self):
        url = reverse('expensas:editar', args=[self.impaga.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        respuesta = self.client.post(url, self.datos(monto='1234.56'), follow=True)
        self.assertRedirects(respuesta, reverse('expensas:detalle', args=[self.impaga.pk]))
        self.assertIn('Expensa actualizada.', self.mensajes(respuesta))
        self.impaga.refresh_from_db()
        self.assertEqual(self.impaga.monto, Decimal('1234.56'))

    def test_editar_puede_cambiar_unidad_y_periodo(self):
        self.client.post(reverse('expensas:editar', args=[self.impaga.pk]),
                         self.datos(unidad=self.otra_unidad.pk, mes=4))
        self.impaga.refresh_from_db()
        self.assertEqual((self.impaga.unidad, self.impaga.mes), (self.otra_unidad, 4))

    def test_editar_sin_cambiar_el_periodo_no_choca_consigo_misma(self):
        respuesta = self.client.post(reverse('expensas:editar', args=[self.impaga.pk]),
                                     self.datos(monto='1500'))
        self.assertEqual(respuesta.status_code, 302)

    def test_editar_no_permite_cambiar_pagada_ni_fecha_de_pago(self):
        self.client.post(reverse('expensas:editar', args=[self.impaga.pk]),
                         self.datos(pagada='on', fecha_pago='2026-03-10'))
        self.impaga.refresh_from_db()
        self.assertFalse(self.impaga.pagada)
        self.assertIsNone(self.impaga.fecha_pago)

    def test_editar_a_un_periodo_duplicado_da_error_de_form(self):
        # mes 2 ya lo tiene la expensa pagada de la misma unidad
        respuesta = self.client.post(reverse('expensas:editar', args=[self.impaga.pk]),
                                     self.datos(mes=2))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context['form'].errors['mes'],
                         ['La unidad PB A ya tiene una expensa para 02/2026.'])
        self.assertEqual(len(respuesta.context['form'].non_field_errors()), 0)  # sin el genérico
        self.impaga.refresh_from_db()
        self.assertEqual(self.impaga.mes, 3)

    def test_editar_pagada_por_get_redirige_con_error(self):
        respuesta = self.client.get(reverse('expensas:editar', args=[self.pagada.pk]), follow=True)
        self.assertRedirects(respuesta, reverse('expensas:detalle', args=[self.pagada.pk]))
        self.assertIn('No se puede modificar una expensa pagada.', self.mensajes(respuesta))

    def test_editar_pagada_por_post_redirige_y_no_cambia_nada(self):
        respuesta = self.client.post(reverse('expensas:editar', args=[self.pagada.pk]),
                                     self.datos(mes=2, monto='1'), follow=True)
        self.assertRedirects(respuesta, reverse('expensas:detalle', args=[self.pagada.pk]))
        self.assertIn('No se puede modificar una expensa pagada.', self.mensajes(respuesta))
        self.pagada.refresh_from_db()
        self.assertEqual(self.pagada.monto, Decimal('900'))
        self.assertTrue(self.pagada.pagada)

    def test_alta_duplicada_tambien_muestra_el_mensaje_claro(self):
        respuesta = self.client.post(reverse('expensas:crear'), self.datos())
        self.assertIn('La unidad PB A ya tiene una expensa para 03/2026.',
                      respuesta.context['form'].errors['mes'])


class EliminarExpensaTests(EditarEliminarTestCase):
    def test_confirmacion_muestra_unidad_periodo_y_monto(self):
        respuesta = self.client.get(reverse('expensas:eliminar', args=[self.impaga.pk]))
        self.assertContains(respuesta, 'PB A')
        self.assertContains(respuesta, '03/2026')
        self.assertContains(respuesta, '$1.000,00')

    def test_eliminar_impaga(self):
        respuesta = self.client.post(reverse('expensas:eliminar', args=[self.impaga.pk]), follow=True)
        self.assertRedirects(respuesta, reverse('expensas:lista'))
        self.assertIn('Expensa eliminada.', self.mensajes(respuesta))
        self.assertFalse(Expensa.objects.filter(pk=self.impaga.pk).exists())

    def test_eliminar_pagada_por_get_redirige_con_error(self):
        respuesta = self.client.get(reverse('expensas:eliminar', args=[self.pagada.pk]), follow=True)
        self.assertRedirects(respuesta, reverse('expensas:detalle', args=[self.pagada.pk]))
        self.assertIn('No se puede modificar una expensa pagada.', self.mensajes(respuesta))

    def test_eliminar_pagada_por_post_redirige_y_no_borra(self):
        respuesta = self.client.post(reverse('expensas:eliminar', args=[self.pagada.pk]), follow=True)
        self.assertRedirects(respuesta, reverse('expensas:detalle', args=[self.pagada.pk]))
        self.assertIn('No se puede modificar una expensa pagada.', self.mensajes(respuesta))
        self.assertTrue(Expensa.objects.filter(pk=self.pagada.pk).exists())

    def test_servicio_no_elimina_una_pagada(self):
        with self.assertRaisesMessage(ValidationError, 'No se puede modificar una expensa pagada.'):
            servicios.eliminar_expensa(self.pagada)
        self.assertTrue(Expensa.objects.filter(pk=self.pagada.pk).exists())


class EditarEliminarPermisosTests(EditarEliminarTestCase):
    def urls(self):
        return [reverse(f'expensas:{accion}', args=[self.impaga.pk]) for accion in ('editar', 'eliminar')]

    def test_propietario_recibe_403(self):
        vecino = User.objects.create(username='ana')
        self.titular.usuario = vecino
        self.titular.save()
        self.client.force_login(vecino)
        for url in self.urls():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url, self.datos(monto='1')).status_code, 403)
        self.impaga.refresh_from_db()
        self.assertEqual(self.impaga.monto, Decimal('1000'))

    def test_sin_login_redirige_al_login(self):
        self.client.logout()
        for url in self.urls():
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")
        self.assertTrue(Expensa.objects.filter(pk=self.impaga.pk).exists())


class BotonesEditarEliminarTests(EditarEliminarTestCase):
    def test_detalle_de_impaga_muestra_los_botones(self):
        respuesta = self.client.get(reverse('expensas:detalle', args=[self.impaga.pk]))
        self.assertContains(respuesta, reverse('expensas:editar', args=[self.impaga.pk]))
        self.assertContains(respuesta, reverse('expensas:eliminar', args=[self.impaga.pk]))

    def test_detalle_de_pagada_no_muestra_los_botones(self):
        respuesta = self.client.get(reverse('expensas:detalle', args=[self.pagada.pk]))
        self.assertNotContains(respuesta, reverse('expensas:editar', args=[self.pagada.pk]))
        self.assertNotContains(respuesta, reverse('expensas:eliminar', args=[self.pagada.pk]))

    def test_listado_muestra_botones_solo_en_impagas(self):
        respuesta = self.client.get(reverse('expensas:lista'))
        self.assertContains(respuesta, reverse('expensas:editar', args=[self.impaga.pk]))
        self.assertContains(respuesta, reverse('expensas:eliminar', args=[self.impaga.pk]))
        self.assertNotContains(respuesta, reverse('expensas:editar', args=[self.pagada.pk]))
        self.assertNotContains(respuesta, reverse('expensas:eliminar', args=[self.pagada.pk]))
