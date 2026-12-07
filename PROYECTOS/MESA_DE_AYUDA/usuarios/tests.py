from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from . import servicios
from .models import Rol, Usuario

CLAVE = "Clave.Segura2026"


def rol(nombre="Usuario externo", interno=False):
    return Rol.objects.get_or_create(nombre=nombre, defaults={"interno": interno})[0]


def crear(nombre="Ana Pérez", legajo="12345", email="ana@utn.edu.ar", rol_usuario=None):
    return servicios.crear_usuario(nombre=nombre, legajo=legajo, email=email,
                                   rol=rol_usuario or rol(), clave=CLAVE)


class UsuarioModeloTests(TestCase):
    def test_usuario_valido_crea_su_cuenta(self):
        usuario = crear()
        self.assertEqual(usuario.user.username, "12345")
        self.assertTrue(usuario.user.check_password(CLAVE))
        self.assertFalse(usuario.es_interno)

    def test_legajo_con_letras_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            crear(legajo="12A45")
        self.assertIn("legajo", ctx.exception.message_dict)

    def test_legajo_muy_corto_es_invalido(self):
        with self.assertRaises(ValidationError):
            crear(legajo="123")

    def test_legajo_repetido_es_invalido(self):
        crear()
        with self.assertRaises(ValidationError) as ctx:
            crear(email="otra@utn.edu.ar")
        self.assertIn("legajo", ctx.exception.message_dict)

    def test_nombre_en_blanco_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            crear(nombre="   ")
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_email_invalido(self):
        with self.assertRaises(ValidationError):
            crear(email="no-es-un-mail")

    def test_clave_debil_es_invalida(self):
        with self.assertRaises(ValidationError):
            servicios.crear_usuario(nombre="Ana Pérez", legajo="12345", email="ana@utn.edu.ar",
                                    rol=rol(), clave="123")
        self.assertFalse(get_user_model().objects.exists())

    def test_modificar_legajo_actualiza_la_cuenta(self):
        usuario = crear()
        usuario.legajo = "99999"
        servicios.actualizar_usuario(usuario, clave="Otra.Clave2026")
        usuario.user.refresh_from_db()
        self.assertEqual(usuario.user.username, "99999")
        self.assertTrue(usuario.user.check_password("Otra.Clave2026"))


class UsuarioVistasTests(TestCase):
    def setUp(self):
        self.interno = crear(nombre="Laura Sosa", legajo="20001", email="laura@soporte.com",
                             rol_usuario=rol("Soporte", interno=True))
        self.client.login(username="20001", password=CLAVE)

    def test_sin_ingresar_redirige_al_login(self):
        self.client.logout()
        respuesta = self.client.get(reverse("usuarios:listado"))
        self.assertRedirects(respuesta, f"{reverse('login')}?next={reverse('usuarios:listado')}")

    def test_un_externo_no_entra_a_usuarios(self):
        crear()
        self.client.login(username="12345", password=CLAVE)
        respuesta = self.client.get(reverse("usuarios:listado"))
        self.assertRedirects(respuesta, reverse("inicio"))

    def test_listado_responde_para_internos(self):
        respuesta = self.client.get(reverse("usuarios:listado"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, "base.html")

    def test_alta_por_formulario_y_luego_ingresa(self):
        respuesta = self.client.post(reverse("usuarios:alta"), {
            "nombre": "Juan Gómez", "legajo": "5555", "email": "juan@utn.edu.ar",
            "rol": rol().pk, "clave1": CLAVE, "clave2": CLAVE,
        }, follow=True)
        self.assertContains(respuesta, "Se dio de alta")
        self.client.logout()
        self.assertTrue(self.client.login(username="5555", password=CLAVE))

    def test_alta_con_claves_distintas_no_guarda(self):
        self.client.post(reverse("usuarios:alta"), {
            "nombre": "Juan Gómez", "legajo": "5555", "email": "juan@utn.edu.ar",
            "rol": rol().pk, "clave1": CLAVE, "clave2": "otra",
        })
        self.assertFalse(Usuario.objects.filter(legajo="5555").exists())

    def test_eliminar_borra_tambien_la_cuenta(self):
        usuario = crear()
        self.client.post(reverse("usuarios:baja", args=[usuario.pk]))
        self.assertFalse(Usuario.objects.filter(pk=usuario.pk).exists())
        self.assertFalse(get_user_model().objects.filter(username="12345").exists())

    def test_no_se_puede_eliminar_a_si_mismo(self):
        self.client.post(reverse("usuarios:baja", args=[self.interno.pk]))
        self.assertTrue(Usuario.objects.filter(pk=self.interno.pk).exists())


class RolTests(TestCase):
    def test_rol_valido(self):
        nuevo = Rol(nombre="Área Administrativa", interno=True)
        nuevo.full_clean()
        nuevo.save()
        self.assertEqual(str(nuevo), "Área Administrativa")

    def test_nombre_de_rol_obligatorio(self):
        with self.assertRaises(ValidationError) as ctx:
            Rol(nombre="   ").full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_nombre_de_rol_repetido_es_invalido(self):
        rol("Soporte", interno=True)
        with self.assertRaises(ValidationError):
            Rol(nombre="Soporte").full_clean()

    def test_no_se_cambia_interno_si_el_rol_tiene_usuarios(self):
        soporte = rol("Soporte", interno=True)
        crear(rol_usuario=soporte)
        soporte.interno = False
        with self.assertRaises(ValidationError) as ctx:
            soporte.full_clean()
        self.assertIn("interno", ctx.exception.message_dict)

    def test_el_rol_define_si_el_usuario_es_interno(self):
        self.assertFalse(crear().es_interno)
        otro = crear(nombre="Pablo Courtis", legajo="20002", email="pablo@utn.edu.ar",
                     rol_usuario=rol("Área Administrativa", interno=True))
        self.assertTrue(otro.es_interno)


class RolVistasTests(TestCase):
    def setUp(self):
        crear(nombre="Laura Sosa", legajo="20001", email="laura@soporte.com", rol_usuario=rol("Soporte", interno=True))
        self.client.login(username="20001", password=CLAVE)

    def test_crud_de_roles(self):
        self.client.post(reverse("usuarios:rol_alta"), {"nombre": "Compras", "interno": "on"})
        compras = Rol.objects.get(nombre="Compras")
        self.assertTrue(compras.interno)

        self.client.post(reverse("usuarios:rol_editar", args=[compras.pk]),
                         {"nombre": "Compras y Suministros", "interno": "on"})
        compras.refresh_from_db()
        self.assertEqual(compras.nombre, "Compras y Suministros")

        self.client.post(reverse("usuarios:rol_baja", args=[compras.pk]))
        self.assertFalse(Rol.objects.filter(pk=compras.pk).exists())

    def test_no_se_borra_un_rol_con_usuarios(self):
        soporte = Rol.objects.get(nombre="Soporte")
        self.client.post(reverse("usuarios:rol_baja", args=[soporte.pk]))
        self.assertTrue(Rol.objects.filter(pk=soporte.pk).exists())
