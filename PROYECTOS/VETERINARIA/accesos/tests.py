import re
from datetime import date

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.urls import reverse

from duenios.models import PersonaFisica

from .forms import LoginDNIForm
from .models import PerfilSeguridad
from .servicios import crear_acceso, generar_clave_temporal

User = get_user_model()

DNI = '12345678'
CLAVE = 'clave-segura-123'


class LoginBaseTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username=DNI, password=CLAVE)
        cls.url = reverse('accesos:login')

    def intentar(self, dni=DNI, clave=CLAVE, **extra):
        return self.client.post(self.url, {'username': dni, 'password': clave, **extra})

    def intentos(self):
        return PerfilSeguridad.objects.get(user=self.user).intentos_fallidos


class LoginExitosoTests(LoginBaseTestCase):
    def test_get_muestra_el_formulario_con_campo_dni(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'registration/login.html')
        self.assertContains(respuesta, 'DNI')

    def test_login_con_dni_y_clave_correctos(self):
        respuesta = self.intentar()
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)
        self.assertEqual(int(self.client.session['_auth_user_id']), self.user.pk)

    def test_respeta_el_next(self):
        respuesta = self.intentar(next='/admin/')
        self.assertRedirects(respuesta, '/admin/', fetch_redirect_response=False)

    def test_no_redirige_a_sitios_externos(self):
        respuesta = self.intentar(next='https://sitio-malicioso.com/')
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)

    def test_login_exitoso_reinicia_los_intentos_fallidos(self):
        self.intentar(clave='mala')
        self.intentar(clave='mala')
        self.assertEqual(self.intentos(), 2)

        self.intentar()
        self.assertEqual(self.intentos(), 0)

    def test_usuario_logueado_que_vuelve_al_login_es_redirigido(self):
        self.client.force_login(self.user)
        respuesta = self.client.get(self.url)
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)


class ValidacionDNITests(LoginBaseTestCase):
    def assertDNIRechazado(self, dni):
        respuesta = self.intentar(dni=dni)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('username', respuesta.context['form'].errors, f'DNI {dni!r} no fue rechazado')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_dni_vacio(self):
        self.assertDNIRechazado('')

    def test_dni_con_menos_de_7_digitos(self):
        self.assertDNIRechazado('123456')

    def test_dni_con_mas_de_8_digitos(self):
        self.assertDNIRechazado('123456789')

    def test_dni_con_letras(self):
        self.assertDNIRechazado('1234567a')

    def test_dni_con_puntos(self):
        self.assertDNIRechazado('12.345.678')

    def test_dni_con_simbolos(self):
        self.assertDNIRechazado('1234-567')

    def test_dni_invalido_muestra_el_mensaje_del_validador(self):
        respuesta = self.intentar(dni='123')
        self.assertContains(respuesta, 'El DNI debe tener 7 u 8 dígitos')

    def test_dni_de_7_digitos_se_acepta(self):
        usuario = User.objects.create_user(username='1234567', password=CLAVE)
        self.intentar(dni='1234567')
        self.assertEqual(int(self.client.session['_auth_user_id']), usuario.pk)

    def test_dni_con_espacios_alrededor_se_acepta(self):
        respuesta = self.intentar(dni=f'  {DNI} ')
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)

    def test_dni_invalido_no_suma_intentos_fallidos(self):
        self.intentar(dni='123')
        self.assertFalse(PerfilSeguridad.objects.filter(user=self.user).exists())


class LoginConDNIDeFichaTests(LoginBaseTestCase):
    """Una cuenta con otro nombre de usuario entra con el DNI de su ficha."""

    def setUp(self):
        self.empleado = User.objects.create_user(username='recepcion', password=CLAVE, is_staff=True)
        crear_persona(user=self.empleado)

    def test_con_el_dni_de_su_ficha(self):
        self.intentar(dni='30111222')
        self.assertEqual(int(self.client.session['_auth_user_id']), self.empleado.pk)

    def test_con_el_nombre_de_usuario_no_entra(self):
        respuesta = self.intentar(dni='recepcion')
        self.assertIn('username', respuesta.context['form'].errors)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_con_clave_mala_suma_el_intento_a_esa_cuenta(self):
        self.intentar(dni='30111222', clave='mala')
        self.assertEqual(PerfilSeguridad.objects.get(user=self.empleado).intentos_fallidos, 1)


class LoginFallidoTests(LoginBaseTestCase):
    MENSAJE = 'DNI o contraseña incorrectos.'

    def test_dni_inexistente(self):
        respuesta = self.intentar(dni='87654321')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, self.MENSAJE)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_dni_inexistente_no_crea_perfiles_de_seguridad(self):
        self.intentar(dni='87654321')
        self.assertEqual(PerfilSeguridad.objects.count(), 0)

    def test_clave_incorrecta(self):
        respuesta = self.intentar(clave='incorrecta')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, self.MENSAJE)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_clave_vacia(self):
        respuesta = self.intentar(clave='')
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('password', respuesta.context['form'].errors)

    def test_el_mensaje_no_revela_si_el_dni_existe(self):
        dni_inexistente = self.intentar(dni='87654321').context['form'].non_field_errors()
        clave_incorrecta = self.intentar(clave='incorrecta').context['form'].non_field_errors()
        self.assertEqual(list(dni_inexistente), list(clave_incorrecta))

    def test_clave_incorrecta_suma_un_intento_fallido(self):
        self.assertFalse(PerfilSeguridad.objects.filter(user=self.user).exists())
        self.intentar(clave='incorrecta')
        self.assertEqual(self.intentos(), 1)

    def test_los_intentos_fallidos_se_acumulan(self):
        for _ in range(3):
            self.intentar(clave='incorrecta')
        self.assertEqual(self.intentos(), 3)

    def test_clave_incorrecta_usa_el_perfil_existente(self):
        PerfilSeguridad.objects.create(user=self.user, intentos_fallidos=4)
        self.intentar(clave='incorrecta')
        self.assertEqual(self.intentos(), 5)
        self.assertEqual(PerfilSeguridad.objects.filter(user=self.user).count(), 1)

    def test_los_intentos_fallidos_son_por_usuario(self):
        otro = User.objects.create_user(username='11111111', password='otra-clave-123')
        self.intentar(clave='incorrecta')
        self.assertFalse(PerfilSeguridad.objects.filter(user=otro).exists())

    def test_usuario_inactivo_no_puede_entrar(self):
        self.user.is_active = False
        self.user.save()
        respuesta = self.intentar()
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)


class FormularioTests(TestCase):
    def test_el_campo_username_se_muestra_como_dni(self):
        form = LoginDNIForm()
        self.assertEqual(form.fields['username'].label, 'DNI')


class LogoutTests(LoginBaseTestCase):
    def setUp(self):
        self.url_logout = reverse('accesos:logout')
        self.client.force_login(self.user)

    def test_logout_por_post_cierra_la_sesion(self):
        respuesta = self.client.post(self.url_logout)
        self.assertRedirects(respuesta, self.url, fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_logout_por_get_no_esta_permitido(self):
        respuesta = self.client.get(self.url_logout)
        self.assertEqual(respuesta.status_code, 405)
        self.assertIn('_auth_user_id', self.client.session)

    def test_base_html_cierra_sesion_con_un_form_post(self):
        # Se renderiza base.html directo: el login redirige a quien ya tiene sesión.
        request = RequestFactory().get('/')
        request.user = self.user
        html = render_to_string('base.html', request=request)
        self.assertIn(f'<form method="post" action="{self.url_logout}">', html)
        self.assertIn('csrfmiddlewaretoken', html)


class SinAutoRegistroTests(TestCase):
    """Los dueños no se registran solos: la cuenta la crea la veterinaria desde el admin."""

    def test_la_url_de_registro_ya_no_existe(self):
        self.assertEqual(self.client.get('/accesos/registro/').status_code, 404)
        self.assertEqual(self.client.post('/accesos/registro/', {
            'dni': '30111222', 'nombre': 'Ana', 'apellido': 'Pérez',
            'password1': 'una-clave-larga-987', 'password2': 'una-clave-larga-987',
        }).status_code, 404)
        self.assertEqual(User.objects.count(), 0)

    def test_el_login_no_ofrece_registrarse_y_dice_donde_pedir_la_cuenta(self):
        respuesta = self.client.get(reverse('accesos:login'))
        self.assertNotContains(respuesta, 'Registrate')
        self.assertContains(respuesta, 'Pedila en la veterinaria')

    def test_el_inicio_no_ofrece_crear_cuenta(self):
        respuesta = self.client.get(reverse('home'))
        self.assertNotContains(respuesta, 'creá tu cuenta')
        self.assertContains(respuesta, 'pedila en la veterinaria')

    def test_el_login_tiene_link_al_ingreso_de_administrador(self):
        respuesta = self.client.get(reverse('accesos:login'))
        self.assertContains(respuesta, reverse('admin:login'))


class CambiarClaveTests(TestCase):
    CLAVE = 'clave-actual-123'
    NUEVA = 'clave-nueva-456-xyz'

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username=DNI, password=cls.CLAVE)
        cls.url = reverse('accesos:password_change')

    def cambiar(self, actual=CLAVE, nueva=NUEVA, repetida=None):
        return self.client.post(self.url, {
            'old_password': actual,
            'new_password1': nueva,
            'new_password2': nueva if repetida is None else repetida,
        })

    def test_requiere_estar_logueado(self):
        respuesta = self.client.get(self.url)
        self.assertRedirects(
            respuesta, f"{reverse('accesos:login')}?next={self.url}", fetch_redirect_response=False
        )

    def test_get_muestra_el_formulario(self):
        self.client.force_login(self.user)
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'accesos/cambiar_clave.html')

    def test_cambia_la_clave_y_mantiene_la_sesion(self):
        self.client.force_login(self.user)
        respuesta = self.cambiar()
        self.assertRedirects(respuesta, self.url, fetch_redirect_response=False)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.NUEVA))
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_muestra_mensaje_de_exito(self):
        self.client.force_login(self.user)
        respuesta = self.cambiar()
        mensajes = [str(m) for m in get_messages(respuesta.wsgi_request)]
        self.assertIn('Tu contraseña fue actualizada.', mensajes)

    def test_se_puede_entrar_con_la_clave_nueva(self):
        self.client.force_login(self.user)
        self.cambiar()
        self.client.post(reverse('accesos:logout'))
        respuesta = self.client.post(
            reverse('accesos:login'), {'username': DNI, 'password': self.NUEVA}
        )
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)

    def test_limpia_debe_cambiar_clave(self):
        PerfilSeguridad.objects.create(user=self.user, debe_cambiar_clave=True)
        self.client.force_login(self.user)
        self.cambiar()
        self.assertFalse(PerfilSeguridad.objects.get(user=self.user).debe_cambiar_clave)

    def test_clave_actual_incorrecta(self):
        self.client.force_login(self.user)
        respuesta = self.cambiar(actual='no-es-esta')
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('old_password', respuesta.context['form'].errors)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.CLAVE))

    def test_clave_nueva_debil(self):
        self.client.force_login(self.user)
        respuesta = self.cambiar(nueva='12345678')
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('new_password2', respuesta.context['form'].errors)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.CLAVE))

    def test_claves_nuevas_distintas(self):
        self.client.force_login(self.user)
        respuesta = self.cambiar(repetida='otra-distinta-789')
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('new_password2', respuesta.context['form'].errors)

    def test_el_menu_tiene_el_link_a_cambiar_clave(self):
        request = RequestFactory().get('/')
        request.user = self.user
        html = render_to_string('base.html', request=request)
        self.assertIn(f'href="{self.url}"', html)


class RedireccionAInicioTests(LoginBaseTestCase):
    def test_inicio_carga_sin_sesion(self):
        respuesta = self.client.get(reverse('home'))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'home.html')

    def test_login_lleva_al_inicio_y_este_carga(self):
        respuesta = self.intentar()
        self.assertRedirects(respuesta, reverse('home'))

    def test_inicio_saluda_al_usuario_logueado(self):
        self.user.first_name, self.user.last_name = 'Ana', 'Pérez'
        self.user.save()
        self.client.force_login(self.user)
        self.assertContains(self.client.get(reverse('home')), 'Hola, Ana Pérez')


class DisenoPantallasDeAccesoTests(LoginBaseTestCase):
    def test_login_usa_el_diseno_de_acceso(self):
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'auth-card')
        self.assertContains(respuesta, 'bi-person-vcard')   # ícono del DNI

    def test_login_tiene_boton_para_ver_la_clave(self):
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'data-mostrar-clave="id_password"')

    def test_login_no_ofrece_funciones_que_no_existen(self):
        respuesta = self.client.get(self.url)
        self.assertNotContains(respuesta, 'Recordarme')
        self.assertNotContains(respuesta, 'Olvidó')

    def test_error_de_campo_se_muestra_con_el_estilo_de_error(self):
        respuesta = self.intentar(dni='123')
        self.assertContains(respuesta, 'auth-error')
        self.assertContains(respuesta, 'is-invalid')

    def test_error_de_login_se_muestra_como_alerta(self):
        respuesta = self.intentar(clave='incorrecta')
        self.assertContains(respuesta, 'alert-danger')
        self.assertContains(respuesta, 'DNI o contraseña incorrectos.')

    def test_login_conserva_el_dni_tipeado_al_fallar(self):
        respuesta = self.intentar(clave='incorrecta')
        self.assertContains(respuesta, f'value="{DNI}"')

    def test_cambio_de_clave_usa_el_mismo_diseno(self):
        self.client.force_login(self.user)
        respuesta = self.client.get(reverse('accesos:password_change'))
        self.assertContains(respuesta, 'auth-card')
        self.assertContains(respuesta, 'data-mostrar-clave="id_old_password"')

    def test_base_carga_los_estilos_y_el_script(self):
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'css/main.css')
        self.assertContains(respuesta, 'js/mostrar-clave.js')


def crear_persona(dni='30111222', cuit='20123456786', nombre='Ana', apellido='Pérez', **extra):
    return PersonaFisica.objects.create(
        nombre=nombre, apellido=apellido, dni=dni, cuit_cuil=cuit,
        fecha_nacimiento='1990-05-10', **extra,
    )


class CrearAccesoServicioTests(TestCase):
    def test_crea_el_usuario_con_el_dni_y_una_clave_temporal(self):
        persona = crear_persona(email='ana@example.com')
        user, clave = crear_acceso(persona)

        self.assertEqual(user.username, '30111222')
        self.assertEqual((user.first_name, user.last_name), ('Ana', 'Pérez'))
        self.assertEqual(user.email, 'ana@example.com')
        self.assertTrue(user.check_password(clave))
        self.assertFalse(user.is_staff)
        persona.refresh_from_db()
        self.assertEqual(persona.user, user)

    def test_la_clave_temporal_obliga_a_cambiarla(self):
        user, _ = crear_acceso(crear_persona())
        self.assertTrue(PerfilSeguridad.objects.get(user=user).debe_cambiar_clave)

    def test_la_clave_temporal_es_legible_y_distinta_cada_vez(self):
        claves = {generar_clave_temporal() for _ in range(50)}
        self.assertEqual(len(claves), 50)
        for clave in claves:
            self.assertEqual(len(clave), 10)
            self.assertFalse(set(clave) & set('0O1lI'))

    def test_persona_con_cuenta_no_se_puede_repetir(self):
        persona = crear_persona()
        crear_acceso(persona)
        with self.assertRaises(ValidationError):
            crear_acceso(persona)
        self.assertEqual(User.objects.count(), 1)

    def test_vincula_la_cuenta_que_la_persona_se_creo_sola(self):
        propio = User.objects.create_user(username='30111222', password='su-clave-propia-1')
        PerfilSeguridad.objects.create(user=propio, debe_cambiar_clave=False)
        persona = crear_persona()

        user, clave = crear_acceso(persona)

        self.assertEqual(user, propio)
        self.assertIsNone(clave)
        persona.refresh_from_db()
        self.assertEqual(persona.user, propio)
        propio.refresh_from_db()
        self.assertTrue(propio.check_password('su-clave-propia-1'))
        self.assertFalse(PerfilSeguridad.objects.get(user=propio).debe_cambiar_clave)
        self.assertEqual(User.objects.count(), 1)

    def test_vincular_una_cuenta_sin_perfil_no_obliga_a_cambiar_la_clave(self):
        User.objects.create_user(username='30111222', password='su-clave-propia-1')
        user, _ = crear_acceso(crear_persona())
        self.assertFalse(PerfilSeguridad.objects.get(user=user).debe_cambiar_clave)

    def test_no_vincula_cuentas_de_administracion(self):
        User.objects.create_superuser(username='30111222', password='clave-admin-123')
        with self.assertRaises(ValidationError):
            crear_acceso(crear_persona())

    def test_si_falla_no_deja_nada_a_medias(self):
        User.objects.create_superuser(username='30111222', password='clave-admin-123')
        persona = crear_persona()
        with self.assertRaises(ValidationError):
            crear_acceso(persona)
        persona.refresh_from_db()
        self.assertIsNone(persona.user)
        self.assertEqual(PerfilSeguridad.objects.count(), 0)


class AccesoDesdeElAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(username='admin', password='clave-admin-123')

    def setUp(self):
        self.client.force_login(self.admin)

    def datos_alta(self, **cambios):
        datos = {
            'apellido': 'Pérez', 'nombre': 'Ana', 'dni': '30111222',
            'cuit_cuil': '20123456786', 'fecha_nacimiento': '1990-05-10',
            'email': 'ana@example.com', 'telefono': '', 'direccion': '', 'user': '',
            'activo': 'on', 'fecha_suspension_0': '', 'fecha_suspension_1': '',
            'motivo_suspension': '',
        }
        datos.update(cambios)
        return datos

    def alta(self, **cambios):
        return self.client.post(reverse('admin:duenios_personafisica_add'), self.datos_alta(**cambios))

    def mensajes(self, respuesta):
        return [str(m) for m in get_messages(respuesta.wsgi_request)]

    def clave_del_mensaje(self, respuesta):
        for mensaje in self.mensajes(respuesta):
            encontrado = re.search(r'Contraseña temporal: (\S+)', mensaje)
            if encontrado:
                return encontrado.group(1)
        self.fail(f'No se mostró la clave temporal: {self.mensajes(respuesta)}')

    def test_el_alta_ofrece_la_casilla_de_acceso(self):
        respuesta = self.client.get(reverse('admin:duenios_personafisica_add'))
        self.assertContains(respuesta, 'name="crear_acceso"')

    def test_editar_una_persona_no_muestra_la_casilla(self):
        persona = crear_persona()
        respuesta = self.client.get(reverse('admin:duenios_personafisica_change', args=[persona.pk]))
        self.assertNotContains(respuesta, 'name="crear_acceso"')

    def test_alta_con_la_casilla_crea_la_persona_y_su_usuario(self):
        respuesta = self.alta(crear_acceso='on')
        self.assertEqual(respuesta.status_code, 302)

        persona = PersonaFisica.objects.get(dni='30111222')
        self.assertEqual(persona.user.username, '30111222')
        clave = self.clave_del_mensaje(respuesta)
        self.assertTrue(persona.user.check_password(clave))

    def test_alta_sin_la_casilla_no_crea_usuario(self):
        self.alta()
        self.assertTrue(PersonaFisica.objects.filter(dni='30111222').exists())
        self.assertFalse(User.objects.filter(username='30111222').exists())

    def test_no_se_puede_pedir_acceso_y_elegir_usuario_a_la_vez(self):
        otro = User.objects.create_user(username='11111111', password='otra-clave-123')
        respuesta = self.alta(crear_acceso='on', user=otro.pk)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('crear_acceso', respuesta.context['adminform'].form.errors)
        self.assertFalse(PersonaFisica.objects.filter(dni='30111222').exists())

    def test_la_accion_crea_accesos_para_las_personas_elegidas(self):
        ana = crear_persona()
        luis = crear_persona(dni='28999111', cuit='20289991113', nombre='Luis', apellido='Gómez')
        respuesta = self.client.post(reverse('admin:duenios_personafisica_changelist'), {
            'action': 'crear_acceso_portal',
            '_selected_action': [ana.pk, luis.pk],
        })
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(User.objects.filter(username='30111222').exists())
        self.assertTrue(User.objects.filter(username='28999111').exists())
        self.assertEqual(len([m for m in self.mensajes(respuesta) if 'Contraseña temporal' in m]), 2)

    def test_la_accion_avisa_de_quien_ya_tenia_cuenta_y_sigue_con_el_resto(self):
        con_cuenta = crear_persona()
        crear_acceso(con_cuenta)
        sin_cuenta = crear_persona(dni='28999111', cuit='20289991113', nombre='Luis', apellido='Gómez')
        respuesta = self.client.post(reverse('admin:duenios_personafisica_changelist'), {
            'action': 'crear_acceso_portal',
            '_selected_action': [con_cuenta.pk, sin_cuenta.pk],
        })
        mensajes = self.mensajes(respuesta)
        self.assertTrue(any('ya tiene una cuenta' in m for m in mensajes))
        self.assertTrue(any('Contraseña temporal' in m for m in mensajes))
        self.assertTrue(User.objects.filter(username='28999111').exists())

    def test_la_accion_no_esta_disponible_sin_permiso_de_cambio(self):
        self.client.logout()
        solo_ver = User.objects.create_user(username='vet', password='clave-vet-123', is_staff=True)
        solo_ver.user_permissions.add(Permission.objects.get(codename='view_personafisica'))
        self.client.force_login(solo_ver)
        persona = crear_persona()
        self.client.post(reverse('admin:duenios_personafisica_changelist'), {
            'action': 'crear_acceso_portal', '_selected_action': [persona.pk],
        })
        self.assertFalse(User.objects.filter(username='30111222').exists())

    def test_el_cliente_entra_con_la_clave_temporal_y_debe_cambiarla(self):
        respuesta = self.alta(crear_acceso='on')
        clave = self.clave_del_mensaje(respuesta)

        cliente = self.client_class()
        entrada = cliente.post(reverse('accesos:login'), {'username': '30111222', 'password': clave})
        self.assertRedirects(entrada, reverse('home'), fetch_redirect_response=False)
        # Al intentar seguir, lo manda a cambiar la clave.
        self.assertRedirects(
            cliente.get(reverse('home')), reverse('accesos:password_change'),
            fetch_redirect_response=False,
        )


class CambioDeClaveObligatorioTests(TestCase):
    CLAVE = 'clave-temporal-1'
    NUEVA = 'clave-definitiva-9x'

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username=DNI, password=cls.CLAVE)
        PerfilSeguridad.objects.create(user=cls.user, debe_cambiar_clave=True)

    def setUp(self):
        self.client.force_login(self.user)

    def test_redirige_a_cambiar_la_clave(self):
        for ruta in (reverse('home'), '/admin/', '/inexistente/'):
            with self.subTest(ruta=ruta):
                respuesta = self.client.get(ruta)
                self.assertRedirects(
                    respuesta, reverse('accesos:password_change'), fetch_redirect_response=False
                )

    def test_avisa_por_que_lo_redirige(self):
        respuesta = self.client.get(reverse('home'))
        mensajes = [str(m) for m in get_messages(respuesta.wsgi_request)]
        self.assertIn('Por seguridad, elegí una contraseña nueva antes de continuar.', mensajes)

    def test_puede_ver_la_pantalla_de_cambio_de_clave(self):
        self.assertEqual(self.client.get(reverse('accesos:password_change')).status_code, 200)

    def test_puede_cerrar_sesion(self):
        respuesta = self.client.post(reverse('accesos:logout'))
        self.assertRedirects(respuesta, reverse('accesos:login'), fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_al_cambiar_la_clave_queda_libre(self):
        self.client.post(reverse('accesos:password_change'), {
            'old_password': self.CLAVE, 'new_password1': self.NUEVA, 'new_password2': self.NUEVA,
        })
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)

    def test_si_la_clave_nueva_no_es_valida_sigue_obligado(self):
        self.client.post(reverse('accesos:password_change'), {
            'old_password': self.CLAVE, 'new_password1': '12345678', 'new_password2': '12345678',
        })
        self.assertRedirects(
            self.client.get(reverse('home')), reverse('accesos:password_change'),
            fetch_redirect_response=False,
        )

    def test_no_afecta_a_cuentas_sin_clave_temporal(self):
        libre = User.objects.create_user(username='22222222', password=self.CLAVE)
        PerfilSeguridad.objects.create(user=libre, debe_cambiar_clave=False)
        self.client.force_login(libre)
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)

    def test_no_afecta_a_usuarios_sin_perfil(self):
        admin = User.objects.create_superuser(username='admin', password='clave-admin-123')
        self.client.force_login(admin)
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)

    def test_no_afecta_a_quien_no_inicio_sesion(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)

    def test_equivocarse_al_entrar_no_obliga_a_cambiar_la_clave(self):
        # Un usuario sin perfil que falla una vez recibe un perfil; no debe quedar "temporal".
        sin_perfil = User.objects.create_user(username='33333333', password=self.CLAVE)
        self.client.logout()
        self.client.post(reverse('accesos:login'), {'username': '33333333', 'password': 'mala'})
        self.assertFalse(PerfilSeguridad.objects.get(user=sin_perfil).debe_cambiar_clave)
        self.client.post(reverse('accesos:login'), {'username': '33333333', 'password': self.CLAVE})
        self.assertEqual(self.client.get(reverse('home')).status_code, 200)


class AltaDeUsuarioEnElAdminTests(TestCase):
    """En el admin, Usuarios -> Agregar pide el DNI como nombre de usuario."""

    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser('neilen', password='Clave-Admin-77')
        self.client.force_login(self.admin)
        self.url = reverse('admin:auth_user_add')

    def datos(self, **cambios):
        datos = {
            'username': '30111222', 'first_name': 'Ana', 'last_name': 'Pérez',
            'usable_password': 'true',
            'password1': 'Clave-Segura-77', 'password2': 'Clave-Segura-77',
        }
        datos.update(cambios)
        return datos

    def test_el_formulario_pide_dni(self):
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'DNI')
        self.assertContains(respuesta, 'name="first_name"')

    def test_crea_el_usuario_con_dni_valido(self):
        self.client.post(self.url, self.datos())
        usuario = get_user_model().objects.get(username='30111222')
        self.assertEqual(usuario.first_name, 'Ana')
        self.assertTrue(usuario.check_password('Clave-Segura-77'))

    def test_rechaza_un_usuario_que_no_es_dni(self):
        for invalido in ('admin', '123456', '12.345.678'):
            respuesta = self.client.post(self.url, self.datos(username=invalido))
            self.assertContains(respuesta, 'El DNI debe tener 7 u 8 dígitos')
            self.assertFalse(get_user_model().objects.filter(username=invalido).exists())

    def test_se_sigue_pudiendo_editar_un_usuario_con_otro_nombre(self):
        url = reverse('admin:auth_user_change', args=[self.admin.pk])
        self.assertEqual(self.client.get(url).status_code, 200)


class ListadoDeUsuariosEnElAdminTests(TestCase):
    """El listado muestra el nombre de la persona y su DNI en columnas separadas."""

    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create_superuser(
            'neilen', password='Clave-Admin-77', first_name='Neilen', last_name='Coral',
        )
        cls.cliente = User.objects.create_user(
            username='30111222', password='x-Clave-123', first_name='Ana', last_name='Pérez',
        )

    def setUp(self):
        self.client.force_login(self.admin)

    def listado(self):
        return self.client.get(reverse('admin:auth_user_changelist'))

    def test_hay_columnas_de_nombre_y_dni(self):
        respuesta = self.listado()
        self.assertContains(respuesta, 'column-nombre_completo')
        self.assertContains(respuesta, 'column-dni')
        self.assertNotContains(respuesta, 'column-username')

    def test_el_cliente_muestra_nombre_y_dni(self):
        respuesta = self.listado()
        self.assertContains(respuesta, 'Ana Pérez')
        self.assertContains(respuesta, '<td class="field-dni">30111222</td>', html=True)

    def test_el_admin_muestra_su_nombre_y_no_tiene_dni(self):
        respuesta = self.listado()
        self.assertContains(respuesta, 'Neilen Coral')
        self.assertContains(respuesta, '<td class="field-dni">-</td>', html=True)

    def test_el_dni_sale_de_la_ficha_si_el_usuario_tiene_otro_nombre(self):
        PersonaFisica.objects.create(
            nombre='Luis', apellido='Gómez', dni='20222333', user=self.admin,
            fecha_nacimiento=date(1990, 1, 1),
        )
        self.assertContains(self.listado(), '<td class="field-dni">20222333</td>', html=True)

    def test_se_puede_buscar_por_nombre_y_por_dni(self):
        for busqueda in ('Ana', '30111222'):
            with self.subTest(busqueda=busqueda):
                respuesta = self.client.get(reverse('admin:auth_user_changelist'), {'q': busqueda})
                self.assertContains(respuesta, 'Ana Pérez')
                self.assertNotContains(respuesta, 'Neilen Coral')


class AltaDePersonaDesdeUnUsuarioExistenteTests(TestCase):
    """Al elegir un usuario, los datos que tiene no se vuelven a tipear."""

    datos_alta = AccesoDesdeElAdminTests.datos_alta
    alta = AccesoDesdeElAdminTests.alta

    def setUp(self):
        self.admin = User.objects.create_superuser(username='admin', password='clave-admin-123')
        self.client.force_login(self.admin)
        self.usuario = User.objects.create_user(
            username='30111222', password='x-Clave-123',
            first_name='ana maría', last_name='pérez', email='ana@example.com',
        )

    def alta_con_usuario(self, **cambios):
        vacios = {'apellido': '', 'nombre': '', 'dni': '', 'email': ''}
        return self.alta(user=self.usuario.pk, **{**vacios, **cambios})

    def test_toma_apellido_nombre_dni_y_email_del_usuario(self):
        self.alta_con_usuario()
        persona = PersonaFisica.objects.get(user=self.usuario)
        self.assertEqual(
            (persona.apellido, persona.nombre, persona.dni, persona.email),
            ('Pérez', 'Ana María', '30111222', 'ana@example.com'),
        )

    def test_lo_que_se_escribe_tiene_prioridad(self):
        self.alta_con_usuario(nombre='Anita')
        persona = PersonaFisica.objects.get(user=self.usuario)
        self.assertEqual(persona.nombre, 'Anita')
        self.assertEqual(persona.apellido, 'Pérez')

    def test_sin_usuario_siguen_siendo_obligatorios(self):
        respuesta = self.alta(apellido='', nombre='', dni='')
        form = respuesta.context['adminform'].form
        for campo in ('apellido', 'nombre', 'dni'):
            self.assertIn(campo, form.errors)
        self.assertEqual(PersonaFisica.objects.count(), 0)

    def test_si_el_usuario_no_tiene_un_dato_lo_pide(self):
        otro = User.objects.create_user(username='sinnombre', password='x-Clave-123')
        respuesta = self.alta(user=otro.pk, apellido='', nombre='', dni='', email='')
        form = respuesta.context['adminform'].form
        for campo in ('apellido', 'nombre', 'dni'):
            self.assertIn(campo, form.errors)
        self.assertEqual(PersonaFisica.objects.count(), 0)

    def test_el_dni_de_otra_ficha_sigue_siendo_unico(self):
        PersonaFisica.objects.create(
            nombre='Luis', apellido='Gómez', dni='30111222', cuit_cuil='20111111112',
            fecha_nacimiento=date(1990, 1, 1),
        )
        respuesta = self.alta_con_usuario()
        self.assertIn('dni', respuesta.context['adminform'].form.errors)
