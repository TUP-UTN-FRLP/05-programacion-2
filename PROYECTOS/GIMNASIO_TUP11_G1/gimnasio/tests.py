from datetime import time

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from avisos.models import Aviso, Tipo
from avisos.servicios import enviar_aviso
from clases.models import Clase, Dia
from inscripciones.servicios import inscribir_socio
from socios.models import Socio

CLAVE = 'Gimnasio.2026'


# Cifrado rápido, solo para que los tests no tarden
@override_settings(PASSWORD_HASHERS=[
    'django.contrib.auth.hashers.MD5PasswordHasher'
])
class BaseTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            'staff', password=CLAVE, is_staff=True
        )
        cls.staff.groups.add(Group.objects.get(name='Staff'))
        cls.entrenador = User.objects.create_user(
            'entrenador', password=CLAVE, is_staff=True
        )
        cls.entrenador.groups.add(Group.objects.get(name='Entrenadores'))
        cls.socios = [
            Socio.objects.create(
                nombre='Ana', apellido=f'Paz{chr(65 + n)}',
                dni=str(30000000 + n), telefono=f'22155500{n:02}',
            )
            for n in range(25)
        ]
        cls.socio = cls.socios[0]
        cls.socio.usuario.set_password(CLAVE)
        cls.socio.usuario.save()
        cls.socio.clave_cambiada = True
        cls.socio.save()
        for hora in range(6, 21):
            clase = Clase.objects.create(
                actividad='Yoga', horario=time(hora), cupo_maximo=20
            )
            clase.dias.add(Dia.objects.get(numero=1))
        cls.clase = Clase.objects.first()
        for socio in cls.socios[1:16]:
            cls.inscripcion = inscribir_socio(socio, cls.clase)


class PaginacionTests(BaseTests):
    def setUp(self):
        self.client.force_login(self.staff)

    def test_listas_del_staff_muestran_de_a_10(self):
        for n in range(12):
            enviar_aviso(
                Aviso(tipo=Tipo.MENSAJE, titulo=str(n), mensaje='x'), []
            )
        for ruta, nombre in [
            (reverse('socios:lista'), 'socios'),
            (reverse('clases:lista'), 'clases'),
            (reverse('inscripciones:lista'), 'inscripciones'),
            (reverse('avisos:lista'), 'avisos'),
            (reverse('clases:inscriptos', args=[self.clase.pk]),
             'inscripciones'),
        ]:
            with self.subTest(ruta):
                respuesta = self.client.get(ruta)
                self.assertEqual(len(respuesta.context[nombre]), 10)
                self.assertContains(respuesta, 'aria-label="Página 2"')

    def test_por_defecto_muestra_primero_lo_mas_nuevo(self):
        respuesta = self.client.get(reverse('socios:lista'))
        self.assertEqual(respuesta.context['socios'][0], self.socios[24])

    def test_clases_para_inscribirse_de_a_5(self):
        self.client.force_login(self.socio.usuario)
        respuesta = self.client.get(reverse('clases_disponibles'), {'dia': 1})
        self.assertEqual(len(respuesta.context['clases']), 5)

    def test_paginas_recorren_todos_los_socios_sin_repetir(self):
        vistos = []
        for pagina in (1, 2, 3):
            respuesta = self.client.get(
                reverse('socios:lista'), {'page': pagina}
            )
            vistos += [socio.pk for socio in respuesta.context['socios']]
        self.assertEqual(len(vistos), 25)
        self.assertEqual(len(set(vistos)), 25)

    def test_busca_en_todos_y_no_solo_en_la_pagina(self):
        ultimo = self.socios[24]
        respuesta = self.client.get(
            reverse('socios:lista'), {'buscar': ultimo.dni}
        )
        self.assertEqual(list(respuesta.context['socios']), [ultimo])

    def test_la_pagina_siguiente_conserva_el_filtro(self):
        respuesta = self.client.get(reverse('socios:lista'), {'buscar': 'paz'})
        self.assertContains(respuesta, '?buscar=paz&amp;page=2')

    def test_ordena_por_columna_en_los_dos_sentidos(self):
        for orden, esperado in (('dni', 0), ('-dni', 24)):
            with self.subTest(orden):
                respuesta = self.client.get(
                    reverse('socios:lista'), {'orden': orden}
                )
                self.assertEqual(
                    respuesta.context['socios'][0], self.socios[esperado]
                )

    def test_ordena_bien_los_apellidos_con_tilde(self):
        Socio.objects.filter(pk=self.socios[5].pk).update(apellido='Álvarez')
        respuesta = self.client.get(
            reverse('socios:lista'), {'orden': 'apellido'}
        )
        self.assertEqual(respuesta.context['socios'][0], self.socios[5])

    def test_valores_invalidos_no_rompen_las_listas(self):
        for ruta in ('socios:lista', 'clases:lista', 'inscripciones:lista'):
            for valor in ('abc', '-1', '9999', '²'):
                with self.subTest(ruta=ruta, valor=valor):
                    respuesta = self.client.get(reverse(ruta), {
                        'page': valor, 'dias': valor, 'clase': valor,
                        'orden': valor,
                    })
                    self.assertEqual(respuesta.status_code, 200)


class PermisosTests(BaseTests):
    def rutas_staff(self):
        clase, inscripcion = [self.clase.pk], [self.inscripcion.pk]
        socio = [self.socio.pk]
        return [
            reverse(nombre, args=args) for nombre, args in [
                ('gestion', []), ('socios:lista', []), ('socios:crear', []),
                ('socios:editar', socio), ('socios:baja', socio),
                ('socios:alta', socio), ('clases:lista', []),
                ('clases:crear', []), ('clases:editar', clase),
                ('clases:cancelar', clase), ('clases:inscriptos', clase),
                ('inscripciones:lista', []), ('inscripciones:crear', []),
                ('inscripciones:detalle', inscripcion),
                ('inscripciones:baja', inscripcion),
                ('inscripciones:baja_clase', clase),
                ('avisos:lista', []), ('avisos:crear', []),
            ]
        ]

    def test_sin_sesion_gestion_pide_ingresar(self):
        for ruta in self.rutas_staff():
            for metodo in (self.client.get, self.client.post):
                with self.subTest(ruta):
                    self.assertRedirects(
                        metodo(ruta), f'/ingresar/?next={ruta}'
                    )

    def test_socio_no_entra_a_gestion(self):
        self.client.force_login(self.socio.usuario)
        for ruta in self.rutas_staff():
            for metodo in (self.client.get, self.client.post):
                with self.subTest(ruta):
                    self.assertEqual(metodo(ruta).status_code, 403)
        self.socio.refresh_from_db()
        self.assertTrue(self.socio.activo)

    def test_entrenador_maneja_clases_y_manda_mensajes(self):
        self.clase.entrenador = self.entrenador
        self.clase.save()
        self.client.force_login(self.entrenador)
        puede = {
            '/gestion/', reverse('clases:lista'), reverse('clases:crear'),
            reverse('clases:editar', args=[self.clase.pk]),
            reverse('clases:cancelar', args=[self.clase.pk]),
            reverse('clases:inscriptos', args=[self.clase.pk]),
            reverse('avisos:crear'),
        }
        for ruta in self.rutas_staff():
            with self.subTest(ruta):
                esperado = 200 if ruta in puede else 403
                self.assertEqual(self.client.get(ruta).status_code, esperado)

    def test_entrenador_solo_manda_mensajes_comunes(self):
        self.clase.entrenador = self.entrenador
        self.clase.save()
        self.client.force_login(self.entrenador)
        self.client.post(reverse('avisos:crear'), {
            'tipo': 'promocion', 'titulo': 'Hola', 'mensaje': 'Clase extra',
            'clase': self.clase.pk,
        })
        self.assertEqual(Aviso.objects.get().tipo, 'mensaje')

    def test_menu_del_entrenador_muestra_solo_clases(self):
        self.client.force_login(self.entrenador)
        respuesta = self.client.get(reverse('gestion'))
        self.assertContains(respuesta, reverse('clases:lista'))
        for nombre in ('socios:lista', 'inscripciones:lista', 'avisos:lista'):
            with self.subTest(nombre):
                self.assertNotContains(respuesta, f'href="{reverse(nombre)}"')

    def test_menu_muestra_solo_lo_autorizado(self):
        self.client.force_login(self.socio.usuario)
        respuesta = self.client.get(reverse('mi_cuenta'))
        self.assertNotContains(respuesta, '/gestion/')
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse('mi_cuenta')), '/gestion/')

    def test_sin_cambiar_la_clave_no_usa_su_cuenta(self):
        self.client.force_login(self.socios[1].usuario)
        for nombre in (
            'mi_semana', 'clases_disponibles', 'mi_cuenta', 'cambiar_usuario',
        ):
            with self.subTest(nombre):
                self.assertRedirects(
                    self.client.get(reverse(nombre)), reverse('cambiar_clave')
                )


class SesionTests(BaseTests):
    def ingresar(self, cliente):
        return cliente.post(reverse('login'), {
            'username': self.socio.dni, 'password': CLAVE
        })

    def test_datos_incorrectos_muestran_mensaje_propio(self):
        respuesta = self.client.post(reverse('login'), {
            'username': self.socio.dni, 'password': 'otra-clave'
        })
        self.assertContains(
            respuesta, 'El usuario o la contraseña no son correctos.'
        )

    def test_socio_dado_de_baja_sabe_por_que_no_entra(self):
        self.socio.activo = False
        self.socio.save()
        respuesta = self.ingresar(self.client)
        self.assertContains(respuesta, 'está dada de baja')
        # Con la contraseña mal no se revela que la cuenta existe
        respuesta = self.client.post(reverse('login'), {
            'username': self.socio.dni, 'password': 'otra-clave'
        })
        self.assertNotContains(respuesta, 'dada de baja')

    def test_guarda_el_navegador_de_cada_sesion(self):
        opera = Client(headers={
            'user-agent': 'Mozilla/5.0 (Windows NT 10.0) Chrome/157 '
                          'Safari/537.36 OPR/140.0'
        })
        celular = Client(headers={
            'user-agent': 'Mozilla/5.0 (Linux; Android 15) Chrome/157 '
                          'Mobile Safari/537.36'
        })
        self.ingresar(opera)
        self.ingresar(celular)
        self.assertEqual(opera.session['navegador'], 'Opera en Windows')
        self.assertEqual(celular.session['navegador'], 'Chrome en Android')
        self.assertNotEqual(
            opera.session.session_key, celular.session.session_key
        )

    def test_con_sesion_iniciada_no_vuelve_a_mostrar_ingresar(self):
        self.ingresar(self.client)
        self.assertRedirects(
            self.client.get(reverse('login')), reverse('al_ingresar'),
            target_status_code=302,
        )

    def test_las_paginas_no_quedan_guardadas_en_el_navegador(self):
        respuesta = self.client.get(reverse('inicio'))
        self.assertIn('no-store', respuesta['Cache-Control'])

    def test_formulario_vencido_no_muestra_error_403(self):
        cliente = Client(enforce_csrf_checks=True)
        respuesta = cliente.post(reverse('login'), {})
        self.assertRedirects(
            respuesta, reverse('al_ingresar'), target_status_code=302
        )

    def test_socio_dado_de_baja_pierde_la_sesion(self):
        self.ingresar(self.client)
        self.socio.activo = False
        self.socio.save()
        respuesta = self.client.get(reverse('clases_disponibles'))
        self.assertEqual(respuesta.status_code, 302)
        self.assertIn('/ingresar/', respuesta.url)
