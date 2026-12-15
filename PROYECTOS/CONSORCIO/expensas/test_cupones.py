import re
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from inquilinos.models import Inquilino
from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import CuponPago, Expensa

CLAVE = 'clave-segura-123'
PENDIENTE, PAGADO, ANULADO = CuponPago.Estado.PENDIENTE, CuponPago.Estado.PAGADO, CuponPago.Estado.ANULADO


class CuponesTestCase(TestCase):
    """Ana (titular del 1° A, alquilado a Gastón) y Beto (titular del 7° Z)."""

    def setUp(self):
        self.user_ana = User.objects.create_user('ana', password=CLAVE)
        self.user_beto = User.objects.create_user('beto', password=CLAVE)
        self.user_gaston = User.objects.create_user('gaston', password=CLAVE)
        self.staff = User.objects.create_user('jefe', password=CLAVE, is_staff=True)
        ana = Propietario.objects.create(nombre='Ana García', dni='30111222', email='a@a.com',
                                         usuario=self.user_ana)
        beto = Propietario.objects.create(nombre='Beto Ruiz', dni='28333444', email='b@b.com',
                                          usuario=self.user_beto)
        self.u_ana = Unidad.objects.create(piso=1, depto='A', porcentaje=50, titular=ana)
        self.u_beto = Unidad.objects.create(piso=7, depto='Z', porcentaje=50, titular=beto)
        self.gaston = Inquilino.objects.create(usuario=self.user_gaston, unidad=self.u_ana,
                                               nombre='Gastón Ríos', dni='33444555', email='g@g.com')

        self.expensa = Expensa.objects.create(unidad=self.u_ana, mes=11, anio=2026, monto=Decimal('1500.50'))
        self.pagada = Expensa.objects.create(unidad=self.u_ana, mes=10, anio=2026, monto=1000,
                                             pagada=True, fecha_pago=timezone.localdate())
        self.ajena = Expensa.objects.create(unidad=self.u_beto, mes=11, anio=2026, monto=Decimal('98765.43'))

    def cupon(self, expensa=None, usuario=None):
        return servicios.generar_cupon(expensa or self.expensa, usuario or self.user_ana)

    def vencer(self, cupon):
        CuponPago.objects.filter(pk=cupon.pk).update(vence=timezone.now() - timedelta(minutes=1))
        cupon.refresh_from_db()


class GenerarCuponTests(CuponesTestCase):
    def test_genera_cupon_pendiente(self):
        cupon = self.cupon()
        self.assertRegex(cupon.codigo, r'^CS-\d{10}$')
        self.assertEqual(cupon.monto, Decimal('1500.50'))
        self.assertEqual(cupon.estado, PENDIENTE)
        self.assertEqual(cupon.generado_por, self.user_ana)
        self.assertEqual(cupon.vence - cupon.creado, timedelta(days=7))
        self.assertTrue(cupon.vigente)
        self.assertFalse(cupon.vencido)

    def test_expensa_pagada(self):
        with self.assertRaisesMessage(ValidationError, 'ya está pagada'):
            self.cupon(self.pagada)
        self.assertFalse(CuponPago.objects.exists())

    def test_reutiliza_el_vigente(self):
        primero = self.cupon()
        segundo = self.cupon(usuario=self.user_gaston)
        self.assertEqual(primero.pk, segundo.pk)
        self.assertEqual(self.expensa.cupones.count(), 1)

    def test_reemplaza_el_vencido(self):
        viejo = self.cupon()
        self.vencer(viejo)
        self.assertTrue(viejo.vencido)
        self.assertFalse(viejo.vigente)
        nuevo = self.cupon()
        self.assertNotEqual(nuevo.pk, viejo.pk)
        viejo.refresh_from_db()
        self.assertEqual(viejo.estado, ANULADO)
        self.assertEqual(nuevo.estado, PENDIENTE)

    def test_el_monto_es_una_copia(self):
        cupon = self.cupon()
        Expensa.objects.filter(pk=self.expensa.pk).update(monto=1)
        cupon.refresh_from_db()
        self.assertEqual(cupon.monto, Decimal('1500.50'))

    def test_no_sobre_expensa_ajena_ni_staff(self):
        for usuario in (self.user_beto, self.staff):
            with self.subTest(usuario=usuario.username), self.assertRaises(PermissionDenied):
                self.cupon(usuario=usuario)

    def test_la_base_permite_un_solo_pendiente_por_expensa(self):
        self.cupon()
        with self.assertRaises(IntegrityError), transaction.atomic():
            CuponPago.objects.create(expensa=self.expensa, monto=1, codigo='CS-0000000000')


class PagarCuponTests(CuponesTestCase):
    def test_pagar_ok_marca_la_expensa_pagada_hoy(self):
        cupon = servicios.pagar_cupon(self.cupon(), self.user_gaston)
        self.assertEqual(cupon.estado, PAGADO)
        self.assertEqual(cupon.pagado_por, self.user_gaston)
        self.assertIsNotNone(cupon.pagado_en)
        self.expensa.refresh_from_db()
        self.assertTrue(self.expensa.pagada)
        self.assertEqual(self.expensa.fecha_pago, timezone.localdate())

    def assert_no_paga(self, cupon, mensaje):
        with self.assertRaisesMessage(ValidationError, mensaje):
            servicios.pagar_cupon(cupon, self.user_ana)

    def test_vencido(self):
        cupon = self.cupon()
        self.vencer(cupon)
        self.assert_no_paga(cupon, 'venció')
        self.expensa.refresh_from_db()
        self.assertFalse(self.expensa.pagada)
        cupon.refresh_from_db()
        self.assertEqual(cupon.estado, PENDIENTE)

    def test_ya_pagado(self):
        cupon = self.cupon()
        servicios.pagar_cupon(cupon, self.user_ana)
        self.assert_no_paga(cupon, 'ya fue pagado')

    def test_anulado(self):
        cupon = self.cupon()
        servicios.anular_cupones_pendientes(self.expensa)
        self.assert_no_paga(cupon, 'fue anulado')
        self.expensa.refresh_from_db()
        self.assertFalse(self.expensa.pagada)

    def test_no_paga_cupon_ajeno(self):
        cupon = self.cupon()
        with self.assertRaises(PermissionDenied):
            servicios.pagar_cupon(cupon, self.user_beto)
        cupon.refresh_from_db()
        self.assertEqual(cupon.estado, PENDIENTE)

    def test_es_atomico(self):
        # Si la expensa ya estaba pagada (registrar_pago falla), el cupón no queda pagado.
        cupon = self.cupon()
        Expensa.objects.filter(pk=self.expensa.pk).update(pagada=True, fecha_pago=timezone.localdate())
        with self.assertRaises(ValidationError):
            servicios.pagar_cupon(cupon, self.user_ana)
        cupon.refresh_from_db()
        self.assertEqual(cupon.estado, PENDIENTE)
        self.assertIsNone(cupon.pagado_por)


class AdministracionAnulaCuponesTests(CuponesTestCase):
    def setUp(self):
        super().setUp()
        self.pendiente = self.cupon()
        self.client.force_login(self.staff)

    def assert_anulado(self):
        self.pendiente.refresh_from_db()
        self.assertEqual(self.pendiente.estado, ANULADO)

    def test_pago_manual_anula_los_pendientes(self):
        respuesta = self.client.post(reverse('expensas:pagar', args=[self.expensa.pk]))
        self.assertRedirects(respuesta, reverse('expensas:detalle', args=[self.expensa.pk]))
        self.assert_anulado()
        with self.assertRaisesMessage(ValidationError, 'fue anulado'):
            servicios.pagar_cupon(self.pendiente, self.user_ana)

    def test_accion_del_admin_anula_los_pendientes(self):
        self.client.force_login(User.objects.create_superuser('admin', 'ad@ad.com', CLAVE))
        self.client.post(reverse('admin:expensas_expensa_changelist'),
                         {'action': 'marcar_como_pagadas', '_selected_action': [self.expensa.pk]})
        self.assert_anulado()

    def test_editar_expensa_anula_el_cupon_pendiente(self):
        respuesta = self.client.post(reverse('expensas:editar', args=[self.expensa.pk]), {
            'unidad': self.u_ana.pk, 'mes': 11, 'anio': 2026, 'monto': '2000.00',
        })
        self.assertRedirects(respuesta, reverse('expensas:detalle', args=[self.expensa.pk]))
        self.assert_anulado()
        self.expensa.refresh_from_db()
        self.assertEqual(self.expensa.monto, Decimal('2000.00'))
        # Un cupón nuevo lleva el monto nuevo.
        self.assertEqual(self.cupon().monto, Decimal('2000.00'))

    def test_eliminar_expensa_con_cupones(self):
        self.vencer(self.pendiente)
        self.cupon()                                   # uno anulado y uno pendiente
        with self.assertRaises(ProtectedError):       # por qué el servicio los borra antes
            Expensa.objects.get(pk=self.expensa.pk).delete()
        respuesta = self.client.post(reverse('expensas:eliminar', args=[self.expensa.pk]))
        self.assertRedirects(respuesta, reverse('expensas:lista'))
        self.assertFalse(Expensa.objects.filter(pk=self.expensa.pk).exists())
        self.assertFalse(CuponPago.objects.exists())

    def test_admin_de_django_editar_anula(self):
        self.client.force_login(User.objects.create_superuser('admin', 'ad@ad.com', CLAVE))
        url = reverse('admin:expensas_expensa_change', args=[self.expensa.pk])
        respuesta = self.client.post(url, {
            'unidad': self.u_ana.pk, 'mes': 11, 'anio': 2026, 'monto': '1500.50',
            'pagada': 'on', 'fecha_pago': timezone.localdate().strftime('%d/%m/%Y'),
            'cupones-TOTAL_FORMS': 1, 'cupones-INITIAL_FORMS': 1,
            'cupones-MIN_NUM_FORMS': 0, 'cupones-MAX_NUM_FORMS': 1000,
            'cupones-0-id': self.pendiente.pk, 'cupones-0-expensa': self.expensa.pk,
            # Inline del detalle de gastos (de solo lectura; esta expensa no tiene ítems).
            'items-TOTAL_FORMS': 0, 'items-INITIAL_FORMS': 0,
            'items-MIN_NUM_FORMS': 0, 'items-MAX_NUM_FORMS': 1000,
        })
        self.assertEqual(respuesta.status_code, 302)
        self.assert_anulado()


class PortalCuponesTests(CuponesTestCase):
    def generar_por_post(self, expensa=None):
        return self.client.post(reverse('portal:generar_cupon', args=[(expensa or self.expensa).pk]))

    def test_detalle_muestra_el_boton(self):
        self.client.force_login(self.user_ana)
        respuesta = self.client.get(reverse('portal:mi_expensa', args=[self.expensa.pk]))
        self.assertContains(respuesta, 'Generar cupón de pago')
        self.assertContains(respuesta, reverse('portal:generar_cupon', args=[self.expensa.pk]))
        pagada = self.client.get(reverse('portal:mi_expensa', args=[self.pagada.pk]))
        self.assertNotContains(pagada, 'Generar cupón de pago')

    def test_propietario_genera_y_ve_el_cupon(self):
        self.client.force_login(self.user_ana)
        self.assertEqual(self.client.get(reverse('portal:generar_cupon', args=[self.expensa.pk])).status_code, 405)
        respuesta = self.generar_por_post()
        cupon = CuponPago.objects.get()
        self.assertRedirects(respuesta, reverse('portal:cupon', args=[cupon.pk]))
        pagina = self.client.get(reverse('portal:cupon', args=[cupon.pk]))
        self.assertContains(pagina, f'<p class="codigo-cupon">{cupon.codigo}</p>', html=True)
        self.assertContains(pagina, '$1.500,50')
        self.assertContains(pagina, 'Pagar ahora (simulado)')
        self.assertContains(pagina, 'Pago simulado.')
        self.assertContains(pagina, 'no-imprimir')
        # Apretar de nuevo lleva al mismo cupón; el detalle ahora ofrece verlo.
        self.assertRedirects(self.generar_por_post(), reverse('portal:cupon', args=[cupon.pk]))
        detalle = self.client.get(reverse('portal:mi_expensa', args=[self.expensa.pk]))
        self.assertContains(detalle, 'Ver cupón pendiente')

    def test_generar_sobre_expensa_pagada_muestra_error(self):
        self.client.force_login(self.user_ana)
        respuesta = self.generar_por_post(self.pagada)
        self.assertRedirects(respuesta, reverse('portal:mi_expensa', args=[self.pagada.pk]),
                             fetch_redirect_response=False)
        self.assertFalse(CuponPago.objects.exists())

    def test_inquilino_paga_y_el_detalle_lo_muestra(self):
        self.client.force_login(self.user_gaston)
        self.generar_por_post()
        cupon = CuponPago.objects.get()
        respuesta = self.client.post(reverse('portal:pagar_cupon', args=[cupon.pk]), follow=True)
        self.assertRedirects(respuesta, reverse('portal:mi_expensa', args=[self.expensa.pk]))
        self.assertContains(respuesta, 'Pago registrado')
        self.assertContains(respuesta, 'badge-pagada')
        self.assertContains(respuesta, 'Pagada por')
        self.assertContains(respuesta, 'Gastón Ríos')
        self.assertContains(respuesta, cupon.codigo)
        self.assertNotContains(respuesta, 'Generar cupón de pago')

    def test_pagar_dos_veces_muestra_error(self):
        self.client.force_login(self.user_ana)
        cupon = self.cupon()
        self.client.post(reverse('portal:pagar_cupon', args=[cupon.pk]))
        respuesta = self.client.post(reverse('portal:pagar_cupon', args=[cupon.pk]), follow=True)
        self.assertRedirects(respuesta, reverse('portal:cupon', args=[cupon.pk]))
        self.assertContains(respuesta, 'ya fue pagado')

    def test_pagar_cupon_vencido_desde_el_portal(self):
        self.client.force_login(self.user_ana)
        cupon = self.cupon()
        self.vencer(cupon)
        pagina = self.client.get(reverse('portal:cupon', args=[cupon.pk]))
        self.assertNotContains(pagina, 'Pagar ahora (simulado)')
        self.assertContains(pagina, 'Este cupón venció')
        respuesta = self.client.post(reverse('portal:pagar_cupon', args=[cupon.pk]), follow=True)
        self.assertContains(respuesta, 'El cupón venció')
        self.expensa.refresh_from_db()
        self.assertFalse(self.expensa.pagada)

    def test_404_sobre_lo_ajeno(self):
        cupon_beto = self.cupon(self.ajena, self.user_beto)
        for usuario in (self.user_ana, self.user_gaston):
            self.client.force_login(usuario)
            with self.subTest(usuario=usuario.username):
                self.assertEqual(self.generar_por_post(self.ajena).status_code, 404)
                self.assertEqual(self.client.get(reverse('portal:cupon', args=[cupon_beto.pk])).status_code, 404)
                self.assertEqual(self.client.post(reverse('portal:pagar_cupon', args=[cupon_beto.pk])).status_code, 404)
        cupon_beto.refresh_from_db()
        self.assertEqual(cupon_beto.estado, PENDIENTE)
        self.assertEqual(CuponPago.objects.count(), 1)

    def test_inquilino_dado_de_baja_no_puede(self):
        cupon = self.cupon()
        self.client.force_login(self.user_gaston)
        self.gaston.activo = False
        self.gaston.save()
        # Con el usuario todavía activo (p. ej. desactivado a mano en el admin): 403.
        self.assertEqual(self.client.get(reverse('portal:cupon', args=[cupon.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('portal:pagar_cupon', args=[cupon.pk])).status_code, 403)
        # Dado de baja por el servicio (usuario inactivo): su sesión ya no vale.
        self.user_gaston.is_active = False
        self.user_gaston.save()
        respuesta = self.client.post(reverse('portal:pagar_cupon', args=[cupon.pk]))
        self.assertRedirects(respuesta, reverse('login') + '?next=' + reverse('portal:pagar_cupon', args=[cupon.pk]))
        cupon.refresh_from_db()
        self.assertEqual(cupon.estado, PENDIENTE)

    def test_sin_login_va_al_login(self):
        cupon = self.cupon()
        pedidos = [
            (self.client.get, reverse('portal:cupon', args=[cupon.pk])),
            (self.client.post, reverse('portal:pagar_cupon', args=[cupon.pk])),
            (self.client.post, reverse('portal:generar_cupon', args=[self.expensa.pk])),
        ]
        for metodo, url in pedidos:
            with self.subTest(url=url):
                self.assertRedirects(metodo(url), reverse('login') + '?next=' + url)
        cupon.refresh_from_db()
        self.assertEqual(cupon.estado, PENDIENTE)

    def test_staff_no_usa_el_portal(self):
        cupon = self.cupon()
        self.client.force_login(self.staff)
        self.assertEqual(self.generar_por_post().status_code, 403)
        self.assertEqual(self.client.get(reverse('portal:cupon', args=[cupon.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse('portal:pagar_cupon', args=[cupon.pk])).status_code, 403)

    def test_badge_cupon_pendiente_en_mis_expensas(self):
        self.client.force_login(self.user_ana)
        self.assertNotContains(self.client.get(reverse('portal:mis_expensas')), 'Cupón pendiente')
        cupon = self.cupon()
        lista = self.client.get(reverse('portal:mis_expensas'))
        self.assertContains(lista, 'Cupón pendiente', count=1)
        marcadas = {e.pk: e.tiene_cupon_vigente for e in lista.context['expensas']}
        self.assertEqual(marcadas, {self.expensa.pk: True, self.pagada.pk: False})
        self.vencer(cupon)
        self.assertNotContains(self.client.get(reverse('portal:mis_expensas')), 'Cupón pendiente')


class CuponEnAdministracionTests(CuponesTestCase):
    def setUp(self):
        super().setUp()
        self.cupon_pagado = servicios.pagar_cupon(self.cupon(), self.user_gaston)
        self.client.force_login(self.staff)

    def test_aparece_pagada_en_el_listado(self):
        pagadas = self.client.get(reverse('expensas:lista') + '?estado=pagadas')
        self.assertIn(self.expensa, pagadas.context['object_list'])
        impagas = self.client.get(reverse('expensas:lista') + '?estado=impagas')
        self.assertNotIn(self.expensa, impagas.context['object_list'])

    def test_detalle_muestra_los_cupones(self):
        respuesta = self.client.get(reverse('expensas:detalle', args=[self.expensa.pk]))
        self.assertContains(respuesta, 'Cupones de pago')
        self.assertContains(respuesta, self.cupon_pagado.codigo)
        self.assertContains(respuesta, 'Ana García')          # generado por
        self.assertContains(respuesta, 'Gastón Ríos')         # pagado por
        self.assertContains(respuesta, 'badge-pagada')

    def test_detalle_sin_cupones(self):
        respuesta = self.client.get(reverse('expensas:detalle', args=[self.ajena.pk]))
        self.assertContains(respuesta, 'Sin cupones')

    def test_admin_de_django_solo_lectura(self):
        self.client.force_login(User.objects.create_superuser('admin', 'ad@ad.com', CLAVE))
        lista = self.client.get(reverse('admin:expensas_cuponpago_changelist') + '?estado__exact=pagado')
        self.assertContains(lista, self.cupon_pagado.codigo)
        for columna in ('codigo', 'expensa', 'monto', 'estado', 'pagado_por', 'pagado_en'):
            self.assertContains(lista, f'column-{columna}')
        buscar = self.client.get(reverse('admin:expensas_cuponpago_changelist') + '?q=CS-9')
        self.assertEqual(buscar.status_code, 200)
        self.assertEqual(self.client.get(reverse('admin:expensas_cuponpago_add')).status_code, 403)
        cambio = self.client.get(reverse('admin:expensas_cuponpago_change', args=[self.cupon_pagado.pk]))
        self.assertEqual(cambio.status_code, 200)               # se ve...
        self.assertNotContains(cambio, 'name="_save"')        # ...pero no se guarda
        self.assertEqual(
            self.client.post(reverse('admin:expensas_cuponpago_delete', args=[self.cupon_pagado.pk])).status_code,
            403,
        )

    def test_inline_en_la_expensa(self):
        self.client.force_login(User.objects.create_superuser('admin', 'ad@ad.com', CLAVE))
        respuesta = self.client.get(reverse('admin:expensas_expensa_change', args=[self.expensa.pk]))
        self.assertContains(respuesta, self.cupon_pagado.codigo)
        self.assertTrue(re.search(r'id="cupones-group"', respuesta.content.decode()))
