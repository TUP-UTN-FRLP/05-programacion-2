"""Tests de la app habitaciones (contrato: ARQUITECTURA.md sección 11).

Solo usan nombres de URL de esta app y `login` (regla de dependencia: sin importar otras apps).
"""
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal
from io import BytesIO

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image


from .forms import TemporadaForm
from .models import Comodidad, FotoHabitacion, Habitacion, Temporada
from .precios import en_pesos, precio_de_la_noche, redondear, temporada_del_dia, temporadas_entre
from .validaciones import validar_tamano_foto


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

    def test_numero_1000_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self._nueva(numero=1000).full_clean()
        self.assertIn("numero", ctx.exception.message_dict)

    def test_cero_camas_es_invalido(self):
        habitacion = self._nueva(camas=0)
        with self.assertRaises(ValidationError) as ctx:
            habitacion.full_clean()
        self.assertIn("camas", ctx.exception.message_dict)

    def test_seis_camas_es_valido(self):
        """D-66: el máximo pasó de 12 a 6 camas (antes: test_doce_camas_es_valido)."""
        habitacion = self._nueva(camas=6)
        habitacion.full_clean()

    def test_siete_camas_es_invalido(self):
        habitacion = self._nueva(camas=7)
        with self.assertRaises(ValidationError) as ctx:
            habitacion.full_clean()
        self.assertIn("camas", ctx.exception.message_dict)

    def test_precio_minimo_positivo_es_valido(self):
        self._nueva(precio_noche=Decimal("0.01")).full_clean()

    def test_precio_cero_es_invalido(self):
        habitacion = self._nueva(precio_noche=Decimal("0"))
        with self.assertRaises(ValidationError) as ctx:
            habitacion.full_clean()
        self.assertIn("precio_noche", ctx.exception.message_dict)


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

    def test_catalogo_filtra_por_capacidad_y_no_por_camas(self):
        matrimonial = crear_habitacion(numero=4, camas=1, capacidad=2)
        respuesta = self.client.get(reverse("habitaciones:catalogo"), {"personas": 2})
        self.assertIn(matrimonial, list(respuesta.context["habitaciones"]))

    def test_catalogo_es_publico_y_no_muestra_inactivas(self):
        respuesta = self.client.get(reverse("habitaciones:catalogo"))
        self.assertEqual(respuesta.status_code, 200)
        habitaciones = list(respuesta.context["habitaciones"])
        self.assertIn(self.h1, habitaciones)
        self.assertNotIn(self.inactiva, habitaciones)

    def test_catalogo_con_parametros_invalidos_devuelve_200(self):
        for params in (
            {"comodidades": "abc"},
            {"comodidades": 99999},
            {"personas": "xyz"},
            {"personas": 0},
            {"personas": 99},
        ):
            with self.subTest(params=params):
                respuesta = self.client.get(reverse("habitaciones:catalogo"), params)
                self.assertEqual(respuesta.status_code, 200)

    def test_detalle_de_habitacion_inactiva_es_404_para_anonimos(self):
        url = reverse("habitaciones:detalle_habitacion", args=[self.inactiva.pk])
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_detalle_de_habitacion_inactiva_se_ve_con_login(self):
        User.objects.create_user("recepcion", password="clave-segura-123")
        self.client.login(username="recepcion", password="clave-segura-123")
        url = reverse("habitaciones:detalle_habitacion", args=[self.inactiva.pk])
        self.assertEqual(self.client.get(url).status_code, 200)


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

    def test_reactivar_por_get_no_esta_permitido(self):
        self._login()
        self.habitacion.dar_de_baja()
        respuesta = self.client.get(reverse("habitaciones:reactivar_habitacion", args=[self.habitacion.pk]))
        self.assertEqual(respuesta.status_code, 405)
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

def usar_media_temporal(test):
    """Las fotos que suben los tests van a una carpeta temporal, no a media/ (se borra al final)."""
    carpeta = tempfile.mkdtemp()
    ajuste = override_settings(MEDIA_ROOT=carpeta)
    ajuste.enable()
    test.addCleanup(ajuste.disable)
    test.addCleanup(shutil.rmtree, carpeta, ignore_errors=True)


def foto_de_prueba(nombre="foto.png"):
    """Una imagen PNG real de 10 x 10 píxeles, armada en memoria con Pillow."""
    contenido = BytesIO()
    Image.new("RGB", (10, 10), "navy").save(contenido, "PNG")
    return SimpleUploadedFile(nombre, contenido.getvalue(), content_type="image/png")


class CapacidadHabitacionTest(TestCase):
    """D-58: capacidad en personas, separada de las camas (una matrimonial = 1 cama, 2 personas)."""

    def _nueva(self, **cambios):
        datos = {"numero": 20, "camas": 1, "precio_noche": Decimal("30000.00")}
        datos.update(cambios)
        return Habitacion(**datos)

    def test_capacidad_vacia_toma_una_persona_por_cama(self):
        habitacion = crear_habitacion(numero=21, camas=4)
        self.assertEqual(habitacion.capacidad, 4)

    def test_cama_matrimonial_para_dos_personas_es_valida(self):
        self._nueva(camas=1, capacidad=2).full_clean()

    def test_capacidad_mayor_al_doble_de_las_camas_es_invalida(self):
        with self.assertRaises(ValidationError) as ctx:
            self._nueva(camas=1, capacidad=3).full_clean()
        self.assertIn("capacidad", ctx.exception.message_dict)

    def test_capacidad_menor_que_las_camas_es_invalida(self):
        with self.assertRaises(ValidationError) as ctx:
            self._nueva(camas=4, capacidad=2).full_clean()
        self.assertIn("capacidad", ctx.exception.message_dict)


class ComodidadIconoTest(TestCase):
    """D-59: el ícono de una comodidad sale de una lista cerrada (choices)."""

    def test_icono_de_la_lista_es_valido(self):
        Comodidad(nombre="Wifi", icono="bi-wifi").full_clean()

    def test_icono_inventado_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            Comodidad(nombre="Wifi", icono="bi-x\" onclick=\"alert(1)").full_clean()
        self.assertIn("icono", ctx.exception.message_dict)


class FotoHabitacionTest(TestCase):
    """D-57: foto propia por habitación (ImageField), con tope de 3 MB."""

    def setUp(self):
        usar_media_temporal(self)
        User.objects.create_user("recepcion", password="clave-segura-123")
        self.client.login(username="recepcion", password="clave-segura-123")

    def test_foto_de_hasta_3_mb_es_valida(self):
        validar_tamano_foto(SimpleUploadedFile("chica.jpg", b"0" * (3 * 1024 * 1024)))

    def test_foto_de_mas_de_3_mb_es_invalida(self):
        with self.assertRaises(ValidationError):
            validar_tamano_foto(SimpleUploadedFile("grande.jpg", b"0" * (3 * 1024 * 1024 + 1)))

    def test_crear_habitacion_con_foto_la_guarda(self):
        respuesta = self.client.post(reverse("habitaciones:crear_habitacion"), {
            "numero": 30, "camas": 1, "capacidad": 2, "precio_noche": "30000.00",
            "foto": foto_de_prueba(),
        })
        nueva = Habitacion.objects.get(numero=30)
        self.assertRedirects(respuesta, reverse("habitaciones:detalle_habitacion", args=[nueva.pk]))
        self.assertTrue(nueva.foto.name.startswith("habitaciones/"))

    def test_archivo_que_no_es_imagen_no_se_guarda(self):
        texto = SimpleUploadedFile("foto.png", b"esto no es una imagen", content_type="image/png")
        respuesta = self.client.post(reverse("habitaciones:crear_habitacion"), {
            "numero": 31, "camas": 1, "precio_noche": "30000.00", "foto": texto,
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("foto", respuesta.context["form"].errors)
        self.assertFalse(Habitacion.objects.filter(numero=31).exists())


class PlazasMaximasTest(TestCase):
    """D-66: ninguna habitación pasa de 6 camas ni de 6 personas."""

    def _nueva(self, **cambios):
        datos = {"numero": 40, "camas": 3, "precio_noche": Decimal("50000.00")}
        datos.update(cambios)
        return Habitacion(**datos)

    def test_seis_personas_es_valido(self):
        self._nueva(camas=3, capacidad=6).full_clean()
        self._nueva(camas=6, capacidad=6).full_clean()

    def test_siete_personas_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self._nueva(camas=4, capacidad=7).full_clean()
        self.assertIn("capacidad", ctx.exception.message_dict)

    def test_formulario_rechaza_siete_camas_y_siete_personas(self):
        User.objects.create_user("recepcion", password="clave-segura-123")
        self.client.login(username="recepcion", password="clave-segura-123")
        respuesta = self.client.post(reverse("habitaciones:crear_habitacion"), {
            "numero": 41, "camas": 7, "capacidad": 7, "precio_noche": "50000.00",
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("camas", respuesta.context["form"].errors)
        self.assertIn("capacidad", respuesta.context["form"].errors)
        self.assertFalse(Habitacion.objects.filter(numero=41).exists())

    def test_catalogo_rechaza_siete_personas_en_el_filtro(self):
        crear_habitacion(numero=42, camas=6)
        respuesta = self.client.get(reverse("habitaciones:catalogo"), {"personas": 7})
        self.assertEqual(respuesta.status_code, 200)
        self.assertFalse(respuesta.context["filtrando"])


class ExcepcionHabitacionTest(TestCase):
    """D-70: marca de excepción (sucia / mantenimiento) con vencimiento propio."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.habitacion = crear_habitacion(numero=50, camas=2)

    def test_mantenimiento_con_fecha_futura_es_valido(self):
        self.habitacion.excepcion = Habitacion.MANTENIMIENTO
        self.habitacion.excepcion_hasta = self.hoy + timedelta(days=3)
        self.habitacion.full_clean()

    def test_mantenimiento_sin_fecha_es_invalido(self):
        self.habitacion.excepcion = Habitacion.MANTENIMIENTO
        with self.assertRaises(ValidationError) as ctx:
            self.habitacion.full_clean()
        self.assertIn("excepcion_hasta", ctx.exception.message_dict)

    def test_sucia_con_fecha_la_vacia(self):
        self.habitacion.excepcion = Habitacion.SUCIA
        self.habitacion.excepcion_hasta = self.hoy + timedelta(days=3)
        self.habitacion.full_clean()
        self.assertIsNone(self.habitacion.excepcion_hasta)

    def test_marcar_mantenimiento_hasta_hoy_es_valido_y_guarda(self):
        self.habitacion.marcar_mantenimiento(self.hoy)
        self.habitacion.refresh_from_db()
        self.assertEqual(self.habitacion.excepcion, Habitacion.MANTENIMIENTO)
        self.assertEqual(self.habitacion.excepcion_hasta, self.hoy)
        self.assertTrue(self.habitacion.en_mantenimiento)

    def test_marcar_mantenimiento_en_el_pasado_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.habitacion.marcar_mantenimiento(self.hoy - timedelta(days=1))
        self.assertIn("excepcion_hasta", ctx.exception.message_dict)
        self.habitacion.refresh_from_db()
        self.assertEqual(self.habitacion.excepcion, "")

    def test_marcar_mantenimiento_sin_fecha_es_invalido(self):
        with self.assertRaises(ValidationError):
            self.habitacion.marcar_mantenimiento(None)

    def test_mantenimiento_vencido_ya_no_cuenta_como_mantenimiento(self):
        self.habitacion.excepcion = Habitacion.MANTENIMIENTO
        self.habitacion.excepcion_hasta = self.hoy - timedelta(days=1)
        self.habitacion.save()
        self.assertFalse(self.habitacion.en_mantenimiento)


class TemporadaTest(TestCase):
    """D-71: temporadas con ajuste de precio entre -50 % y +200 %."""

    def _nueva(self, **cambios):
        hoy = timezone.localdate()
        datos = {"nombre": "Temporada alta", "desde": hoy, "hasta": hoy + timedelta(days=9), "ajuste": 30}
        datos.update(cambios)
        return Temporada(**datos)

    def test_temporada_valida_pasa_full_clean(self):
        self._nueva().full_clean()

    def test_una_temporada_de_un_solo_dia_es_valida(self):
        hoy = timezone.localdate()
        temporada = self._nueva(desde=hoy, hasta=hoy)
        temporada.full_clean()
        self.assertEqual(temporada.dias, 1)

    def test_fechas_al_reves_son_invalidas(self):
        hoy = timezone.localdate()
        with self.assertRaises(ValidationError) as ctx:
            self._nueva(desde=hoy, hasta=hoy - timedelta(days=1)).full_clean()
        self.assertIn("hasta", ctx.exception.message_dict)

    def test_ajuste_en_los_extremos_es_valido(self):
        for ajuste in (-50, 0, 200):
            with self.subTest(ajuste=ajuste):
                self._nueva(ajuste=ajuste).full_clean()

    def test_ajuste_fuera_de_rango_es_invalido(self):
        for ajuste in (-51, 201):
            with self.subTest(ajuste=ajuste):
                with self.assertRaises(ValidationError) as ctx:
                    self._nueva(ajuste=ajuste).full_clean()
                self.assertIn("ajuste", ctx.exception.message_dict)

    def test_se_pueden_superponer_temporadas(self):
        self._nueva(nombre="Una").full_clean()
        self._nueva(nombre="Una").save()
        self._nueva(nombre="Otra").full_clean()


class GaleriaHabitacionTest(TestCase):
    """D-73: fotos extra de la habitación, en orden."""

    def setUp(self):
        self.habitacion = crear_habitacion(numero=60, camas=2)

    def test_fotos_se_listan_por_orden_y_despues_por_pk(self):
        tercera = FotoHabitacion.objects.create(habitacion=self.habitacion, foto="habitaciones/c.jpg", orden=3)
        segunda = FotoHabitacion.objects.create(habitacion=self.habitacion, foto="habitaciones/b.jpg", orden=2)
        otra_segunda = FotoHabitacion.objects.create(habitacion=self.habitacion, foto="habitaciones/d.jpg", orden=2)
        self.assertEqual(list(self.habitacion.fotos.all()), [segunda, otra_segunda, tercera])

    def test_borrar_la_habitacion_borra_sus_fotos(self):
        FotoHabitacion.objects.create(habitacion=self.habitacion, foto="habitaciones/a.jpg")
        self.habitacion.delete()
        self.assertEqual(FotoHabitacion.objects.count(), 0)

    def test_detalle_entrega_las_fotos_en_orden(self):
        FotoHabitacion.objects.create(habitacion=self.habitacion, foto="habitaciones/b.jpg", orden=2)
        primera = FotoHabitacion.objects.create(habitacion=self.habitacion, foto="habitaciones/a.jpg", orden=1)
        respuesta = self.client.get(reverse("habitaciones:detalle_habitacion", args=[self.habitacion.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(list(respuesta.context["habitacion"].fotos.all())[0], primera)

def crear_temporada(nombre="Temporada", desde=None, hasta=None, ajuste=25):
    hoy = timezone.localdate()
    return Temporada.objects.create(
        nombre=nombre, desde=desde or hoy, hasta=hasta or hoy + timedelta(days=9), ajuste=ajuste,
    )


class PreciosTest(TestCase):
    """D-77: qué temporada rige cada día y cuánto sale la noche."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.habitacion = crear_habitacion(numero=70, precio="10000.00")

    def test_redondear_sube_desde_la_mitad(self):
        self.assertEqual(redondear(Decimal("1500.50")), Decimal("1501"))
        self.assertEqual(redondear(Decimal("2.5")), Decimal("3"))  # no redondea "al par"

    def test_la_temporada_mas_corta_gana(self):
        larga = crear_temporada("Larga", self.hoy, self.hoy + timedelta(days=30), 10)
        corta = crear_temporada("Corta", self.hoy + timedelta(days=2), self.hoy + timedelta(days=4), 50)
        temporadas = [larga, corta]
        self.assertEqual(temporada_del_dia(temporadas, self.hoy + timedelta(days=3)), corta)
        self.assertEqual(temporada_del_dia(temporadas, self.hoy + timedelta(days=10)), larga)

    def test_si_empatan_en_dias_gana_la_mas_nueva(self):
        vieja = crear_temporada("Vieja", self.hoy, self.hoy + timedelta(days=4), 10)
        nueva = crear_temporada("Nueva", self.hoy + timedelta(days=2), self.hoy + timedelta(days=6), 30)
        self.assertEqual(vieja.dias, nueva.dias)
        self.assertEqual(temporada_del_dia([vieja, nueva], self.hoy + timedelta(days=3)), nueva)
        self.assertEqual(temporada_del_dia([nueva, vieja], self.hoy + timedelta(days=3)), nueva)

    def test_el_ultimo_dia_de_la_temporada_todavia_rige(self):
        temporada = crear_temporada(desde=self.hoy, hasta=self.hoy + timedelta(days=4))
        self.assertEqual(temporada_del_dia([temporada], self.hoy + timedelta(days=4)), temporada)

    def test_el_dia_siguiente_al_ultimo_ya_no_rige(self):
        temporada = crear_temporada(desde=self.hoy, hasta=self.hoy + timedelta(days=4))
        self.assertIsNone(temporada_del_dia([temporada], self.hoy + timedelta(days=5)))
        self.assertIsNone(temporada_del_dia([temporada], self.hoy - timedelta(days=1)))

    def test_temporadas_entre_incluye_las_que_tocan_el_borde(self):
        toca = crear_temporada("Toca", self.hoy - timedelta(days=5), self.hoy)
        self.assertEqual(temporadas_entre(self.hoy, self.hoy + timedelta(days=3)), [toca])

    def test_sin_temporada_la_noche_cuesta_el_precio_de_lista(self):
        self.assertEqual(precio_de_la_noche(self.habitacion, self.hoy, []), Decimal("10000"))

    def test_ajuste_positivo_sube_el_precio(self):
        temporada = crear_temporada(ajuste=25)
        self.assertEqual(precio_de_la_noche(self.habitacion, self.hoy, [temporada]), Decimal("12500"))

    def test_ajuste_negativo_baja_el_precio(self):
        temporada = crear_temporada(ajuste=-15)
        self.assertEqual(precio_de_la_noche(self.habitacion, self.hoy, [temporada]), Decimal("8500"))


class TemporadaFormTest(TestCase):
    """D-77: el formulario arma el ajuste con signo a partir de sentido y porcentaje."""

    def datos(self, **cambios):
        hoy = timezone.localdate()
        datos = {"nombre": "Verano", "desde": hoy.isoformat(),
                 "hasta": (hoy + timedelta(days=9)).isoformat(), "sentido": "sube", "porcentaje": 25}
        datos.update(cambios)
        return datos

    def test_mas_caro_guarda_el_ajuste_positivo(self):
        form = TemporadaForm(self.datos())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().ajuste, 25)

    def test_mas_barato_guarda_el_ajuste_negativo(self):
        form = TemporadaForm(self.datos(sentido="baja", porcentaje=15))
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().ajuste, -15)

    def test_subir_200_es_valido_y_201_no(self):
        self.assertTrue(TemporadaForm(self.datos(porcentaje=200)).is_valid())
        form = TemporadaForm(self.datos(porcentaje=201))
        self.assertFalse(form.is_valid())
        self.assertIn("porcentaje", form.errors)

    def test_bajar_50_es_valido_y_51_no(self):
        self.assertTrue(TemporadaForm(self.datos(sentido="baja", porcentaje=50)).is_valid())
        form = TemporadaForm(self.datos(sentido="baja", porcentaje=51))
        self.assertFalse(form.is_valid())
        self.assertIn("porcentaje", form.errors)

    def test_sin_sentido_es_invalido(self):
        datos = self.datos()
        del datos["sentido"]
        self.assertIn("sentido", TemporadaForm(datos).errors)


class PreciosVistasTest(TestCase):
    """D-77: pantalla Precios y ABM de temporadas, con login."""

    def setUp(self):
        self.hoy = timezone.localdate()
        User.objects.create_user("recepcion", password="clave-de-prueba-123")
        self.habitacion = crear_habitacion(numero=90, precio="10000.00")

    def entrar(self):
        self.client.login(username="recepcion", password="clave-de-prueba-123")

    def test_anonimo_es_redirigido_al_login_en_cada_vista_de_precios(self):
        temporada = crear_temporada()
        urls = [reverse("habitaciones:listar_temporadas"), reverse("habitaciones:crear_temporada"),
                reverse("habitaciones:editar_temporada", args=[temporada.pk]),
                reverse("habitaciones:eliminar_temporada", args=[temporada.pk])]
        for url in urls:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}",
                                     fetch_redirect_response=False)

    def test_anonimo_no_puede_borrar_una_temporada_por_post(self):
        temporada = crear_temporada()
        self.client.post(reverse("habitaciones:eliminar_temporada", args=[temporada.pk]))
        self.assertTrue(Temporada.objects.filter(pk=temporada.pk).exists())

    def test_listado_trae_el_precio_de_hoy_de_cada_habitacion_activa(self):
        crear_temporada("Hoy", self.hoy, self.hoy + timedelta(days=5), 20)
        inactiva = crear_habitacion(numero=91)
        inactiva.dar_de_baja()
        self.entrar()
        respuesta = self.client.get(reverse("habitaciones:listar_temporadas"))
        habitaciones = respuesta.context["habitaciones"]
        self.assertEqual([h.numero for h in habitaciones], [90])
        self.assertEqual(habitaciones[0].precio_hoy, Decimal("12000"))
        self.assertEqual(respuesta.context["rige_hoy"].nombre, "Hoy")

    def test_crear_temporada_valida_guarda_y_vuelve_al_listado(self):
        self.entrar()
        respuesta = self.client.post(reverse("habitaciones:crear_temporada"), {
            "nombre": "Invierno", "desde": self.hoy.isoformat(),
            "hasta": (self.hoy + timedelta(days=9)).isoformat(), "sentido": "baja", "porcentaje": 10,
        })
        self.assertRedirects(respuesta, reverse("habitaciones:listar_temporadas"))
        self.assertEqual(Temporada.objects.get().ajuste, -10)

    def test_crear_temporada_invalida_no_guarda_y_marca_el_campo(self):
        self.entrar()
        respuesta = self.client.post(reverse("habitaciones:crear_temporada"), {
            "nombre": "Invierno", "desde": self.hoy.isoformat(),
            "hasta": (self.hoy + timedelta(days=9)).isoformat(), "sentido": "baja", "porcentaje": 80,
        })
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("porcentaje", respuesta.context["form"].errors)
        self.assertEqual(Temporada.objects.count(), 0)

    def test_editar_temporada_cambia_el_ajuste(self):
        temporada = crear_temporada(ajuste=10)
        self.entrar()
        self.client.post(reverse("habitaciones:editar_temporada", args=[temporada.pk]), {
            "nombre": temporada.nombre, "desde": temporada.desde.isoformat(),
            "hasta": temporada.hasta.isoformat(), "sentido": "sube", "porcentaje": 40,
        })
        temporada.refresh_from_db()
        self.assertEqual(temporada.ajuste, 40)

    def test_eliminar_por_post_borra_de_verdad(self):
        temporada = crear_temporada()
        self.entrar()
        respuesta = self.client.post(reverse("habitaciones:eliminar_temporada", args=[temporada.pk]))
        self.assertRedirects(respuesta, reverse("habitaciones:listar_temporadas"))
        self.assertFalse(Temporada.objects.filter(pk=temporada.pk).exists())

# =====================================================================================
# Fase 4 (D-98): filtro con varias comodidades y montos con formato. Responsable: Kevin.
# =====================================================================================


class CatalogoVariasComodidadesTest(TestCase):
    """El catalogo exige TODAS las comodidades elegidas."""

    def setUp(self):
        self.wifi = Comodidad.objects.create(nombre="Wifi")
        self.lockers = Comodidad.objects.create(nombre="Lockers")
        self.cocina = Comodidad.objects.create(nombre="Cocina")
        self.con_las_dos = crear_habitacion(numero=1, camas=4)
        self.con_las_dos.comodidades.add(self.wifi, self.lockers)
        self.solo_wifi = crear_habitacion(numero=2, camas=4)
        self.solo_wifi.comodidades.add(self.wifi)
        self.solo_lockers = crear_habitacion(numero=3, camas=2)
        self.solo_lockers.comodidades.add(self.lockers)
        self.url = reverse("habitaciones:catalogo")

    def test_con_dos_comodidades_solo_salen_las_que_tienen_las_dos(self):
        respuesta = self.client.get(self.url, {"comodidades": [self.wifi.pk, self.lockers.pk]})
        self.assertEqual(list(respuesta.context["habitaciones"]), [self.con_las_dos])
        self.assertTrue(respuesta.context["filtrando"])
        self.assertCountEqual(respuesta.context["elegidas"], [self.wifi, self.lockers])

    def test_ids_invalidos_no_rompen_el_catalogo(self):
        for parametros in ({"comodidades": ["abc"]}, {"comodidades": [99999]},
                           {"comodidades": [self.wifi.pk, "x"]}, {"comodidades": ""},
                           {"comodidades": [-1]}):
            with self.subTest(parametros=parametros):
                respuesta = self.client.get(self.url, parametros)
                self.assertEqual(respuesta.status_code, 200)

    def test_comodidades_y_personas_se_combinan(self):
        respuesta = self.client.get(self.url, {"comodidades": [self.lockers.pk], "personas": 3})
        self.assertEqual(list(respuesta.context["habitaciones"]), [self.con_las_dos])


class MontosEnTextoTest(TestCase):
    """Los montos que arma Python se escriben como en los templates."""

    def test_los_textos_llevan_puntos_de_miles(self):
        self.assertEqual(en_pesos(Decimal("1250000.00")), "$\u00a01.250.000")  # con espacio duro
        self.assertEqual(en_pesos(800), "$\u00a0800")
