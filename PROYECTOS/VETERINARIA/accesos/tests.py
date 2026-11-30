from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.template.loader import render_to_string
from django.test import RequestFactory, TestCase
from django.urls import reverse

from duenios.models import PersonaFisica

from .forms import LoginDNIForm
from .models import PerfilSeguridad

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

    def test_dni_con_menos_de_8_digitos(self):
        self.assertDNIRechazado('1234567')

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
        self.assertContains(respuesta, 'El DNI tiene que tener 8 dígitos, sin puntos.')

    def test_dni_con_espacios_alrededor_se_acepta(self):
        respuesta = self.intentar(dni=f'  {DNI} ')
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)

    def test_dni_invalido_no_suma_intentos_fallidos(self):
        self.intentar(dni='abc')
        self.assertFalse(PerfilSeguridad.objects.filter(user=self.user).exists())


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


class RegistroTests(TestCase):
    CLAVE = 'una-clave-larga-987'

    @classmethod
    def setUpTestData(cls):
        cls.url = reverse('accesos:registro')

    def datos(self, **cambios):
        datos = {
            'dni': '30111222',
            'nombre': 'Ana',
            'apellido': 'Pérez',
            'password1': self.CLAVE,
            'password2': self.CLAVE,
        }
        datos.update(cambios)
        return datos

    def registrar(self, **cambios):
        return self.client.post(self.url, self.datos(**cambios))

    def assertNoSeCreoNada(self):
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(PerfilSeguridad.objects.count(), 0)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_get_muestra_el_formulario(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'registration/registro.html')

    def test_registro_crea_el_usuario_con_el_dni_como_username(self):
        respuesta = self.registrar()
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)
        user = User.objects.get(username='30111222')
        self.assertEqual((user.first_name, user.last_name), ('Ana', 'Pérez'))
        self.assertTrue(user.check_password(self.CLAVE))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_registro_crea_el_perfil_de_seguridad_sin_cambio_de_clave(self):
        self.registrar()
        perfil = PerfilSeguridad.objects.get(user__username='30111222')
        self.assertFalse(perfil.debe_cambiar_clave)
        self.assertEqual(perfil.intentos_fallidos, 0)
        self.assertFalse(perfil.bloqueado)

    def test_registro_inicia_sesion(self):
        self.registrar()
        user = User.objects.get(username='30111222')
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_no_crea_ni_toca_personas_fisicas(self):
        self.registrar()
        self.assertEqual(PersonaFisica.objects.count(), 0)

    def test_se_puede_entrar_despues_con_dni_y_clave(self):
        self.registrar()
        self.client.post(reverse('accesos:logout'))
        respuesta = self.client.post(
            reverse('accesos:login'), {'username': '30111222', 'password': self.CLAVE}
        )
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)

    def test_dni_ya_registrado(self):
        User.objects.create_user(username='30111222', password='otra-clave-123')
        respuesta = self.registrar()
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'Ya existe una cuenta con ese DNI.')
        self.assertEqual(User.objects.count(), 1)

    def test_dni_invalido(self):
        for dni in ('', '1234567', '123456789', '1234567a', '12.345.678'):
            with self.subTest(dni=dni):
                respuesta = self.registrar(dni=dni)
                self.assertEqual(respuesta.status_code, 200)
                self.assertIn('dni', respuesta.context['form'].errors)
        self.assertNoSeCreoNada()

    def test_claves_distintas(self):
        respuesta = self.registrar(password2='otra-clave-larga-1')
        self.assertIn('password2', respuesta.context['form'].errors)
        self.assertNoSeCreoNada()

    def test_claves_debiles(self):
        for clave in ('corta1', '1234567890123', 'password', '30111222'):
            with self.subTest(clave=clave):
                respuesta = self.registrar(password1=clave, password2=clave)
                self.assertEqual(respuesta.status_code, 200)
                self.assertIn('password1', respuesta.context['form'].errors)
        self.assertNoSeCreoNada()

    def test_faltan_campos_obligatorios(self):
        for campo in ('dni', 'nombre', 'apellido', 'password1', 'password2'):
            with self.subTest(campo=campo):
                respuesta = self.registrar(**{campo: ''})
                self.assertEqual(respuesta.status_code, 200)
                self.assertIn(campo, respuesta.context['form'].errors)
        self.assertNoSeCreoNada()

    def test_usuario_autenticado_es_redirigido(self):
        user = User.objects.create_user(username='11111111', password=self.CLAVE)
        self.client.force_login(user)
        respuesta = self.client.get(self.url)
        self.assertRedirects(respuesta, '/', fetch_redirect_response=False)

    def test_el_login_tiene_link_al_registro(self):
        respuesta = self.client.get(reverse('accesos:login'))
        self.assertContains(respuesta, self.url)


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

    def test_registro_lleva_al_inicio_y_este_carga(self):
        respuesta = self.client.post(reverse('accesos:registro'), {
            'dni': '30111222', 'nombre': 'Ana', 'apellido': 'Pérez',
            'password1': 'una-clave-larga-987', 'password2': 'una-clave-larga-987',
        })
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
        self.assertContains(respuesta, 'Registrate')

    def test_login_tiene_boton_para_ver_la_clave(self):
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'data-mostrar-clave="id_password"')

    def test_login_no_ofrece_funciones_que_no_existen(self):
        respuesta = self.client.get(self.url)
        self.assertNotContains(respuesta, 'Recordarme')
        self.assertNotContains(respuesta, 'Olvidó')

    def test_registro_tiene_boton_para_ver_las_dos_claves(self):
        respuesta = self.client.get(reverse('accesos:registro'))
        self.assertContains(respuesta, 'data-mostrar-clave="id_password1"')
        self.assertContains(respuesta, 'data-mostrar-clave="id_password2"')

    def test_registro_muestra_los_requisitos_reales_de_la_clave(self):
        respuesta = self.client.get(reverse('accesos:registro'))
        self.assertContains(respuesta, 'por lo menos 8 caracteres')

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
