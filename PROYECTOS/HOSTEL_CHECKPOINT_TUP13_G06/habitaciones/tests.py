"""Tests de la app habitaciones (contrato: ARQUITECTURA.md sección 11).

Solo usan nombres de URL de esta app y `login` (regla de dependencia: sin importar otras apps).
"""
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import Comodidad, Habitacion


def crear_habitacion(numero=1, camas=2, precio="10000.00", **extra):
    """Crea y guarda una habitación válida para los tests."""
    return Habitacion.objects.create(
        numero=numero, camas=camas, precio_noche=Decimal(precio), **extra
    )


class HabitacionModeloTest(TestCase):
    """Validaciones del modelo Habitacion: RV-04, RV-05 y RV-06."""

    def setUp(self):
        self.habitacion = crear_habitacion(numero=1, camas=4)

    def _nueva(self, **cambios):
        datos = {"numero": 2, "camas": 4, "precio_noche": Decimal("15000.00")}
        datos.update(cambios)
        return Habitacion(**datos)

    def test_habitacion_valida_pasa_full_clean(self):
        habitacion = self._nueva()
        habitacion.full_clean()  # no debe lanzar error

    def test_numero_cero_es_invalido(self):
        habitacion = self._nueva(numero=0)
        with self.assertRaises(ValidationError) as ctx:
            habitacion.full_clean()
        self.assertIn("numero", ctx.exception.message_dict)

    def test_numero_repetido_es_invalido(self):
        habitacion = self._nueva(numero=1)
        with self.assertRaises(ValidationError) as ctx:
            habitacion.full_clean()
        self.assertIn("numero", ctx.exception.message_dict)
        self.assertEqual(Habitacion.objects.count(), 1)

    def test_numero_999_es_valido(self):
        self._nueva(numero=999).full_clean()

    def test_numero_1000_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self._nueva(numero=1000).full_clean()
        self.assertIn("numero", ctx.exception.message_dict)

    def test_cero_camas_es_invalido(self):
        habitacion = self._nueva(camas=0)
        with self.assertRaises(ValidationError) as ctx:
            habitacion.full_clean()
        self.assertIn("camas", ctx.exception.message_dict)

    def test_trece_camas_es_invalido(self):
        habitacion = self._nueva(camas=13)
        with self.assertRaises(ValidationError) as ctx:
            habitacion.full_clean()
        self.assertIn("camas", ctx.exception.message_dict)

    def test_doce_camas_es_valido(self):
        habitacion = self._nueva(camas=12)
        habitacion.full_clean()

    def test_habitacion_con_1_cama_es_valida(self):
        self._nueva(camas=1).full_clean()

    def test_precio_minimo_positivo_es_valido(self):
        self._nueva(precio_noche=Decimal("0.01")).full_clean()

    def test_precio_cero_es_invalido(self):
        habitacion = self._nueva(precio_noche=Decimal("0"))
        with self.assertRaises(ValidationError) as ctx:
            habitacion.full_clean()
        self.assertIn("precio_noche", ctx.exception.message_dict)

    def test_precio_negativo_es_invalido(self):
        habitacion = self._nueva(precio_noche=Decimal("-5.00"))
        with self.assertRaises(ValidationError) as ctx:
            habitacion.full_clean()
        self.assertIn("precio_noche", ctx.exception.message_dict)
        
    def test_str_muestra_numero_camas_y_precio(self):
        habitacion = Habitacion(
            numero="301",
            camas=2,
            precio_por_noche=Decimal('18000.00'),
        )
        self.assertEqual(str(habitacion), "Habitación 301 (2 camas - $18000.00)")


class ComodidadModeloTest(TestCase):
    """Comodidad: unicidad sin distinguir mayúsculas y M2M con Habitacion."""

    def setUp(self):
        self.wifi = Comodidad.objects.create(nombre="Wifi")

    def test_comodidad_repetida_con_otras_mayusculas_es_invalida(self):
        repetida = Comodidad(nombre="WIFI")
        with self.assertRaises(ValidationError) as ctx:
            repetida.full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)
        self.assertEqual(Comodidad.objects.count(), 1)

    def test_comodidad_solo_espacios_es_invalida(self):
        with self.assertRaises(ValidationError) as ctx:
            Comodidad(nombre="   ").full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_comodidad_distinta_es_valida(self):
        Comodidad(nombre="Lockers").full_clean()

    def test_habitacion_puede_tener_varias_comodidades(self):
        banio = Comodidad.objects.create(nombre="Baño privado")
        habitacion = crear_habitacion()
        habitacion.comodidades.add(self.wifi, banio)
        self.assertEqual(habitacion.comodidades.count(), 2)
        self.assertEqual(self.wifi.habitaciones.count(), 1)


class CatalogoTest(TestCase):
    """Portada y catálogo públicos (sin login): RF-06, RF-07, D-30, D-39."""

    def setUp(self):
        self.wifi = Comodidad.objects.create(nombre="Wifi")
        self.lockers = Comodidad.objects.create(nombre="Lockers")
        self.h1 = crear_habitacion(numero=1, camas=2)
        self.h1.comodidades.add(self.wifi)
        self.h2 = crear_habitacion(numero=2, camas=6)
        self.h2.comodidades.add(self.lockers)
        self.inactiva = crear_habitacion(numero=3, camas=4, activo=False)

    def test_portada_es_publica(self):
        respuesta = self.client.get(reverse("habitaciones:portada"))
        self.assertEqual(respuesta.status_code, 200)

    def test_catalogo_es_publico_y_no_muestra_inactivas(self):
        respuesta = self.client.get(reverse("habitaciones:catalogo"))
        self.assertEqual(respuesta.status_code, 200)
        habitaciones = list(respuesta.context["habitaciones"])
        self.assertIn(self.h1, habitaciones)
        self.assertNotIn(self.inactiva, habitaciones)

    def test_catalogo_filtra_por_comodidad(self):
        respuesta = self.client.get(
            reverse("habitaciones:catalogo"), {"comodidad": self.wifi.pk}
        )
        habitaciones = list(respuesta.context["habitaciones"])
        self.assertEqual(habitaciones, [self.h1])
        self.assertTrue(respuesta.context["filtrando"])

    def test_catalogo_filtra_por_personas(self):
        respuesta = self.client.get(reverse("habitaciones:catalogo"), {"personas": 5})
        habitaciones = list(respuesta.context["habitaciones"])
        self.assertEqual(habitaciones, [self.h2])

    def test_catalogo_con_parametros_invalidos_devuelve_200(self):
        for params in (
            {"comodidad": "abc"},
            {"comodidad": 99999},
            {"personas": "xyz"},
            {"personas": 0},
            {"personas": 99},
        ):
            with self.subTest(params=params):
                respuesta = self.client.get(reverse("habitaciones:catalogo"), params)
                self.assertEqual(respuesta.status_code, 200)

    def test_detalle_de_habitacion_activa_es_publico(self):
        url = reverse("habitaciones:detalle_habitacion", args=[self.h1.pk])
        self.assertEqual(url, f"/catalogo/{self.h1.pk}/")
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 200)

    def test_detalle_de_habitacion_inactiva_es_404_para_anonimos(self):
        url = reverse("habitaciones:detalle_habitacion", args=[self.inactiva.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_detalle_de_habitacion_inactiva_se_ve_con_login(self):
        User.objects.create_user("recepcion", password="clave-segura-123")
        self.client.login(username="recepcion", password="clave-segura-123")
        url = reverse("habitaciones:detalle_habitacion", args=[self.inactiva.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_detalle_inexistente_es_404(self):
        url = reverse("habitaciones:detalle_habitacion", args=[9999])
        self.assertEqual(self.client.get(url).status_code, 404)


class HabitacionVistasTest(TestCase):
    """Gestión de habitaciones (con login): RF-02, RF-05, RF-08."""

    def setUp(self):
        User.objects.create_user("recepcion", password="clave-segura-123")
        self.habitacion = crear_habitacion(numero=1, camas=2)
        self.wifi = Comodidad.objects.create(nombre="Wifi")

    def _login(self):
        self.client.login(username="recepcion", password="clave-segura-123")

    def test_gestion_sin_login_redirige_al_login(self):
        urls = [
            reverse("habitaciones:listar_habitaciones"),
            reverse("habitaciones:crear_habitacion"),
            reverse("habitaciones:editar_habitacion", args=[self.habitacion.pk]),
            reverse("habitaciones:dar_de_baja_habitacion", args=[self.habitacion.pk]),
            reverse("habitaciones:listar_comodidades"),
        ]
        for url in urls:
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertEqual(respuesta.status_code, 302)
                self.assertTrue(respuesta.url.startswith(reverse("login")))

    def test_crear_habitacion_valida_redirige_al_detalle(self):
        self._login()
        respuesta = self.client.post(reverse("habitaciones:crear_habitacion"), {
            "numero": 7, "camas": 4, "precio_noche": "12000.00",
            "descripcion": "Con balcón", "comodidades": [self.wifi.pk],
        })
        nueva = Habitacion.objects.get(numero=7)
        self.assertRedirects(respuesta, reverse("habitaciones:detalle_habitacion", args=[nueva.pk]))
        self.assertEqual(nueva.precio_noche, Decimal("12000.00"))
        self.assertEqual(nueva.comodidades.count(), 1)

    def test_crear_habitacion_con_precio_cero_no_guarda(self):
        self._login()
        respuesta = self.client.post(reverse("habitaciones:crear_habitacion"), {
            "numero": 8, "camas": 4, "precio_noche": "0",
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("precio_noche", respuesta.context["form"].errors)
        self.assertFalse(Habitacion.objects.filter(numero=8).exists())

    def test_editar_habitacion_guarda_cambios(self):
        self._login()
        respuesta = self.client.post(
            reverse("habitaciones:editar_habitacion", args=[self.habitacion.pk]),
            {"numero": 1, "camas": 5, "precio_noche": "20000.00"},
        )
        self.assertRedirects(
            respuesta, reverse("habitaciones:detalle_habitacion", args=[self.habitacion.pk])
        )
        self.habitacion.refresh_from_db()
        self.assertEqual(self.habitacion.camas, 5)
        self.assertEqual(self.habitacion.precio_noche, Decimal("20000.00"))

    def test_editar_invalido_mantiene_titulo_con_el_numero_guardado(self):
        crear_habitacion(numero=2, camas=2)
        self._login()
        respuesta = self.client.post(
            reverse("habitaciones:editar_habitacion", args=[self.habitacion.pk]),
            {"numero": 2, "camas": 2, "precio_noche": "10000.00"},
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("1", respuesta.context["titulo"])
        self.assertEqual(respuesta.context["titulo"], "Editar habitación 1")

    def test_baja_por_get_muestra_confirmacion_sin_cambiar(self):
        self._login()
        url = reverse("habitaciones:dar_de_baja_habitacion", args=[self.habitacion.pk])
        respuesta = self.client.get(url)
        self.assertEqual(respuesta.status_code, 200)
        self.habitacion.refresh_from_db()
        self.assertTrue(self.habitacion.activo)

    def test_baja_por_post_la_saca_del_catalogo(self):
        self._login()
        url = reverse("habitaciones:dar_de_baja_habitacion", args=[self.habitacion.pk])
        respuesta = self.client.post(url)
        self.assertEqual(respuesta.status_code, 302)
        self.habitacion.refresh_from_db()
        self.assertFalse(self.habitacion.activo)
        catalogo = self.client.get(reverse("habitaciones:catalogo"))
        self.assertNotIn(self.habitacion, list(catalogo.context["habitaciones"]))

    def test_reactivar_por_get_devuelve_405(self):
        self._login()
        self.habitacion.dar_de_baja()
        url = reverse("habitaciones:reactivar_habitacion", args=[self.habitacion.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.habitacion.refresh_from_db()
        self.assertFalse(self.habitacion.activo)

    def test_reactivar_por_post_la_vuelve_al_catalogo(self):
        self._login()
        self.habitacion.dar_de_baja()
        url = reverse("habitaciones:reactivar_habitacion", args=[self.habitacion.pk])
        respuesta = self.client.post(url)
        self.assertEqual(respuesta.status_code, 302)
        self.habitacion.refresh_from_db()
        self.assertTrue(self.habitacion.activo)
        catalogo = self.client.get(reverse("habitaciones:catalogo"))
        self.assertIn(self.habitacion, list(catalogo.context["habitaciones"]))


class ComodidadVistasTest(TestCase):
    """CRUD de comodidades (con login): RF-06, D-25."""

    def setUp(self):
        User.objects.create_user("recepcion", password="clave-segura-123")
        self.client.login(username="recepcion", password="clave-segura-123")
        self.wifi = Comodidad.objects.create(nombre="Wifi")
        self.habitacion = crear_habitacion()
        self.habitacion.comodidades.add(self.wifi)

    def test_crear_comodidad_valida(self):
        respuesta = self.client.post(
            reverse("habitaciones:crear_comodidad"), {"nombre": "Lockers"}
        )
        self.assertRedirects(respuesta, reverse("habitaciones:listar_comodidades"))
        self.assertTrue(Comodidad.objects.filter(nombre="Lockers").exists())

    def test_crear_comodidad_repetida_no_guarda(self):
        respuesta = self.client.post(
            reverse("habitaciones:crear_comodidad"), {"nombre": "wifi"}
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(Comodidad.objects.count(), 1)

    def test_editar_comodidad_guarda_cambios(self):
        respuesta = self.client.post(
            reverse("habitaciones:editar_comodidad", args=[self.wifi.pk]),
            {"nombre": "Wifi rápido"},
        )
        self.assertRedirects(respuesta, reverse("habitaciones:listar_comodidades"))
        self.wifi.refresh_from_db()
        self.assertEqual(self.wifi.nombre, "Wifi rápido")

    def test_eliminar_por_get_muestra_confirmacion_sin_borrar(self):
        respuesta = self.client.get(
            reverse("habitaciones:eliminar_comodidad", args=[self.wifi.pk])
        )
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(Comodidad.objects.filter(pk=self.wifi.pk).exists())

    def test_eliminar_por_post_borra_y_la_habitacion_sigue_existiendo(self):
        respuesta = self.client.post(
            reverse("habitaciones:eliminar_comodidad", args=[self.wifi.pk])
        )
        self.assertRedirects(respuesta, reverse("habitaciones:listar_comodidades"))
        self.assertFalse(Comodidad.objects.filter(pk=self.wifi.pk).exists())
        self.assertTrue(Habitacion.objects.filter(pk=self.habitacion.pk).exists())


class HabitacionAdminTest(TestCase):
    """Admin de habitaciones: se lista, pero las habitaciones no se borran (baja lógica)."""

    def setUp(self):
        User.objects.create_superuser("admin", "admin@example.com", "clave-segura-123")
        self.client.login(username="admin", password="clave-segura-123")
        self.habitacion = crear_habitacion()
        self.comodidad = Comodidad.objects.create(nombre="Wifi")

    def test_admin_lista_habitaciones_para_superusuario(self):
        respuesta = self.client.get(reverse("admin:habitaciones_habitacion_changelist"))
        self.assertEqual(respuesta.status_code, 200)

    def test_admin_no_permite_borrar_habitaciones(self):
        url = reverse("admin:habitaciones_habitacion_delete", args=[self.habitacion.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.assertTrue(Habitacion.objects.filter(pk=self.habitacion.pk).exists())

    def test_admin_lista_comodidades_para_superusuario(self):
        respuesta = self.client.get(reverse("admin:habitaciones_comodidad_changelist"))
        self.assertEqual(respuesta.status_code, 200)
