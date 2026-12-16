from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from consorcio.permisos import unidades_visibles
from expensas.models import Expensa
from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import ALFABETO_CODIGO, LARGO_CODIGO, Inquilino, Invitacion

CLAVE = 'clave-segura-123'


class InquilinosTestCase(TestCase):
    """Ana es titular de dos unidades (1° A y 2° A); Beto, de una (7° Z)."""

    def setUp(self):
        self.user_ana = User.objects.create_user('ana', password=CLAVE)
        self.user_beto = User.objects.create_user('beto', password=CLAVE)
        self.staff = User.objects.create_user('jefe', password=CLAVE, is_staff=True)
        self.ana = Propietario.objects.create(nombre='Ana García', dni='30111222',
                                              email='a@a.com', usuario=self.user_ana)
        self.beto = Propietario.objects.create(nombre='Beto Ruiz', dni='28333444',
                                               email='b@b.com', usuario=self.user_beto)
        self.u1 = Unidad.objects.create(piso=1, depto='A', porcentaje=30, titular=self.ana)
        self.u2 = Unidad.objects.create(piso=2, depto='A', porcentaje=30, titular=self.ana)
        self.u_beto = Unidad.objects.create(piso=7, depto='Z', porcentaje=40, titular=self.beto)

        self.exp_u1 = Expensa.objects.create(unidad=self.u1, mes=11, anio=2026, monto=Decimal('1200.00'))
        self.exp_u2 = Expensa.objects.create(unidad=self.u2, mes=11, anio=2026, monto=Decimal('3333.33'))
        self.exp_beto = Expensa.objects.create(unidad=self.u_beto, mes=11, anio=2026, monto=Decimal('98765.43'))

    def datos(self, **cambios):
        datos = {
            'nombre': 'Gastón Ríos', 'dni': '33444555', 'email': 'g@g.com',
            'telefono': '221 555-0101', 'username': 'gaston', 'password': CLAVE,
        }
        datos.update(cambios)
        return datos

    def crear_inquilino(self, unidad=None, username='gaston', **cambios):
        """Alta por el camino real: invitación de la titular + registro."""
        unidad = unidad or self.u1
        invitacion = servicios.generar_invitacion(unidad, self.user_ana)
        return servicios.registrar_inquilino(invitacion.codigo, self.datos(username=username, **cambios))

    def formulario_registro(self, codigo, **cambios):
        datos = {
            'codigo': codigo, 'nombre': 'Gastón Ríos', 'dni': '33444555', 'email': 'g@g.com',
            'telefono': '', 'username': 'gaston', 'password1': CLAVE, 'password2': CLAVE,
        }
        datos.update(cambios)
        return datos


class GenerarInvitacionTests(InquilinosTestCase):
    def test_genera_codigo_valido_que_vence_en_7_dias(self):
        invitacion = servicios.generar_invitacion(self.u1, self.user_ana)
        self.assertEqual(len(invitacion.codigo), LARGO_CODIGO)
        self.assertTrue(set(invitacion.codigo) <= set(ALFABETO_CODIGO))
        for ambiguo in 'O0I1L':
            self.assertNotIn(ambiguo, ALFABETO_CODIGO)
        self.assertEqual(invitacion.vence - invitacion.creada, timedelta(days=7))
        self.assertEqual(invitacion.creada_por, self.user_ana)
        self.assertTrue(invitacion.vigente)

    def test_no_genera_si_la_unidad_ya_tiene_inquilino(self):
        self.crear_inquilino()
        with self.assertRaisesMessage(ValidationError, 'ya tiene un inquilino activo'):
            servicios.generar_invitacion(self.u1, self.user_ana)

    def test_regenerar_anula_la_anterior(self):
        vieja = servicios.generar_invitacion(self.u1, self.user_ana)
        nueva = servicios.generar_invitacion(self.u1, self.user_ana)
        self.assertNotEqual(vieja.codigo, nueva.codigo)
        self.assertFalse(Invitacion.objects.filter(pk=vieja.pk).exists())
        self.assertEqual(self.u1.invitaciones.count(), 1)
        with self.assertRaisesMessage(ValidationError, 'no existe'):
            servicios.registrar_inquilino(vieja.codigo, self.datos())

    def test_otro_propietario_no_puede_invitar_a_mi_unidad(self):
        with self.assertRaises(PermissionDenied):
            servicios.generar_invitacion(self.u1, self.user_beto)


class RegistroTests(InquilinosTestCase):
    def setUp(self):
        super().setUp()
        self.invitacion = servicios.generar_invitacion(self.u1, self.user_ana)

    def test_registro_ok_inicia_sesion_y_va_a_mi_cuenta(self):
        respuesta = self.client.post(reverse('registro'), self.formulario_registro(self.invitacion.codigo),
                                     follow=True)
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'))
        self.assertContains(respuesta, '¡Bienvenido/a, Gastón Ríos!')
        inquilino = Inquilino.objects.get()
        self.assertEqual(inquilino.unidad, self.u1)
        self.assertTrue(inquilino.activo)
        self.assertEqual(int(self.client.session['_auth_user_id']), inquilino.usuario.pk)
        self.invitacion.refresh_from_db()
        self.assertEqual(self.invitacion.usada_por, inquilino.usuario)
        self.assertFalse(self.invitacion.vigente)

    def test_acepta_el_codigo_en_minusculas_y_con_guion(self):
        codigo = self.invitacion.codigo.lower()
        codigo = f'{codigo[:4]}-{codigo[4:]}'
        respuesta = self.client.post(reverse('registro'), self.formulario_registro(codigo))
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'))

    def assert_rechaza(self, codigo, mensaje):
        respuesta = self.client.post(reverse('registro'), self.formulario_registro(codigo))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, mensaje)
        # Atómico: no quedó un usuario a medias ni sesión iniciada.
        self.assertFalse(User.objects.filter(username='gaston').exists())
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_codigo_inexistente(self):
        self.assert_rechaza('ZZZZ9999', 'El código de invitación no existe.')

    def test_codigo_vencido(self):
        Invitacion.objects.filter(pk=self.invitacion.pk).update(vence=timezone.now() - timedelta(minutes=1))
        self.assert_rechaza(self.invitacion.codigo, 'El código de invitación venció.')

    def test_codigo_usado(self):
        servicios.registrar_inquilino(self.invitacion.codigo, self.datos(username='primero'))
        self.assert_rechaza(self.invitacion.codigo, 'ya fue usado')

    def test_unidad_ocupada(self):
        # Un inquilino activo cargado por fuera (p. ej. desde el admin) con el código ya emitido.
        otro = User.objects.create_user('otro', password=CLAVE)
        Inquilino.objects.create(usuario=otro, unidad=self.u1, nombre='Otro', dni='22333444', email='o@o.com')
        self.assert_rechaza(self.invitacion.codigo, 'ya tiene un inquilino activo')

    def test_dni_invalido_no_consume_el_codigo(self):
        respuesta = self.client.post(reverse('registro'),
                                     self.formulario_registro(self.invitacion.codigo, dni='12'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Inquilino.objects.exists())
        self.invitacion.refresh_from_db()
        self.assertTrue(self.invitacion.vigente)

    def test_usuario_logueado_no_ve_el_registro(self):
        self.client.force_login(self.user_ana)
        self.assertRedirects(self.client.get(reverse('registro')), reverse('inicio'),
                             fetch_redirect_response=False)

    def test_login_muestra_el_link_de_registro(self):
        respuesta = self.client.get(reverse('login'))
        self.assertContains(respuesta, '¿Sos inquilino? Registrate con tu código')
        self.assertContains(respuesta, reverse('registro'))


class InquilinoEnElPortalTests(InquilinosTestCase):
    def setUp(self):
        super().setUp()
        self.inquilino = self.crear_inquilino(self.u1)

    def test_login_del_inquilino_va_a_mi_cuenta(self):
        respuesta = self.client.post(reverse('login'), {'username': 'gaston', 'password': CLAVE})
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'))

    def test_unidades_visibles_solo_la_suya(self):
        self.assertQuerySetEqual(unidades_visibles(self.inquilino.usuario), [self.u1])
        self.assertQuerySetEqual(unidades_visibles(self.user_ana), [self.u1, self.u2], ordered=False)
        self.assertFalse(unidades_visibles(self.staff).exists())

    def test_ve_solo_su_unidad_y_sus_expensas(self):
        self.client.force_login(self.inquilino.usuario)
        cuenta = self.client.get(reverse('portal:mi_cuenta'))
        self.assertContains(cuenta, 'Ana García')            # titular: solo el nombre
        self.assertNotContains(cuenta, 'a@a.com')            # ...sin sus datos de contacto
        self.assertContains(cuenta, '1.200,00')              # deuda de su unidad
        self.assertNotContains(cuenta, 'Mis inquilinos')
        self.assertNotContains(cuenta, '3.333,33')           # otra unidad de la misma titular

        lista = self.client.get(reverse('portal:mis_expensas'))
        self.assertEqual(list(lista.context['expensas']), [self.exp_u1])

    def test_404_en_expensa_ajena(self):
        self.client.force_login(self.inquilino.usuario)
        self.assertEqual(self.client.get(reverse('portal:mi_expensa', args=[self.exp_u1.pk])).status_code, 200)
        for ajena in (self.exp_u2, self.exp_beto):
            respuesta = self.client.get(reverse('portal:mi_expensa', args=[ajena.pk]))
            self.assertEqual(respuesta.status_code, 404)

    def test_403_en_administracion(self):
        self.client.force_login(self.inquilino.usuario)
        for url in (reverse('propietarios:lista'), reverse('unidades:lista'), reverse('expensas:lista'),
                    reverse('expensas:detalle', args=[self.exp_u1.pk])):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        # El panel lo manda a su portal, igual que a un propietario.
        self.assertRedirects(self.client.get(reverse('inicio')), reverse('portal:mi_cuenta'))

    def test_no_puede_invitar_ni_dar_de_baja(self):
        self.client.force_login(self.inquilino.usuario)
        respuesta = self.client.post(reverse('portal:generar_invitacion', args=[self.u2.pk]))
        self.assertEqual(respuesta.status_code, 403)
        respuesta = self.client.post(reverse('portal:baja_inquilino', args=[self.inquilino.pk]))
        self.assertEqual(respuesta.status_code, 403)
        self.inquilino.refresh_from_db()
        self.assertTrue(self.inquilino.activo)

    def test_staff_no_entra_al_portal(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('portal:mi_cuenta')).status_code, 403)


class PropietarioGestionaInquilinosTests(InquilinosTestCase):
    def test_mi_cuenta_muestra_la_tarjeta_y_el_boton(self):
        self.client.force_login(self.user_ana)
        respuesta = self.client.get(reverse('portal:mi_cuenta'))
        self.assertContains(respuesta, 'Mis inquilinos')
        self.assertContains(respuesta, 'Generar código de invitación')
        self.assertContains(respuesta, reverse('portal:generar_invitacion', args=[self.u1.pk]))

    def test_genera_el_codigo_por_post_y_lo_muestra(self):
        self.client.force_login(self.user_ana)
        url = reverse('portal:generar_invitacion', args=[self.u1.pk])
        self.assertEqual(self.client.get(url).status_code, 405)     # solo POST
        respuesta = self.client.post(url, follow=True)
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'))
        invitacion = Invitacion.objects.get(unidad=self.u1)
        self.assertContains(respuesta, invitacion.codigo)

    def test_no_genera_codigo_para_unidad_ajena(self):
        self.client.force_login(self.user_ana)
        respuesta = self.client.post(reverse('portal:generar_invitacion', args=[self.u_beto.pk]))
        self.assertEqual(respuesta.status_code, 404)
        self.assertFalse(Invitacion.objects.exists())

    def test_unidad_ocupada_muestra_error_y_no_genera(self):
        self.crear_inquilino(self.u1)
        self.client.force_login(self.user_ana)
        respuesta = self.client.post(reverse('portal:generar_invitacion', args=[self.u1.pk]), follow=True)
        self.assertContains(respuesta, 'ya tiene un inquilino activo')
        self.assertFalse(self.u1.invitaciones.filter(usada_por__isnull=True).exists())

    def test_da_de_baja_con_confirmacion(self):
        inquilino = self.crear_inquilino(self.u1)
        self.client.force_login(self.user_ana)
        cuenta = self.client.get(reverse('portal:mi_cuenta'))
        self.assertContains(cuenta, 'Gastón Ríos')
        self.assertContains(cuenta, 'g@g.com')
        url = reverse('portal:baja_inquilino', args=[inquilino.pk])
        confirmar = self.client.get(url)                     # pantalla de confirmación, no borra
        self.assertEqual(confirmar.status_code, 200)
        inquilino.refresh_from_db()
        self.assertTrue(inquilino.activo)

        respuesta = self.client.post(url)
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'))
        inquilino.refresh_from_db()
        self.assertFalse(inquilino.activo)
        self.assertFalse(inquilino.usuario.is_active)
        # La unidad queda libre para invitar a otro.
        self.assertTrue(servicios.generar_invitacion(self.u1, self.user_ana).vigente)

    def test_no_da_de_baja_inquilino_ajeno(self):
        inquilino = self.crear_inquilino(self.u1)
        self.client.force_login(self.user_beto)
        self.assertEqual(self.client.post(reverse('portal:baja_inquilino', args=[inquilino.pk])).status_code, 404)
        with self.assertRaises(PermissionDenied):
            servicios.dar_de_baja_inquilino(inquilino, self.user_beto)
        inquilino.refresh_from_db()
        self.assertTrue(inquilino.activo)

    def test_inquilino_dado_de_baja_no_puede_entrar(self):
        inquilino = self.crear_inquilino(self.u1)
        sesion = self.client_class()
        sesion.force_login(inquilino.usuario)
        servicios.dar_de_baja_inquilino(inquilino, self.user_ana)

        # La sesión que ya tenía abierta deja de valer...
        self.assertRedirects(sesion.get(reverse('portal:mi_cuenta')),
                             reverse('login') + '?next=' + reverse('portal:mi_cuenta'))
        # ...y no puede volver a iniciar sesión.
        respuesta = self.client.post(reverse('login'), {'username': 'gaston', 'password': CLAVE})
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_no_da_de_baja_dos_veces(self):
        inquilino = self.crear_inquilino(self.u1)
        servicios.dar_de_baja_inquilino(inquilino, self.user_ana)
        with self.assertRaisesMessage(ValidationError, 'ya está dado de baja'):
            servicios.dar_de_baja_inquilino(inquilino, self.user_ana)


class RestriccionUnInquilinoActivoTests(InquilinosTestCase):
    def test_la_base_rechaza_dos_inquilinos_activos(self):
        self.crear_inquilino(self.u1)
        otro = User.objects.create_user('otro', password=CLAVE)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Inquilino.objects.create(usuario=otro, unidad=self.u1, nombre='Otro', dni='22333444', email='o@o.com')

    def test_full_clean_da_mensaje_en_espanol(self):
        self.crear_inquilino(self.u1)
        otro = User.objects.create_user('otro', password=CLAVE)
        segundo = Inquilino(usuario=otro, unidad=self.u1, nombre='Otro', dni='22333444', email='o@o.com')
        with self.assertRaisesMessage(ValidationError, 'La unidad ya tiene un inquilino activo.'):
            segundo.full_clean()

    def test_inactivos_no_cuentan(self):
        viejo = self.crear_inquilino(self.u1)
        servicios.dar_de_baja_inquilino(viejo, self.user_ana)
        nuevo = self.crear_inquilino(self.u1, username='nuevo', dni='22333444')
        self.assertEqual(self.u1.inquilinos.count(), 2)
        self.assertEqual(servicios.inquilino_activo(self.u1), nuevo)

    def test_no_se_borra_una_unidad_con_inquilinos(self):
        self.crear_inquilino(self.u2)
        Expensa.objects.filter(unidad=self.u2).delete()
        self.client.force_login(self.staff)
        respuesta = self.client.post(reverse('unidades:eliminar', args=[self.u2.pk]), follow=True)
        self.assertContains(respuesta, 'No se puede eliminar')
        self.assertTrue(Unidad.objects.filter(pk=self.u2.pk).exists())


class AdminInquilinosTests(InquilinosTestCase):
    def setUp(self):
        super().setUp()
        self.inquilino = self.crear_inquilino(self.u1)
        self.admin = User.objects.create_superuser('admin', 'ad@ad.com', CLAVE)
        self.client.force_login(self.admin)

    def test_listados_y_filtro(self):
        respuesta = self.client.get(reverse('admin:inquilinos_inquilino_changelist') + '?activo__exact=1')
        self.assertContains(respuesta, 'Gastón Ríos')
        self.assertEqual(self.client.get(reverse('admin:inquilinos_invitacion_changelist')).status_code, 200)

    def test_codigo_de_invitacion_solo_lectura(self):
        invitacion = Invitacion.objects.get()
        respuesta = self.client.get(reverse('admin:inquilinos_invitacion_change', args=[invitacion.pk]))
        self.assertContains(respuesta, invitacion.codigo)
        self.assertNotContains(respuesta, 'name="codigo"')

    def test_inline_en_la_unidad(self):
        respuesta = self.client.get(reverse('admin:unidades_unidad_change', args=[self.u1.pk]))
        self.assertContains(respuesta, 'Gastón Ríos')
        self.assertContains(respuesta, 'inquilinos-TOTAL_FORMS')


class CargarDemoInquilinoTests(TestCase):
    def cargar(self, *args):
        salida = StringIO()
        call_command('cargar_demo', *args, stdout=salida)
        return salida.getvalue()

    def test_crea_a_gaston_y_puede_entrar(self):
        salida = self.cargar()
        gaston = Inquilino.objects.get(usuario__username='gaston')
        self.assertTrue(gaston.activo)
        self.assertIn('gaston', salida)
        respuesta = self.client.post(reverse('login'), {'username': 'gaston', 'password': 'consorcio123'})
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'))

    def test_idempotente_y_compatible_con_borrar(self):
        self.cargar()
        self.cargar()
        self.assertEqual(Inquilino.objects.count(), 1)
        self.cargar('--borrar')     # Inquilino.unidad es PROTECT: se borra antes que las unidades
        self.assertEqual(Inquilino.objects.count(), 1)
        self.assertEqual(User.objects.filter(username='gaston').count(), 1)

    def login_de_gaston(self):
        return self.client.post(reverse('login'), {'username': 'gaston', 'password': 'consorcio123'})

    def test_dado_de_baja_y_borrar_lo_vuelve_a_dejar_entrar(self):
        # Bug: después de --borrar el comando decía que gaston estaba listo, pero su
        # usuario seguía desactivado por la baja y no podía iniciar sesión.
        self.cargar()
        gaston = Inquilino.objects.get(usuario__username='gaston')
        servicios.dar_de_baja_inquilino(gaston, gaston.unidad.titular.usuario)
        self.assertEqual(self.login_de_gaston().status_code, 200)             # dado de baja: no entra
        self.cargar('--borrar')
        self.assertRedirects(self.login_de_gaston(), reverse('portal:mi_cuenta'))
        self.assertTrue(Inquilino.objects.get(usuario__username='gaston').activo)

    def test_sin_borrar_no_reactiva_a_un_dado_de_baja(self):
        self.cargar()
        gaston = Inquilino.objects.get(usuario__username='gaston')
        servicios.dar_de_baja_inquilino(gaston, gaston.unidad.titular.usuario)
        self.cargar()                                    # sin --borrar: la baja se respeta
        self.assertFalse(User.objects.get(username='gaston').is_active)
        self.assertEqual(self.login_de_gaston().status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_no_pisa_un_inquilino_existente(self):
        self.cargar()
        gaston = Inquilino.objects.get()
        unidad = gaston.unidad
        servicios.dar_de_baja_inquilino(gaston, User.objects.create_superuser('admin', 'a@a.com', CLAVE))
        otro = User.objects.create_user('otro', password=CLAVE)
        Inquilino.objects.create(usuario=otro, unidad=unidad, nombre='Otro', dni='22333444', email='o@o.com')
        self.cargar()
        self.assertEqual(servicios.inquilino_activo(unidad).usuario, otro)


class ReRegistroTests(InquilinosTestCase):
    """Un inquilino dado de baja vuelve a registrarse con su mismo usuario."""

    def setUp(self):
        super().setUp()
        self.viejo = self.crear_inquilino(self.u1)
        servicios.dar_de_baja_inquilino(self.viejo, self.user_ana)
        self.invitacion = servicios.generar_invitacion(self.u2, self.user_ana)

    def registrar(self, **cambios):
        return self.client.post(reverse('registro'), self.formulario_registro(self.invitacion.codigo, **cambios))

    def assert_usuario_en_uso(self, respuesta):
        self.assertEqual(respuesta.status_code, 200)
        self.assertFormError(respuesta.context['form'], 'username', 'Ese nombre de usuario ya está en uso.')
        self.assertNotIn('_auth_user_id', self.client.session)
        self.invitacion.refresh_from_db()
        self.assertTrue(self.invitacion.vigente)       # el código no se consumió

    def test_mismo_usuario_y_dni_en_otra_unidad(self):
        respuesta = self.registrar(email='nuevo@g.com', password1='otra-clave-456', password2='otra-clave-456')
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'))

        usuario = User.objects.get(username='gaston')
        self.assertEqual(usuario.pk, self.viejo.usuario.pk)        # el mismo User, no uno nuevo
        self.assertTrue(usuario.is_active)
        self.assertEqual(usuario.email, 'nuevo@g.com')
        self.assertTrue(usuario.check_password('otra-clave-456'))
        self.assertEqual(usuario.inquilinos.count(), 2)            # historial conservado
        self.assertEqual(usuario.inquilinos.filter(activo=True).get().unidad, self.u2)
        self.viejo.refresh_from_db()
        self.assertFalse(self.viejo.activo)
        self.assertQuerySetEqual(unidades_visibles(usuario), [self.u2])

        self.client.logout()
        login = self.client.post(reverse('login'), {'username': 'gaston', 'password': 'otra-clave-456'})
        self.assertRedirects(login, reverse('portal:mi_cuenta'))

    def test_mismo_usuario_en_la_misma_unidad(self):
        invitacion = servicios.generar_invitacion(self.u1, self.user_ana)
        nuevo = servicios.registrar_inquilino(invitacion.codigo, self.datos())
        self.assertEqual(nuevo.usuario, self.viejo.usuario)
        self.assertEqual(self.u1.inquilinos.count(), 2)

    def test_mismo_usuario_con_otro_dni(self):
        self.assert_usuario_en_uso(self.registrar(dni='22333444'))
        self.assertFalse(User.objects.get(username='gaston').is_active)
        self.assertEqual(Inquilino.objects.count(), 1)

    def test_el_servicio_tambien_lo_rechaza(self):
        with self.assertRaisesMessage(ValidationError, 'Ese nombre de usuario ya está en uso.'):
            servicios.registrar_inquilino(self.invitacion.codigo, self.datos(dni='22333444'))

    def test_usuario_activo_existente(self):
        User.objects.create_user('carla', password=CLAVE)
        self.assert_usuario_en_uso(self.registrar(username='carla'))
        self.assert_usuario_en_uso(self.registrar(username='CARLA'))   # sin distinguir mayúsculas

    def test_inquilino_activo_no_se_registra_otra_vez(self):
        # Un inquilino activo de otra unidad no puede "mudarse" con un código nuevo.
        invitacion_beto = servicios.generar_invitacion(self.u_beto, self.user_beto)
        servicios.registrar_inquilino(invitacion_beto.codigo, self.datos(username='activo', dni='22333444'))
        self.assert_usuario_en_uso(self.registrar(username='activo', dni='22333444'))

    def ex_inquilino(self, usuario, dni='33444555'):
        """Deja a `usuario` como si hubiera sido inquilino y lo hubieran dado de baja."""
        Inquilino.objects.create(usuario=usuario, unidad=self.u_beto, nombre='X', dni=dni,
                                 email='x@x.com', activo=False)
        usuario.is_active = False
        usuario.save()

    def test_usuario_de_un_propietario(self):
        self.ex_inquilino(self.user_beto)
        self.assert_usuario_en_uso(self.registrar(username='beto'))
        self.assertFalse(User.objects.get(username='beto').is_active)

    def test_usuario_staff(self):
        self.ex_inquilino(self.staff)
        self.assert_usuario_en_uso(self.registrar(username='jefe'))
        self.assertFalse(User.objects.get(username='jefe').is_active)

    def test_restriccion_un_inquilino_activo_por_usuario(self):
        usuario = User.objects.create_user('doble', password=CLAVE)
        Inquilino.objects.create(usuario=usuario, unidad=self.u2, nombre='D', dni='22333444', email='d@d.com')
        with self.assertRaises(IntegrityError), transaction.atomic():
            Inquilino.objects.create(usuario=usuario, unidad=self.u_beto, nombre='D', dni='22333444',
                                     email='d@d.com')


class InquilinoEnAdministracionTests(InquilinosTestCase):
    """Vistas de staff: el inquilino activo se ve; uno dado de baja, solo en el historial."""

    def setUp(self):
        super().setUp()
        self.viejo = self.crear_inquilino(self.u1, username='viejo', nombre='Vicente Viejo')
        servicios.dar_de_baja_inquilino(self.viejo, self.user_ana)
        self.actual = self.crear_inquilino(self.u1, username='actual', nombre='Alicia Actual',
                                           dni='22333444', telefono='221 444-1234')
        self.client.force_login(self.staff)

    def test_listado_de_unidades(self):
        respuesta = self.client.get(reverse('unidades:lista'))
        self.assertContains(respuesta, '<th class="d-none d-md-table-cell">Inquilino</th>', html=True)
        self.assertContains(respuesta, 'Alicia Actual')
        self.assertNotContains(respuesta, 'Vicente Viejo')
        self.assertContains(respuesta, '—')       # 2° A y 7° Z, sin inquilino

    def test_listado_sin_consultas_por_fila(self):
        for piso in range(3, 9):
            unidad = Unidad.objects.create(piso=piso, depto='A', porcentaje=0, titular=self.beto)
            servicios.registrar_inquilino(servicios.generar_invitacion(unidad, self.staff).codigo,
                                          self.datos(username=f'i{piso}', dni=f'2000000{piso}'))
        unidades = list(servicios.con_inquilino_activo(Unidad.objects.all()))
        with self.assertNumQueries(0):
            nombres = [u.inquilino_activo and u.inquilino_activo.nombre for u in unidades]
        self.assertEqual(nombres.count(None), 2)

    def test_tarjeta_en_el_detalle_de_la_unidad(self):
        respuesta = self.client.get(reverse('unidades:detalle', args=[self.u1.pk]))
        self.assertEqual(respuesta.context['inquilino_activo'], self.actual)
        self.assertEqual(list(respuesta.context['inquilinos_anteriores']), [self.viejo])
        self.assertContains(respuesta, 'Alicia Actual')
        self.assertContains(respuesta, '22333444')
        self.assertContains(respuesta, '221 444-1234')
        self.assertContains(respuesta, 'Inquilinos anteriores')
        self.assertContains(respuesta, 'Vicente Viejo')
        self.assertNotContains(respuesta, 'Sin inquilino')

    def test_unidad_sin_inquilino(self):
        respuesta = self.client.get(reverse('unidades:detalle', args=[self.u2.pk]))
        self.assertContains(respuesta, 'Sin inquilino')
        self.assertNotContains(respuesta, 'Inquilinos anteriores')

    def test_dado_de_baja_no_aparece_como_activo(self):
        servicios.dar_de_baja_inquilino(self.actual, self.staff)
        respuesta = self.client.get(reverse('unidades:detalle', args=[self.u1.pk]))
        self.assertIsNone(respuesta.context['inquilino_activo'])
        self.assertContains(respuesta, 'Sin inquilino')
        self.assertEqual(len(respuesta.context['inquilinos_anteriores']), 2)
        self.assertNotContains(self.client.get(reverse('unidades:lista')), 'Alicia Actual')

    def test_detalle_del_propietario(self):
        respuesta = self.client.get(reverse('propietarios:detalle', args=[self.ana.pk]))
        self.assertContains(respuesta, '<th>Inquilino</th>', html=True)
        self.assertContains(respuesta, 'Alicia Actual')
        self.assertNotContains(respuesta, 'Vicente Viejo')

    def test_panel_cuenta_las_unidades_alquiladas(self):
        respuesta = self.client.get(reverse('inicio'))
        self.assertEqual(respuesta.context['resumen'].unidades_alquiladas, 1)
        self.assertContains(respuesta, 'Unidades alquiladas: 1 de 3')
        servicios.registrar_inquilino(servicios.generar_invitacion(self.u2, self.user_ana).codigo,
                                      self.datos(username='otro', dni='20111222'))
        self.assertContains(self.client.get(reverse('inicio')), 'Unidades alquiladas: 2 de 3')
        servicios.dar_de_baja_inquilino(self.actual, self.staff)
        self.assertContains(self.client.get(reverse('inicio')), 'Unidades alquiladas: 1 de 3')

    def test_admin_de_django(self):
        admin = User.objects.create_superuser('admin', 'ad@ad.com', CLAVE)
        self.client.force_login(admin)
        unidades = self.client.get(reverse('admin:unidades_unidad_changelist'))
        self.assertContains(unidades, 'column-inquilino')
        self.assertContains(unidades, 'Alicia Actual')
        self.assertNotContains(unidades, 'Vicente Viejo')
        inquilinos = self.client.get(reverse('admin:inquilinos_inquilino_changelist'))
        for columna in ('usuario', 'unidad', 'activo', 'fecha_alta'):
            self.assertContains(inquilinos, f'column-{columna}')
