from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from django.urls import reverse

from cancha.models import Cancha
from geografia.models import Ciudad, Pais, Provincia, Sede


def datos(**extra):
    d = {"numero_cancha": 1, "deporte": "Fútbol 5", "cantidad_jugadores": 10,
         "precio": "15000.00", "descripcion": "Césped sintético"}
    d.update(extra)
    return d


def crear_sede():
    pais = Pais.objects.create(nombre="Argentina")
    prov = Provincia.objects.create(nombre="Buenos Aires", pais=pais)
    ciudad = Ciudad.objects.create(nombre="La Plata", provincia=prov, cod_postal="1900")
    return Sede.objects.create(nombre="Club Centro", direccion="Calle 7 123", ciudad=ciudad)


class CanchaModelTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()

    def test_str(self):
        self.assertEqual(str(Cancha(numero_cancha=3, deporte="Pádel")), "Cancha 3 - Pádel")

    def test_numero_no_puede_ser_negativo(self):
        c = Cancha(**{**datos(), "numero_cancha": -1, "sede": self.sede})
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_jugadores_minimo_uno(self):
        c = Cancha(**{**datos(), "cantidad_jugadores": 0, "sede": self.sede})
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_precio_no_negativo(self):
        c = Cancha(**{**datos(), "precio": Decimal("-1"), "sede": self.sede})
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_sede_es_obligatoria(self):
        c = Cancha(**datos())
        with self.assertRaises(ValidationError):
            c.full_clean()


class CanchaViewsTest(TestCase):
    def setUp(self):
        self.sede = crear_sede()
        self.cancha = Cancha.objects.create(**datos(), sede=self.sede)
        staff = get_user_model().objects.create_user('staffcrud', password='x', is_staff=True)
        self.client.force_login(staff)

    def test_lista_y_formularios(self):
        for nombre, args in [("lista", []), ("crear_cancha", []),
                              ("editar_cancha", [self.cancha.pk]), ("eliminar_cancha", [self.cancha.pk])]:
            r = self.client.get(reverse(f"cancha:{nombre}", args=args))
            self.assertEqual(r.status_code, 200, nombre)

    def test_crear_por_post(self):
        datos_post = datos(numero_cancha=2)
        datos_post["sede"] = self.sede.pk
        r = self.client.post(reverse("cancha:crear_cancha"), datos_post, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Cancha.objects.count(), 2)

    def test_crear_invalida_no_guarda(self):
        datos_post = datos(numero_cancha=-1)
        datos_post["sede"] = self.sede.pk
        r = self.client.post(reverse("cancha:crear_cancha"), datos_post)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Cancha.objects.count(), 1)

    def test_eliminar(self):
        self.client.post(reverse("cancha:eliminar_cancha", args=[self.cancha.pk]))
        self.assertFalse(Cancha.objects.exists())

    def test_editar_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse("cancha:editar_cancha", args=[999])).status_code, 404)


class CanchaPermisosTest(TestCase):
    """El listado es público; crear/editar/eliminar son solo de admin."""

    def setUp(self):
        self.sede = crear_sede()
        self.cancha = Cancha.objects.create(**datos(), sede=self.sede)

    def test_listado_es_publico(self):
        self.assertEqual(self.client.get(reverse("cancha:lista")).status_code, 200)

    def test_anonimo_no_puede_crear_editar_ni_eliminar(self):
        for nombre, args in [("crear_cancha", []), ("editar_cancha", [self.cancha.pk]),
                              ("eliminar_cancha", [self.cancha.pk])]:
            r = self.client.get(reverse(f"cancha:{nombre}", args=args))
            self.assertEqual(r.status_code, 302, nombre)

    def test_usuario_comun_no_puede_crear_editar_ni_eliminar(self):
        comun = get_user_model().objects.create_user('comuncancha', password='x')
        self.client.force_login(comun)
        for nombre, args in [("crear_cancha", []), ("editar_cancha", [self.cancha.pk]),
                              ("eliminar_cancha", [self.cancha.pk])]:
            r = self.client.get(reverse(f"cancha:{nombre}", args=args))
            self.assertEqual(r.status_code, 403, nombre)

    def test_anonimo_no_puede_eliminar_por_post(self):
        self.client.post(reverse("cancha:eliminar_cancha", args=[self.cancha.pk]))
        self.assertTrue(Cancha.objects.filter(pk=self.cancha.pk).exists())


class CanchaIntegracionTest(TestCase):
    """Conexión de cancha con geografia y con el resto del sitio."""

    def setUp(self):
        self.sede = crear_sede()
        self.cancha = Cancha.objects.create(**datos(), sede=self.sede)
        staff = get_user_model().objects.create_user('staff', password='x', is_staff=True)
        self.client.force_login(staff)

    def test_sede_lista_sus_canchas(self):
        self.assertIn(self.cancha, self.sede.canchas.all())

    def test_listado_muestra_su_sede(self):
        r = self.client.get(reverse("cancha:lista"))
        self.assertContains(r, "Club Centro")

    def test_sede_con_canchas_no_se_elimina(self):
        with self.assertRaises(ProtectedError):
            self.sede.delete()

    def test_mismo_menu_en_las_cuatro_apps(self):
        for nombre in ["cliente:lista", "cancha:lista", "reserva:reserva_list", "geografia:pais_lista"]:
            html = self.client.get(reverse(nombre)).content.decode()
            for etiqueta in ["Clientes", "Canchas", "Reservas", "Geografía"]:
                self.assertIn(etiqueta, html, nombre)
