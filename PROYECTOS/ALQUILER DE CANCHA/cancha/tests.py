from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from cancha.models import Cancha
from geografia.models import Ciudad, Pais, Provincia, Sede


def datos(**extra):
    d = {"numero_cancha": 1, "deporte": "Fútbol 5", "cantidad_jugadores": 10,
         "precio": "15000.00", "descripcion": "Césped sintético"}
    d.update(extra)
    return d


class CanchaModelTest(TestCase):
    def test_str(self):
        self.assertEqual(str(Cancha(numero_cancha=3, deporte="Pádel")), "Cancha 3 - Pádel")

    def test_numero_debe_ser_positivo(self):
        c = Cancha(**{**datos(), "numero_cancha": 0})
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_jugadores_minimo_uno(self):
        c = Cancha(**{**datos(), "cantidad_jugadores": 0})
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_precio_no_negativo(self):
        c = Cancha(**{**datos(), "precio": Decimal("-1")})
        with self.assertRaises(ValidationError):
            c.full_clean()

    def test_sede_es_opcional(self):
        Cancha(**datos()).full_clean()


class CanchaViewsTest(TestCase):
    def setUp(self):
        pais = Pais.objects.create(nombre="Argentina")
        prov = Provincia.objects.create(nombre="Buenos Aires", pais=pais)
        self.ciudad = Ciudad.objects.create(nombre="La Plata", provincia=prov, cod_postal="1900")
        self.cancha = Cancha.objects.create(**datos())

    def test_lista_detalle_y_formularios(self):
        for nombre, args in [("lista", []), ("crear", []), ("detalle", [self.cancha.pk]),
                             ("editar", [self.cancha.pk]), ("eliminar", [self.cancha.pk])]:
            r = self.client.get(reverse(f"cancha:{nombre}", args=args))
            self.assertEqual(r.status_code, 200, nombre)

    def test_crear_por_post(self):
        r = self.client.post(reverse("cancha:crear"), datos(numero_cancha=2), follow=True)
        self.assertContains(r, "Cancha creada correctamente")
        self.assertEqual(Cancha.objects.count(), 2)

    def test_crear_invalida_muestra_errores(self):
        r = self.client.post(reverse("cancha:crear"), datos(numero_cancha=0))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Cancha.objects.count(), 1)

    def test_eliminar(self):
        self.client.post(reverse("cancha:eliminar", args=[self.cancha.pk]))
        self.assertFalse(Cancha.objects.exists())

    def test_detalle_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse("cancha:detalle", args=[999])).status_code, 404)


class CanchaIntegracionTest(TestCase):
    """Conexión de cancha con geografia y con el resto del sitio."""

    def setUp(self):
        pais = Pais.objects.create(nombre="Argentina")
        prov = Provincia.objects.create(nombre="Buenos Aires", pais=pais)
        ciudad = Ciudad.objects.create(nombre="La Plata", provincia=prov, cod_postal="1900")
        self.sede = Sede.objects.create(nombre="Club Centro", direccion="Calle 7 123", ciudad=ciudad)
        self.cancha = Cancha.objects.create(**datos(), sede=self.sede)

    def test_sede_lista_sus_canchas(self):
        r = self.client.get(reverse("geografia:sede_detalle", args=[self.sede.pk]))
        self.assertContains(r, "Cancha 1 - Fútbol 5")

    def test_cancha_muestra_su_sede(self):
        r = self.client.get(reverse("cancha:detalle", args=[self.cancha.pk]))
        self.assertContains(r, "Club Centro")

    def test_sede_con_canchas_no_se_elimina(self):
        from django.db.models import ProtectedError
        with self.assertRaises(ProtectedError):
            self.sede.delete()

    def test_mismo_menu_en_las_cuatro_apps(self):
        for nombre in ["cliente:lista", "cancha:lista", "reserva:reserva_list", "geografia:pais_lista"]:
            html = self.client.get(reverse(nombre)).content.decode()
            for etiqueta in ["Clientes", "Canchas", "Reservas", "Geografía"]:
                self.assertIn(etiqueta, html, nombre)
