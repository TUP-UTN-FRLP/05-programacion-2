"""Campos de contraseña: ojito, checklist, estética del login/registro y cambio de contraseña."""
import json
import re

from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from inquilinos import servicios as servicios_inquilinos
from inquilinos.models import Inquilino
from propietarios.models import Propietario
from unidades.models import Unidad

from .formularios import reglas_de_contrasena

CLAVE = 'clave-segura-123'
NUEVA = 'otra-clave-456'


def atributo(respuesta, id_input, nombre):
    """Valor de un atributo del <input id=...> (o None), sin depender del orden en el HTML."""
    html = respuesta.content.decode()
    etiqueta = re.search(rf'<input[^>]*\bid="{id_input}"[^>]*>', html)
    assert etiqueta, f'no está el input {id_input}'
    # Los booleanos (autofocus, required) Django los escribe sin valor: devuelven ''.
    valor = re.search(rf'\s{nombre}(?:="([^"]*)")?(?=[\s>/])', etiqueta.group(0))
    if valor is None:
        return None
    return (valor.group(1) or '').replace('&quot;', '"').replace('&#x27;', "'")


class ReglasDeContrasenaTests(TestCase):
    def test_salen_de_los_validadores_del_servidor(self):
        claves = [regla['clave'] for regla in reglas_de_contrasena()]
        self.assertEqual(claves, ['largo', 'numerico', 'similitud', 'comun', 'coincide'])
        self.assertEqual(reglas_de_contrasena()[0]['texto'], 'Tiene al menos 8 caracteres')
        comun = next(r for r in reglas_de_contrasena() if r['clave'] == 'comun')
        self.assertFalse(comun['verificable'])

    @override_settings(AUTH_PASSWORD_VALIDATORS=[{
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 12},
    }])
    def test_siguen_a_settings(self):
        reglas = reglas_de_contrasena()
        self.assertEqual([r['clave'] for r in reglas], ['largo', 'coincide'])
        self.assertEqual(reglas[0]['texto'], 'Tiene al menos 12 caracteres')
        respuesta = self.client.get(reverse('registro'))
        self.assertContains(respuesta, 'Tiene al menos 12 caracteres')
        self.assertEqual(atributo(respuesta, 'id_password1', 'data-largo-minimo'), '12')
        self.assertNotContains(respuesta, 'contraseña muy común')


class JavascriptTests(TestCase):
    def test_se_carga_con_defer_en_todas_las_paginas(self):
        self.assertTrue(finders.find('js/contrasenas.js'))
        for url in (reverse('login'), reverse('registro')):
            respuesta = self.client.get(url)
            self.assertRegex(respuesta.content.decode(), r'<script src="/static/js/contrasenas\.js\?v=\d+" defer>')

    def test_sin_js_inline_en_los_templates(self):
        for url in (reverse('login'), reverse('registro')):
            html = self.client.get(url).content.decode()
            self.assertNotRegex(html, r'<script(?![^>]*\bsrc=)[^>]*>')
            self.assertNotIn('onclick=', html)


class RegistroTests(TestCase):
    def setUp(self):
        self.respuesta = self.client.get(reverse('registro'))

    def test_muestra_el_checklist(self):
        self.assertContains(self.respuesta, '<ul class="checklist-contrasena" id="id_password1_checklist" aria-live="polite">')
        for texto in ('Tiene al menos 8 caracteres', 'No es solo números',
                      'No se parece a tu usuario, nombre o email', 'Las dos contraseñas coinciden'):
            self.assertContains(self.respuesta, texto)
        self.assertContains(self.respuesta, 'No es una contraseña muy común')
        self.assertContains(self.respuesta, '(se verifica al enviar)')
        self.assertContains(self.respuesta, 'bi bi-info-circle')
        self.assertContains(self.respuesta, '<span class="visually-hidden estado-regla"> (pendiente)</span>', count=4)
        # Reemplaza al texto de ayuda de Django (la lista larga de reglas en inglés/español).
        self.assertNotContains(self.respuesta, 'id_password1_helptext')
        self.assertNotContains(self.respuesta, 'id_password2_helptext')

    def test_atributos_data_para_el_js(self):
        def attr(nombre):
            return atributo(self.respuesta, 'id_password1', nombre)
        self.assertEqual(attr('data-checklist'), 'id_password1_checklist')
        self.assertEqual(attr('data-confirmacion'), 'id_password2')
        self.assertEqual(attr('data-largo-minimo'), '8')
        self.assertEqual(attr('data-campos-usuario'), 'id_username id_email')
        self.assertIn('id_password1_checklist', attr('aria-describedby'))
        self.assertIsNone(atributo(self.respuesta, 'id_password2', 'data-checklist'))

    def test_autocomplete_y_placeholders(self):
        esperado = {
            'id_codigo': ('off', 'ABCD2345'),
            'id_nombre': ('name', None),
            'id_dni': ('off', 'Sin puntos'),
            'id_email': ('email', None),
            'id_telefono': ('tel', '221 555-0101'),
            'id_username': ('username', None),
            'id_password1': ('new-password', None),
            'id_password2': ('new-password', None),
        }
        for id_input, (autocomplete, placeholder) in esperado.items():
            with self.subTest(campo=id_input):
                self.assertEqual(atributo(self.respuesta, id_input, 'autocomplete'), autocomplete)
                if placeholder:
                    self.assertEqual(atributo(self.respuesta, id_input, 'placeholder'), placeholder)
        self.assertEqual(atributo(self.respuesta, 'id_telefono', 'type'), 'tel')
        self.assertEqual(atributo(self.respuesta, 'id_dni', 'inputmode'), 'numeric')
        self.assertIsNotNone(atributo(self.respuesta, 'id_codigo', 'autofocus'))
        self.assertIsNone(atributo(self.respuesta, 'id_username', 'autofocus'))

    def test_el_form_hijo_puede_cambiar_la_ayuda(self):
        # El mixin no cachea BoundFields en su __init__: si lo hiciera, quedaría
        # el texto de ayuda largo de Django en vez del propio.
        self.assertContains(self.respuesta, 'Letras, números y @ . + - _ (hasta 150).')
        self.assertNotContains(self.respuesta, 'Longitud máxima de 150 caracteres')

    def test_bloques_y_columnas(self):
        html = self.respuesta.content.decode()
        posiciones = [html.index(f'<legend class="bloque-form-titulo">{titulo}</legend>')
                      for titulo in ('Invitación', 'Tus datos', 'Tu cuenta')]
        self.assertEqual(posiciones, sorted(posiciones))
        self.assertEqual(html.count('class="col-12 col-md-'), 4)       # nombre, DNI, email, teléfono
        self.assertLess(html.index('id="id_codigo"'), posiciones[1])
        self.assertLess(posiciones[2], html.index('id="id_username"'))


class RegistroConErroresTests(TestCase):
    def setUp(self):
        titular = Propietario.objects.create(nombre='Ana García', dni='30111222', email='a@a.com',
                                             usuario=User.objects.create_user('ana', password=CLAVE))
        unidad = Unidad.objects.create(piso=1, depto='A', porcentaje=50, titular=titular)
        self.codigo = servicios_inquilinos.generar_invitacion(unidad, titular.usuario).codigo

    def registrar(self, clave, **cambios):
        datos = {'codigo': self.codigo, 'nombre': 'Gastón Ríos', 'dni': '33444555',
                 'email': 'gaston.rios@mail.com', 'telefono': '', 'username': 'gaston',
                 'password1': clave, 'password2': clave}
        datos.update(cambios)
        return self.client.post(reverse('registro'), datos)

    def test_contrasena_invalida_muestra_los_errores_del_servidor(self):
        respuesta = self.registrar('12345678')
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(Inquilino.objects.exists())
        self.assertContains(respuesta, 'La contraseña tiene un valor demasiado común.')
        self.assertContains(respuesta, 'La contraseña está formada completamente por dígitos.')
        self.assertContains(respuesta, '<div class="invalid-feedback d-block" id="id_password2_error">')
        self.assertIn('is-invalid', atributo(respuesta, 'id_password2', 'class'))
        self.assertEqual(atributo(respuesta, 'id_password2', 'aria-invalid'), 'true')
        self.assertIn('id_password2_error', atributo(respuesta, 'id_password2', 'aria-describedby'))
        # El checklist sigue estando para el nuevo intento.
        self.assertContains(respuesta, 'id="id_password1_checklist"')

    def test_similar_al_usuario_o_al_email(self):
        respuesta = self.registrar('gaston-2026')
        self.assertContains(respuesta, 'La contraseña es muy similar a nombre de usuario.')
        # El servidor también compara con el email del registro (no solo con el usuario).
        respuesta = self.registrar('gastonrios', username='otro-usuario')
        codigos = [e.code for e in respuesta.context['form'].errors.as_data()['password2']]
        self.assertIn('password_too_similar', codigos)

    def test_no_coinciden(self):
        respuesta = self.registrar(NUEVA, password2='otra-cosa-789')
        self.assertContains(respuesta, 'Los dos campos de contraseñas no coinciden entre si.')

    def test_otros_campos_con_error_usan_invalid_feedback(self):
        respuesta = self.registrar(NUEVA, dni='12')
        self.assertIn('is-invalid', atributo(respuesta, 'id_dni', 'class'))
        self.assertContains(respuesta, 'id="id_dni_error"')
        self.assertNotIn('is-invalid', atributo(respuesta, 'id_nombre', 'class'))

    def test_contrasena_valida_registra(self):
        self.assertRedirects(self.registrar(NUEVA), reverse('portal:mi_cuenta'))


class LoginTests(TestCase):
    def test_autocomplete(self):
        respuesta = self.client.get(reverse('login'))
        self.assertEqual(atributo(respuesta, 'id_username', 'autocomplete'), 'username')
        self.assertEqual(atributo(respuesta, 'id_password', 'autocomplete'), 'current-password')
        self.assertIsNone(atributo(respuesta, 'id_password', 'data-checklist'))   # sin checklist
        self.assertNotContains(respuesta, 'checklist-contrasena')

    def test_credenciales_incorrectas_siguen_como_antes(self):
        respuesta = self.client.post(reverse('login'), {'username': 'nadie', 'password': 'x'})
        self.assertContains(respuesta, 'alert alert-danger')


class OtrosFormulariosTests(TestCase):
    def test_un_formulario_de_staff_con_error(self):
        self.client.force_login(User.objects.create_user('jefe', password=CLAVE, is_staff=True))
        respuesta = self.client.post(reverse('propietarios:crear'), {'nombre': 'X', 'dni': '12', 'email': 'x@x.com'})
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('is-invalid', atributo(respuesta, 'id_dni', 'class'))
        self.assertIn('form-control', atributo(respuesta, 'id_dni', 'class'))
        self.assertContains(respuesta, 'id="id_dni_error"')


class CambiarContrasenaTests(TestCase):
    def setUp(self):
        self.user_ana = User.objects.create_user('ana', email='ana@correo.com', password=CLAVE)
        self.ana = Propietario.objects.create(nombre='Ana García', dni='30111222', email='a@a.com',
                                              usuario=self.user_ana)
        unidad = Unidad.objects.create(piso=1, depto='A', porcentaje=50, titular=self.ana)
        self.user_gaston = User.objects.create_user('gaston', password=CLAVE)
        Inquilino.objects.create(usuario=self.user_gaston, unidad=unidad, nombre='Gastón Ríos',
                                 dni='33444555', email='g@g.com')
        self.url = reverse('portal:cambiar_contrasena')

    def cambiar(self, actual=CLAVE, nueva=NUEVA, confirmacion=None):
        return self.client.post(self.url, {
            'old_password': actual, 'new_password1': nueva,
            'new_password2': nueva if confirmacion is None else confirmacion,
        })

    def test_url(self):
        self.assertEqual(self.url, '/mi-cuenta/contrasena/')

    def test_cambio_ok_sin_cerrar_la_sesion(self):
        self.client.force_login(self.user_ana)
        respuesta = self.cambiar()
        # fetch_redirect_response=False: si no, assertRedirects consume el mensaje.
        self.assertRedirects(respuesta, reverse('portal:mi_cuenta'), fetch_redirect_response=False)
        cuenta = self.client.get(reverse('portal:mi_cuenta'))      # la sesión sigue abierta
        self.assertEqual(cuenta.status_code, 200)
        self.assertContains(cuenta, 'Contraseña actualizada.')

        otro = Client()
        self.assertFalse(otro.login(username='ana', password=CLAVE))
        self.assertTrue(otro.login(username='ana', password=NUEVA))

    def test_actual_incorrecta(self):
        self.client.force_login(self.user_ana)
        respuesta = self.cambiar(actual='no-es-esta')
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'La contraseña actual no es correcta.')
        self.assertIn('is-invalid', atributo(respuesta, 'id_old_password', 'class'))
        self.user_ana.refresh_from_db()
        self.assertTrue(self.user_ana.check_password(CLAVE))

    def test_nueva_invalida(self):
        self.client.force_login(self.user_ana)
        respuesta = self.cambiar(nueva='12345678')
        self.assertContains(respuesta, 'La contraseña está formada completamente por dígitos.')
        respuesta = self.cambiar(confirmacion='otra-cosa-789')
        self.assertContains(respuesta, 'no coinciden')
        self.user_ana.refresh_from_db()
        self.assertTrue(self.user_ana.check_password(CLAVE))

    def test_sin_login_redirige_al_login(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('login')}?next={self.url}")

    def test_inquilino_tambien_puede(self):
        self.client.force_login(self.user_gaston)
        self.assertEqual(self.client.get(self.url).status_code, 200)
        self.assertRedirects(self.cambiar(), reverse('portal:mi_cuenta'))
        self.user_gaston.refresh_from_db()
        self.assertTrue(self.user_gaston.check_password(NUEVA))

    def test_staff_usa_el_admin(self):
        self.client.force_login(User.objects.create_user('jefe', password=CLAVE, is_staff=True))
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_formulario_con_ojito_y_checklist(self):
        self.client.force_login(self.user_ana)
        respuesta = self.client.get(self.url)
        self.assertEqual(atributo(respuesta, 'id_old_password', 'autocomplete'), 'current-password')
        self.assertEqual(atributo(respuesta, 'id_new_password1', 'autocomplete'), 'new-password')
        self.assertEqual(atributo(respuesta, 'id_new_password1', 'data-checklist'), 'id_new_password1_checklist')
        self.assertEqual(atributo(respuesta, 'id_new_password1', 'data-confirmacion'), 'id_new_password2')
        self.assertIsNone(atributo(respuesta, 'id_new_password1', 'data-campos-usuario'))
        valores = json.loads(atributo(respuesta, 'id_new_password1', 'data-valores-usuario'))
        self.assertEqual(valores, ['ana', 'ana@correo.com', 'Ana García'])
        self.assertContains(respuesta, 'id="id_new_password1_checklist"')
        self.assertContains(respuesta, 'contrasenas.js')

    def tarjeta_tu_cuenta(self, usuario):
        self.client.force_login(usuario)
        html = self.client.get(self.url).content.decode()
        inicio = html.index('<h2 class="card-titulo">Tu cuenta</h2>')
        return html[inicio:html.index('<h2 class="card-titulo">Consejos</h2>')]

    def test_tu_cuenta_de_un_propietario(self):
        Unidad.objects.create(piso=2, depto='B', porcentaje=10, titular=self.ana)
        tarjeta = self.tarjeta_tu_cuenta(self.user_ana)
        self.assertIn('<dd>ana</dd>', tarjeta)
        self.assertIn('<dd>Propietario</dd>', tarjeta)
        self.assertIn('<dt>Unidades</dt>', tarjeta)
        self.assertIn('1° A, 2° B', tarjeta)

    def test_tu_cuenta_de_un_inquilino(self):
        Unidad.objects.create(piso=2, depto='B', porcentaje=10, titular=self.ana)   # no es suya
        tarjeta = self.tarjeta_tu_cuenta(self.user_gaston)
        self.assertIn('<dd>gaston</dd>', tarjeta)
        self.assertIn('<dd>Inquilino</dd>', tarjeta)
        self.assertIn('<dt>Unidad</dt>', tarjeta)
        self.assertIn('1° A', tarjeta)
        self.assertNotIn('2° B', tarjeta)

    def test_labels_consejos_y_columnas(self):
        self.client.force_login(self.user_ana)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, '<label class="form-label" for="id_old_password">Contraseña actual</label>', html=True)
        self.assertContains(respuesta, '<label class="form-label" for="id_new_password1">Contraseña nueva</label>', html=True)
        self.assertContains(respuesta, '<label class="form-label" for="id_new_password2">Repetí la contraseña nueva</label>', html=True)
        self.assertNotContains(respuesta, 'Contraseña antigua')
        self.assertNotContains(respuesta, 'Confirmación de contraseña nueva')
        for consejo in ('Usá una frase fácil de recordar, por ejemplo tres palabras con guiones.',
                        'No uses tu nombre, tu DNI ni tu número de departamento.',
                        '¿La olvidaste? Pedile a la administración que te la restablezca.'):
            self.assertContains(respuesta, consejo)
        self.assertContains(respuesta, 'class="row g-3 align-items-start"')
        self.assertContains(respuesta, 'class="col-12 col-lg-7"')
        self.assertContains(respuesta, 'class="col-12 col-lg-5 d-flex flex-column gap-3"')

    def test_esta_en_el_menu_del_portal(self):
        for usuario in (self.user_ana, self.user_gaston):
            self.client.force_login(usuario)
            with self.subTest(usuario=usuario.username):
                cuenta = self.client.get(reverse('portal:mi_cuenta'))
                self.assertContains(cuenta, f'href="{self.url}"')
                self.assertContains(cuenta, 'Cambiar contraseña')
        pagina = self.client.get(self.url)
        self.assertContains(pagina, 'sidebar-link activo" href="/mi-cuenta/contrasena/"')
