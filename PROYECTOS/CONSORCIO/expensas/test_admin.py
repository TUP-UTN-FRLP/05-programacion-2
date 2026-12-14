from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from propietarios.models import Propietario
from unidades.models import Unidad

from .models import Expensa


class AdminTestCase(TestCase):
    """Base: crea un superusuario logueado y una unidad con titular."""

    def setUp(self):
        self.admin = User.objects.create(username='admin', is_staff=True, is_superuser=True)
        self.client.force_login(self.admin)
        self.titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        self.unidad = Unidad.objects.create(
            piso=0, depto='A', porcentaje=Decimal('50'), titular=self.titular
        )


class MarcarComoPagadasTests(AdminTestCase):
    def setUp(self):
        super().setUp()
        self.impaga1 = Expensa.objects.create(unidad=self.unidad, mes=1, anio=2026, monto=100)
        self.impaga2 = Expensa.objects.create(unidad=self.unidad, mes=2, anio=2026, monto=100)
        self.pagada = Expensa.objects.create(
            unidad=self.unidad, mes=3, anio=2026, monto=100,
            pagada=True, fecha_pago=date(2026, 3, 10),
        )
        self.url = reverse('admin:expensas_expensa_changelist')

    def ejecutar(self, *expensas):
        return self.client.post(self.url, {
            'action': 'marcar_como_pagadas',
            '_selected_action': [e.pk for e in expensas],
        }, follow=True)

    def test_marca_impagas_con_fecha_de_hoy(self):
        self.ejecutar(self.impaga1, self.impaga2)
        for expensa in (self.impaga1, self.impaga2):
            expensa.refresh_from_db()
            self.assertTrue(expensa.pagada)
            self.assertEqual(expensa.fecha_pago, timezone.localdate())

    def test_no_modifica_las_ya_pagadas(self):
        self.ejecutar(self.pagada)
        self.pagada.refresh_from_db()
        self.assertEqual(self.pagada.fecha_pago, date(2026, 3, 10))

    def test_informa_cuantas_pago_y_cuantas_ya_estaban(self):
        respuesta = self.ejecutar(self.impaga1, self.impaga2, self.pagada)
        mensajes = [str(m) for m in respuesta.context['messages']]
        self.assertIn('Se registró el pago de 2 expensas.', mensajes)
        self.assertIn('1 ya estaban pagadas y no se modificaron.', mensajes)

    def test_no_toca_las_no_seleccionadas(self):
        self.ejecutar(self.impaga1)
        self.impaga2.refresh_from_db()
        self.assertFalse(self.impaga2.pagada)


class ListadosAdminTests(AdminTestCase):
    def test_changelists_cargan(self):
        Expensa.objects.create(unidad=self.unidad, mes=1, anio=2026, monto=100)
        for modelo in ('propietarios_propietario', 'unidades_unidad', 'expensas_expensa'):
            with self.subTest(modelo=modelo):
                respuesta = self.client.get(reverse(f'admin:{modelo}_changelist'))
                self.assertEqual(respuesta.status_code, 200)

    def test_unidad_muestra_deuda_en_el_listado(self):
        Expensa.objects.create(unidad=self.unidad, mes=1, anio=2026, monto=Decimal('123.45'))
        respuesta = self.client.get(reverse('admin:unidades_unidad_changelist'))
        self.assertContains(respuesta, '123')

    def test_propietario_muestra_cantidad_de_unidades(self):
        respuesta = self.client.get(reverse('admin:propietarios_propietario_changelist'))
        self.assertEqual(respuesta.context['cl'].result_list[0].cantidad, 1)

    def test_detalle_de_unidad_muestra_inline_de_expensas(self):
        respuesta = self.client.get(
            reverse('admin:unidades_unidad_change', args=[self.unidad.pk])
        )
        self.assertContains(respuesta, 'expensas-TOTAL_FORMS')


class MarcaAdminTests(AdminTestCase):
    def test_titulo_y_encabezado_de_consorcio_sur(self):
        respuesta = self.client.get(reverse('admin:index'))
        self.assertContains(respuesta, '<title>Panel de administración | Consorcio Sur</title>', html=True)
        self.assertContains(respuesta, 'Consorcio Sur · Administración')

    def test_link_ver_sitio_vuelve_al_panel(self):
        respuesta = self.client.get(reverse('admin:index'))
        self.assertContains(respuesta, f'<a href="{reverse("inicio")}">Ver sitio</a>', html=True)

    def test_usa_la_paleta_del_sitio(self):
        respuesta = self.client.get(reverse('admin:index'))
        self.assertContains(respuesta, '--primary: #0f4c5c')
        self.assertContains(respuesta, 'html[data-theme="dark"]')
