from django.contrib.auth.models import User
from django.contrib.messages import get_messages
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Huesped


def crear_huesped(**kwargs):
    """Atajo para armar un huésped válido; cada test pisa lo que necesita."""
    datos = {
        "nombre": "Lucía Pérez",
        "documento": "AB123456",
        "pais": "Argentina",
        "email": "lucia@example.com",
    }
    datos.update(kwargs)
    return Huesped.objects.create(**datos)


class HuespedModeloTest(TestCase):
    """Validaciones del modelo: RV-01, RV-02, RV-03 y baja lógica (D-05)."""

    def setUp(self):
        self.huesped = Huesped(
            nombre="Lucía Pérez", documento="AB123456", pais="Argentina"
        )

    def test_huesped_valido_pasa_full_clean(self):
        self.huesped.full_clean()  # no debe lanzar nada

    def test_documento_con_simbolos_es_invalido(self):
        self.huesped.documento = "12.345.678"

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()

        self.assertIn("documento", ctx.exception.message_dict)

    def test_documento_de_cinco_caracteres_es_invalido(self):
        self.huesped.documento = "AB123"

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()

        self.assertIn("documento", ctx.exception.message_dict)

    def test_documento_se_guarda_en_mayusculas(self):
        self.huesped.documento = "ab123456"

        self.huesped.full_clean()
        self.huesped.save()

        self.huesped.refresh_from_db()
        self.assertEqual(self.huesped.documento, "AB123456")

    def test_documento_repetido_es_invalido(self):
        crear_huesped(documento="AB123456")
        repetido = Huesped(nombre="Otra Persona", documento="ab123456", pais="Chile")

        with self.assertRaises(ValidationError) as ctx:
            repetido.full_clean()

        self.assertIn("documento", ctx.exception.message_dict)
        self.assertEqual(Huesped.objects.count(), 1)

    def test_nombre_solo_con_espacios_es_invalido(self):
        self.huesped.nombre = "     "

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()

        self.assertIn("nombre", ctx.exception.message_dict)

    def test_varios_campos_invalidos_se_informan_juntos(self):
        self.huesped.nombre = "   "
        self.huesped.pais = "   "

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.clean()

        self.assertEqual(set(ctx.exception.message_dict), {"nombre", "pais"})

    def test_documento_de_6_caracteres_es_valido(self):
        self.huesped.documento = "AB1234"
        self.huesped.full_clean()

    def test_documento_de_15_caracteres_es_valido(self):
        self.huesped.documento = "A" * 15
        self.huesped.full_clean()

    def test_documento_de_16_caracteres_es_invalido(self):
        self.huesped.documento = "A" * 16

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()

        self.assertIn("documento", ctx.exception.message_dict)

    def test_pais_vacio_es_invalido(self):
        self.huesped.pais = ""

        with self.assertRaises(ValidationError) as ctx:
            self.huesped.full_clean()

        self.assertIn("pais", ctx.exception.message_dict)

    def test_str_muestra_nombre_y_documento(self):
        self.assertEqual(str(self.huesped), "Lucía Pérez (AB123456)")

    def test_dar_de_baja_y_reactivar_cambian_activo(self):
        huesped = crear_huesped()
        self.assertTrue(huesped.activo)

        huesped.dar_de_baja()
        huesped.refresh_from_db()
        self.assertFalse(huesped.activo)

        huesped.reactivar()
        huesped.refresh_from_db()
        self.assertTrue(huesped.activo)


class HuespedVistasTest(TestCase):
    """CRUD del huésped con el personal logueado."""

    def setUp(self):
        self.usuario = User.objects.create_user(username="personal", password="clave-segura-123")
        self.client.login(username="personal", password="clave-segura-123")
        self.huesped = crear_huesped()
        self.datos_validos = {
            "nombre": "Mateo Silva",
            "documento": "XY987654",
            "pais": "Uruguay",
            "email": "mateo@example.com",
        }

    def test_listado_muestra_solo_activos_por_defecto(self):
        crear_huesped(nombre="Baja Persona", documento="BAJA1234", activo=False)

        respuesta = self.client.get(reverse("huespedes:listar_huespedes"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Lucía Pérez")
        self.assertNotContains(respuesta, "Baja Persona")

    def test_busqueda_por_documento_filtra(self):
        crear_huesped(nombre="Mateo Silva", documento="XY987654")

        respuesta = self.client.get(
            reverse("huespedes:listar_huespedes"), {"q": "XY9876"}
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Mateo Silva")
        self.assertNotContains(respuesta, "Lucía Pérez")

    def test_crear_huesped_valido_redirige_al_detalle(self):
        respuesta = self.client.post(
            reverse("huespedes:crear_huesped"), self.datos_validos
        )

        nuevo = Huesped.objects.get(documento="XY987654")
        self.assertRedirects(
            respuesta, reverse("huespedes:detalle_huesped", args=[nuevo.pk])
        )
        mensajes = [str(m) for m in get_messages(respuesta.wsgi_request)]
        self.assertIn("Se registró a Mateo Silva.", mensajes)

    def test_crear_huesped_invalido_no_guarda_y_muestra_error(self):
        self.datos_validos["documento"] = "12"

        respuesta = self.client.post(
            reverse("huespedes:crear_huesped"), self.datos_validos
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context["form"].errors.get("documento"))
        self.assertEqual(Huesped.objects.count(), 1)

    def test_error_de_nombre_aparece_una_sola_vez(self):
        self.datos_validos["nombre"] = ""

        respuesta = self.client.post(
            reverse("huespedes:crear_huesped"), self.datos_validos
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(respuesta.context["form"].errors["nombre"]), 1)

    def test_editar_huesped_guarda_cambios(self):
        datos = {
            "nombre": "Lucía Pérez Gómez",
            "documento": "AB123456",
            "pais": "Chile",
            "email": "lucia@example.com",
        }

        respuesta = self.client.post(
            reverse("huespedes:editar_huesped", args=[self.huesped.pk]), datos
        )

        self.assertRedirects(
            respuesta, reverse("huespedes:detalle_huesped", args=[self.huesped.pk])
        )
        self.huesped.refresh_from_db()
        self.assertEqual(self.huesped.pais, "Chile")
        self.assertEqual(self.huesped.nombre, "Lucía Pérez Gómez")

    def test_editar_invalido_mantiene_titulo_con_el_nombre_guardado(self):
        crear_huesped(nombre="Otro Huésped", documento="ZZ111111")
        datos = {
            "nombre": "Martin Cambiado",
            "documento": "ZZ111111",  # duplicado
            "pais": "Argentina",
            "email": "lucia@example.com",
        }

        respuesta = self.client.post(
            reverse("huespedes:editar_huesped", args=[self.huesped.pk]), datos
        )

        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("Lucía Pérez", respuesta.context["titulo"])
        self.assertNotIn("Martin Cambiado", respuesta.context["titulo"])

    def test_baja_por_get_muestra_confirmacion_sin_cambiar(self):
        respuesta = self.client.get(
            reverse("huespedes:dar_de_baja_huesped", args=[self.huesped.pk])
        )

        self.assertEqual(respuesta.status_code, 200)
        self.huesped.refresh_from_db()
        self.assertTrue(self.huesped.activo)

    def test_baja_por_post_desactiva(self):
        respuesta = self.client.post(
            reverse("huespedes:dar_de_baja_huesped", args=[self.huesped.pk])
        )

        self.assertRedirects(
            respuesta, reverse("huespedes:detalle_huesped", args=[self.huesped.pk])
        )
        self.huesped.refresh_from_db()
        self.assertFalse(self.huesped.activo)

    def test_baja_de_un_inactivo_redirige_con_aviso(self):
        self.huesped.dar_de_baja()

        respuesta = self.client.get(
            reverse("huespedes:dar_de_baja_huesped", args=[self.huesped.pk])
        )

        self.assertRedirects(
            respuesta, reverse("huespedes:detalle_huesped", args=[self.huesped.pk])
        )
        self.assertTrue(list(get_messages(respuesta.wsgi_request)))

    def test_reactivar_por_get_devuelve_405(self):
        self.huesped.dar_de_baja()

        respuesta = self.client.get(
            reverse("huespedes:reactivar_huesped", args=[self.huesped.pk])
        )

        self.assertEqual(respuesta.status_code, 405)
        self.huesped.refresh_from_db()
        self.assertFalse(self.huesped.activo)

    def test_reactivar_por_post_activa(self):
        self.huesped.dar_de_baja()

        respuesta = self.client.post(
            reverse("huespedes:reactivar_huesped", args=[self.huesped.pk])
        )

        self.assertRedirects(
            respuesta, reverse("huespedes:detalle_huesped", args=[self.huesped.pk])
        )
        self.huesped.refresh_from_db()
        self.assertTrue(self.huesped.activo)

    def test_detalle_inexistente_devuelve_404_propio(self):
        respuesta = self.client.get(reverse("huespedes:detalle_huesped", args=[9999]))

        self.assertEqual(respuesta.status_code, 404)
    
    def test_listado_muestra_total_de_huespedes(self):
        response = self.client.get(reverse('huespedes:lista'))
        self.assertContains(response, "Total de huéspedes: 1")


class HuespedAdminTest(TestCase):
    """Admin de huéspedes (RF-09): listado, sin borrado y acción de baja."""

    def setUp(self):
        User.objects.create_superuser("admin", "admin@example.com", "clave-segura-123")
        self.client.login(username="admin", password="clave-segura-123")
        self.huesped = crear_huesped()

    def test_admin_lista_huespedes_para_superusuario(self):
        respuesta = self.client.get(reverse("admin:huespedes_huesped_changelist"))

        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "AB123456")

    def test_admin_no_permite_borrar_huespedes(self):
        respuesta = self.client.get(
            reverse("admin:huespedes_huesped_delete", args=[self.huesped.pk])
        )

        self.assertEqual(respuesta.status_code, 403)

    def test_admin_accion_dar_de_baja(self):
        self.client.post(
            reverse("admin:huespedes_huesped_changelist"),
            {"action": "dar_de_baja", "_selected_action": [self.huesped.pk]},
        )

        self.huesped.refresh_from_db()
        self.assertFalse(self.huesped.activo)


class HuespedLoginTest(TestCase):
    """La gestión de huéspedes exige login (RF-08)."""

    def test_listado_sin_login_redirige_al_login(self):
        url = reverse("huespedes:listar_huespedes")

        respuesta = self.client.get(url)

        self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")

    def test_alta_sin_login_redirige_al_login(self):
        url = reverse("huespedes:crear_huesped")

        respuesta = self.client.post(
            url, {"nombre": "Ana Ruiz", "documento": "ZZ123456", "pais": "Perú"}
        )

        self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")
        self.assertEqual(Huesped.objects.count(), 0)