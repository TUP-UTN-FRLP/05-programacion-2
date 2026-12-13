"""
Pruebas de las vistas y plantillas de la app usuarios.

Verifican que cada página se muestre con su plantilla y que los botones
(alta, baja, registrar pago) produzcan el resultado esperado.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Cuota, Socio


class InicioViewTest(TestCase):

    def setUp(self):
        socio = Socio.objects.create(
            dni='40111222',
            nombre='Ana',
            apellido='Paz',
            email='ana@ejemplo.com',
            fecha_nacimiento=date(2000, 5, 1),
        )
        Cuota.objects.create(
            socio=socio,
            periodo='11/2026',
            monto=Decimal('25000'),
            fecha_vencimiento=timezone.localdate() - timedelta(days=5),
        )

    def test_inicio_usa_la_portada_y_la_base(self):
        respuesta = self.client.get(reverse('usuarios:inicio'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'index.html')
        self.assertTemplateUsed(respuesta, 'base.html')

    def test_inicio_muestra_el_resumen(self):
        respuesta = self.client.get(reverse('usuarios:inicio'))
        self.assertEqual(respuesta.context['total_socios'], 1)
        self.assertEqual(respuesta.context['cantidad_deudores'], 1)
        self.assertContains(respuesta, 'Socios con cuotas vencidas')


class SociosViewTest(TestCase):

    def setUp(self):
        self.socio = Socio.objects.create(
            dni='40111222',
            nombre='Ana',
            apellido='Paz',
            email='ana@ejemplo.com',
            fecha_nacimiento=date(2000, 5, 1),
        )
        Cuota.objects.create(
            socio=self.socio,
            periodo='12/2026',
            monto=Decimal('25000'),
            fecha_vencimiento=timezone.localdate() + timedelta(days=10),
        )

    def test_listado_muestra_los_socios(self):
        respuesta = self.client.get(reverse('usuarios:lista_socios'))
        self.assertTemplateUsed(respuesta, 'usuarios/lista_socios.html')
        self.assertContains(respuesta, 'Paz, Ana')

    def test_busqueda_sin_resultados_muestra_aviso(self):
        respuesta = self.client.get(reverse('usuarios:lista_socios'), {'q': 'Gomez'})
        self.assertContains(respuesta, 'Ningún socio coincide con')

    def test_detalle_muestra_datos_y_cuotas(self):
        respuesta = self.client.get(reverse('usuarios:detalle_socio', args=[self.socio.pk]))
        self.assertTemplateUsed(respuesta, 'usuarios/detalle_socio.html')
        self.assertContains(respuesta, '40111222')
        self.assertContains(respuesta, '12/2026')
        self.assertContains(respuesta, '$ 25.000,00')

    def test_alta_con_dni_invalido_muestra_el_error(self):
        datos = {
            'dni': 'abc',
            'nombre': 'Carla',
            'apellido': 'Ruiz',
            'email': 'carla@ejemplo.com',
            'fecha_nacimiento': '1999-03-10',
            'activo': 'on',
        }
        respuesta = self.client.post(reverse('usuarios:crear_socio'), datos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'text-danger')
        self.assertFalse(Socio.objects.filter(email='carla@ejemplo.com').exists())

    def test_alta_valida_vuelve_al_listado_con_mensaje(self):
        datos = {
            'dni': '41222333',
            'nombre': 'Carla',
            'apellido': 'Ruiz',
            'email': 'carla@ejemplo.com',
            'fecha_nacimiento': '1999-03-10',
            'activo': 'on',
        }
        respuesta = self.client.post(reverse('usuarios:crear_socio'), datos, follow=True)
        self.assertRedirects(respuesta, reverse('usuarios:lista_socios'))
        self.assertContains(respuesta, 'creado correctamente')

    def test_boton_de_baja_desactiva_al_socio(self):
        self.client.post(reverse('usuarios:cambiar_estado_socio', args=[self.socio.pk]))
        self.socio.refresh_from_db()
        self.assertFalse(self.socio.activo)

    def test_baja_no_se_puede_hacer_por_get(self):
        respuesta = self.client.get(reverse('usuarios:cambiar_estado_socio', args=[self.socio.pk]))
        self.assertEqual(respuesta.status_code, 405)


class CuotasViewTest(TestCase):

    def setUp(self):
        self.socio = Socio.objects.create(
            dni='40111222',
            nombre='Ana',
            apellido='Paz',
            email='ana@ejemplo.com',
            fecha_nacimiento=date(2000, 5, 1),
        )
        self.pendiente = Cuota.objects.create(
            socio=self.socio,
            periodo='11/2026',
            monto=Decimal('25000'),
            fecha_vencimiento=timezone.localdate() - timedelta(days=5),
        )
        Cuota.objects.create(
            socio=self.socio,
            periodo='10/2026',
            monto=Decimal('25000'),
            fecha_vencimiento=timezone.localdate() - timedelta(days=35),
            pagada=True,
            fecha_pago=timezone.localdate() - timedelta(days=40),
        )

    def test_filtro_pendientes_muestra_solo_las_impagas(self):
        respuesta = self.client.get(reverse('usuarios:lista_cuotas'), {'estado': 'pendientes'})
        self.assertTemplateUsed(respuesta, 'usuarios/lista_cuotas.html')
        self.assertContains(respuesta, '11/2026')
        self.assertNotContains(respuesta, '10/2026')

    def test_registrar_pago_marca_la_cuota_como_pagada(self):
        respuesta = self.client.post(reverse('usuarios:registrar_pago_cuota', args=[self.pendiente.pk]))
        self.assertRedirects(respuesta, reverse('usuarios:detalle_socio', args=[self.socio.pk]))
        self.pendiente.refresh_from_db()
        self.assertTrue(self.pendiente.pagada)

    def test_alta_de_cuota_preselecciona_el_socio(self):
        respuesta = self.client.get(reverse('usuarios:crear_cuota'), {'socio': self.socio.pk})
        self.assertTemplateUsed(respuesta, 'usuarios/form_cuota.html')
        self.assertContains(respuesta, f'value="{self.socio.pk}" selected')

    def test_cuota_repetida_muestra_el_aviso(self):
        datos = {
            'socio': self.socio.pk,
            'periodo': '11/2026',
            'monto': '25000',
            'fecha_vencimiento': '2026-12-20',
        }
        respuesta = self.client.post(reverse('usuarios:crear_cuota'), datos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'alert alert-danger')
        self.assertEqual(Cuota.objects.filter(socio=self.socio, periodo='11/2026').count(), 1)
