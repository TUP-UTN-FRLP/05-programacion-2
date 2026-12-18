"""Tests de la app oficina (D-65, D-68, D-69; contrato: ARQUITECTURA.md sección 13.6).

`oficina` importa de las otras apps; ninguna de ellas la nombra. Los archivos de los tests
(fotos privadas y fotos de la demo) van siempre a carpetas temporales, nunca a media/ ni privado/.
"""
import ast
import shutil
import tempfile
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from io import BytesIO, StringIO
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

from django.conf import settings
from django.contrib.auth.models import AnonymousUser, Group, User
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.http import HttpResponse
from django.test import Client, RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from habitaciones.models import Comodidad, FotoHabitacion, Habitacion, Temporada
from habitaciones.precios import en_pesos
from huespedes.models import Huesped
from reservas import servicios
from reservas.models import Acompanante, Evento, Pago, Pedido, Reserva, Resena

from . import historial, numeros
from . import servicios as servicios_oficina
from .historial import actuando_como
from .context_processors import empleado_actual
from .forms import GastoForm, RangoForm
from .models import (
    Actividad, CambioSueldo, CategoriaGasto, CierreCaja, Empleado, FechaEspecial, Gasto, PaginaWeb, Promocion,
    RegistroCambio,
)
from .urls import urlpatterns as rutas_de_oficina
from .permisos import GRUPO_DUENIO, GRUPO_RECEPCION, crear_grupos, solo_duenio
from .tematicas import SIEMPRE, TEMATICAS
from .validaciones import validar_dni

CLAVE_DE_PRUEBA = "clave-de-prueba-123"


def usar_carpetas_temporales(test):
    """MEDIA_ROOT y PRIVADO_ROOT apuntan a carpetas temporales que se borran al final."""
    media = tempfile.mkdtemp()
    privado = tempfile.mkdtemp()
    ajuste = override_settings(MEDIA_ROOT=media, PRIVADO_ROOT=privado)
    ajuste.enable()
    test.addCleanup(ajuste.disable)
    test.addCleanup(shutil.rmtree, media, ignore_errors=True)
    test.addCleanup(shutil.rmtree, privado, ignore_errors=True)
    test.media = Path(media)
    test.privado = Path(privado)


def foto_de_prueba(nombre="retrato.png"):
    """Una imagen PNG real de 10 x 10 píxeles, armada en memoria con Pillow."""
    contenido = BytesIO()
    Image.new("RGB", (10, 10), "navy").save(contenido, "PNG")
    return SimpleUploadedFile(nombre, contenido.getvalue(), content_type="image/png")


def crear_empleado(**kwargs):
    """Atajo para armar un empleado válido; cada test pisa lo que necesita."""
    datos = {
        "nombre": "Paula Quiroga",
        "dni": "33222111",
        "puesto": Empleado.RECEPCION,
        "sueldo_mensual": Decimal("1100000"),
        "fecha_ingreso": date(2021, 11, 15),
        "art": "Andina ART",
    }
    datos.update(kwargs)
    return Empleado.objects.create(**datos)


def crear_usuario(nombre, grupo=None):
    """Usuario del personal (sin is_staff), opcionalmente en un grupo."""
    usuario = User.objects.create_user(username=nombre, password=CLAVE_DE_PRUEBA)
    if grupo:
        usuario.groups.add(Group.objects.get(name=grupo))
    return usuario


class EmpleadoModeloTest(TestCase):
    """Validaciones del modelo Empleado."""

    def _nuevo(self, **cambios):
        datos = {
            "nombre": "Marta Díaz", "dni": "29444555", "puesto": Empleado.LIMPIEZA,
            "sueldo_mensual": Decimal("900000"), "fecha_ingreso": date(2019, 9, 10),
            "art": "Andina ART",
        }
        datos.update(cambios)
        return Empleado(**datos)

    def test_empleado_valido_pasa_full_clean(self):
        self._nuevo().full_clean()

    def test_dni_de_7_y_8_digitos_es_valido(self):
        for dni in ("1234567", "12345678"):
            with self.subTest(dni=dni):
                self._nuevo(dni=dni).full_clean()

    def test_validador_de_dni_acepta_y_rechaza(self):
        validar_dni("20111222")
        validar_dni("2011122")
        with self.assertRaises(ValidationError):
            validar_dni("2011A22")
        with self.assertRaises(ValidationError):
            validar_dni("")

    def test_dni_repetido_es_invalido(self):
        crear_empleado(dni="29444555")
        with self.assertRaises(ValidationError) as ctx:
            self._nuevo(dni="29444555").full_clean()
        self.assertIn("dni", ctx.exception.message_dict)

    def test_sueldo_negativo_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self._nuevo(sueldo_mensual=Decimal("-1")).full_clean()
        self.assertIn("sueldo_mensual", ctx.exception.message_dict)

    def test_puesto_fuera_de_la_lista_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self._nuevo(puesto="gerente").full_clean()
        self.assertIn("puesto", ctx.exception.message_dict)

    def test_nombre_solo_con_espacios_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self._nuevo(nombre="    ").full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_egreso_anterior_al_ingreso_es_invalido(self):
        empleado = self._nuevo(activo=False, fecha_egreso=date(2019, 9, 9))
        with self.assertRaises(ValidationError) as ctx:
            empleado.full_clean()
        self.assertIn("fecha_egreso", ctx.exception.message_dict)

    def test_activo_con_egreso_es_invalido(self):
        empleado = self._nuevo(activo=True, fecha_egreso=date(2020, 1, 1))
        with self.assertRaises(ValidationError) as ctx:
            empleado.full_clean()
        self.assertIn("fecha_egreso", ctx.exception.message_dict)

    def test_inactivo_sin_egreso_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self._nuevo(activo=False, fecha_egreso=None).full_clean()
        self.assertIn("fecha_egreso", ctx.exception.message_dict)

    def test_dar_de_baja_anota_el_egreso_de_hoy(self):
        empleado = crear_empleado()
        empleado.dar_de_baja()
        empleado.refresh_from_db()
        self.assertFalse(empleado.activo)
        self.assertEqual(empleado.fecha_egreso, timezone.localdate())

    def test_dar_de_baja_con_fecha_anterior_al_ingreso_es_invalido(self):
        empleado = crear_empleado()
        with self.assertRaises(ValidationError):
            empleado.dar_de_baja(date(2020, 1, 1))
        empleado.refresh_from_db()
        self.assertTrue(empleado.activo)
        self.assertIsNone(empleado.fecha_egreso)

    def test_reactivar_borra_el_egreso(self):
        empleado = crear_empleado()
        empleado.dar_de_baja()
        empleado.reactivar()
        empleado.refresh_from_db()
        self.assertTrue(empleado.activo)
        self.assertIsNone(empleado.fecha_egreso)

    def test_primer_nombre_e_iniciales_sin_nombre_son_vacios(self):
        empleado = Empleado(nombre="")
        self.assertEqual(empleado.primer_nombre, "")
        self.assertEqual(empleado.iniciales, "")

    def test_un_usuario_no_puede_ser_de_dos_empleados(self):
        usuario = crear_usuario("recepcion")
        crear_empleado(usuario=usuario)
        otro = self._nuevo(usuario=usuario)
        with self.assertRaises(ValidationError) as ctx:
            otro.full_clean()
        self.assertIn("usuario", ctx.exception.message_dict)


class RolesTest(TestCase):
    """D-68: grupos Dueño y Recepción, creados sin duplicar, y decorador solo_duenio."""

    def test_duenio_tiene_el_permiso_y_recepcion_no(self):
        duenio = Group.objects.get(name=GRUPO_DUENIO)
        recepcion = Group.objects.get(name=GRUPO_RECEPCION)
        self.assertTrue(duenio.permissions.filter(codename="ver_oficina").exists())
        self.assertFalse(recepcion.permissions.filter(codename="ver_oficina").exists())

    def test_recepcion_ve_pagos_pero_no_la_oficina(self):
        usuario = crear_usuario("recepcion", GRUPO_RECEPCION)
        self.assertTrue(usuario.has_perm("reservas.view_pago"))
        self.assertFalse(usuario.has_perm("oficina.ver_oficina"))

    def test_el_duenio_ve_pagos_y_la_oficina(self):
        usuario = crear_usuario("duenio", GRUPO_DUENIO)
        self.assertTrue(usuario.has_perm("reservas.view_pago"))
        self.assertTrue(usuario.has_perm("oficina.ver_oficina"))

    def _llamar(self, usuario):
        @solo_duenio
        def vista(request):
            return HttpResponse("ok")

        request = RequestFactory().get("/secreto/")
        request.user = usuario
        return vista(request)

    def test_solo_duenio_manda_al_anonimo_al_login(self):
        respuesta = self._llamar(AnonymousUser())
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue(respuesta.url.startswith(reverse("login")))

    def test_solo_duenio_da_403_al_usuario_sin_permiso(self):
        with self.assertRaises(PermissionDenied):
            self._llamar(crear_usuario("recepcion", GRUPO_RECEPCION))

    def test_solo_duenio_deja_pasar_al_duenio(self):
        respuesta = self._llamar(crear_usuario("duenio", GRUPO_DUENIO))
        self.assertEqual(respuesta.status_code, 200)


class EmpleadoActualTest(TestCase):
    """D-68: el context processor entrega el empleado del usuario, y sin sesión no consulta nada."""

    def _pedido(self, usuario):
        request = RequestFactory().get("/")
        request.user = usuario
        return request

    def test_anonimo_da_none_y_no_hace_consultas(self):
        with self.assertNumQueries(0):
            self.assertEqual(empleado_actual(self._pedido(AnonymousUser())), {"empleado_actual": None})

    def test_usuario_con_empleado_lo_recibe(self):
        usuario = crear_usuario("recepcion")
        empleado = crear_empleado(usuario=usuario)
        self.assertEqual(empleado_actual(self._pedido(usuario))["empleado_actual"], empleado)


class EmpleadoAdminTest(TestCase):
    """Admin de empleados: sin borrado."""

    def setUp(self):
        User.objects.create_superuser("admin", "admin@example.com", CLAVE_DE_PRUEBA)
        self.client.login(username="admin", password=CLAVE_DE_PRUEBA)
        self.empleado = crear_empleado()

    def test_admin_no_permite_borrar_empleados(self):
        respuesta = self.client.get(reverse("admin:oficina_empleado_delete", args=[self.empleado.pk]))
        self.assertEqual(respuesta.status_code, 403)
        self.assertTrue(Empleado.objects.filter(pk=self.empleado.pk).exists())

    def test_no_se_borra_un_usuario_que_tiene_empleado(self):
        usuario = crear_usuario("recepcion")
        crear_empleado(nombre="Otra", dni="11111111", usuario=usuario)
        from django.db.models import ProtectedError
        with self.assertRaises(ProtectedError):
            usuario.delete()


class CargarDemoTest(TestCase):
    """Comando cargar_demo (D-66): 22 habitaciones, 68 plazas, idempotente, con datos válidos."""

    def setUp(self):
        usar_carpetas_temporales(self)

    def _cargar(self):
        salida = StringIO()
        call_command("cargar_demo", stdout=salida)
        return salida.getvalue()

    def _totales(self):
        return (Comodidad.objects.count(), Habitacion.objects.count(), FotoHabitacion.objects.count(),
                Huesped.objects.count(), Reserva.objects.count(), Temporada.objects.count(),
                Empleado.objects.count(), User.objects.count())

    def test_cargar_demo_crea_22_habitaciones_y_68_plazas(self):
        self._cargar()
        self.assertEqual(Habitacion.objects.count(), 22)
        self.assertEqual(sum(h.capacidad for h in Habitacion.objects.all()), 68)

    def test_ninguna_habitacion_pasa_de_6_camas_ni_de_6_personas(self):
        self._cargar()
        for habitacion in Habitacion.objects.all():
            with self.subTest(numero=habitacion.numero):
                self.assertLessEqual(habitacion.camas, 6)
                self.assertLessEqual(habitacion.capacidad, 6)
                self.assertGreaterEqual(habitacion.capacidad, habitacion.camas)

    def test_la_demo_se_ve_en_el_panel_con_las_cuatro_marcas_de_habitacion(self):
        self._cargar()
        resumen = servicios.resumen_de_hoy()
        self.assertEqual(resumen["conteo"]["no_disponible"], 1)
        self.assertGreaterEqual(resumen["conteo"]["limpieza"], 1)
        self.assertGreaterEqual(resumen["conteo"]["ocupada"], 1)
        self.assertGreaterEqual(resumen["conteo"]["disponible"], 1)
        self.assertEqual(len(resumen["por_vencer"]), 2)
        self.assertEqual(len(resumen["vencidas"]), 1)

    def test_las_pendientes_de_la_demo_no_tienen_pagos_y_nadie_pago_de_mas(self):
        self._cargar()
        for reserva in Reserva.objects.all():
            with self.subTest(reserva=reserva.pk):
                if reserva.estado == Reserva.PENDIENTE:
                    self.assertEqual(reserva.pagos.count(), 0)
                self.assertGreaterEqual(reserva.pagado, 0)
                self.assertLessEqual(reserva.pagado, reserva.total)
                self.assertGreater(reserva.total_lista, 0)
                self.assertEqual(reserva.total, reserva.total_lista)  # en la demo nadie tiene descuento

    def test_hay_actividades_incluidas_y_con_precio(self):
        self._cargar()
        incluidas = Actividad.objects.filter(precio=0).count()
        self.assertGreaterEqual(incluidas, 5)
        self.assertGreaterEqual(Actividad.objects.count() - incluidas, 5)

    def test_cargar_demo_dos_veces_no_duplica(self):
        self._cargar()
        antes = self._totales()
        self._cargar()
        self.assertEqual(antes, self._totales())

    def test_datos_demo_pasan_full_clean(self):
        self._cargar()
        for modelo in (Comodidad, Habitacion, Huesped, Temporada, Empleado):
            for obj in modelo.objects.all():
                obj.full_clean()  # no debe lanzar ValidationError
        for reserva in Reserva.objects.all():
            reserva.full_clean(exclude=["ingreso"])  # el ingreso de hoy ya no es "al crear"

    def test_sin_clave_no_crea_usuarios(self):
        with override_settings(DEBUG=True, DEMO_CLAVE=""):
            salida = self._cargar()
        self.assertFalse(User.objects.exists())
        self.assertIn("DEMO_CLAVE", salida)

    @override_settings(DEBUG=True, DEMO_CLAVE=CLAVE_DE_PRUEBA)
    def test_con_debug_y_clave_crea_los_usuarios_duenio_y_recepcion(self):
        salida = self._cargar()
        self.assertEqual(set(User.objects.values_list("username", flat=True)), {"duenio", "recepcion"})
        duenio = User.objects.get(username="duenio")
        recepcion = User.objects.get(username="recepcion")
        self.assertTrue(duenio.has_perm("oficina.ver_oficina"))
        self.assertFalse(recepcion.has_perm("oficina.ver_oficina"))
        for usuario in (duenio, recepcion):
            self.assertFalse(usuario.is_staff)
            self.assertFalse(usuario.is_superuser)
            self.assertTrue(usuario.check_password(CLAVE_DE_PRUEBA))
        self.assertEqual(duenio.empleado.puesto, Empleado.DUENIO)
        self.assertEqual(recepcion.empleado.puesto, Empleado.RECEPCION)
        self.assertNotIn(CLAVE_DE_PRUEBA, salida)


class PanelHoySinPlataTest(TestCase):
    """D-68: el panel "Hoy" ya no entrega plata (la ve solo el dueño, en la Fase 3)."""

    def test_resumen_de_hoy_no_trae_ingresos_ni_reservas_del_mes(self):
        resumen = servicios.resumen_de_hoy()
        self.assertNotIn("ingresos_mes", resumen)
        self.assertNotIn("reservas_mes", resumen)

RAIZ = Path(settings.BASE_DIR)
APPS = ("huespedes", "habitaciones", "reservas", "oficina")


def apps_importadas(app):
    """Las apps de CHECKPOINT que importan los .py de `app` (leídos con ast), sin contar relativos."""
    importadas = {}
    for archivo in (RAIZ / app).rglob("*.py"):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.Import):
                nombres = [alias.name for alias in nodo.names]
            elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
                nombres = [nodo.module]
            else:
                continue
            for nombre in nombres:
                raiz = nombre.split(".")[0]
                if raiz in APPS and raiz != app:
                    importadas.setdefault(raiz, []).append(f"{archivo.relative_to(RAIZ)}:{nodo.lineno}")
    return importadas


class DireccionDeImportsTest(TestCase):
    """RT-01 / D-65: oficina -> reservas -> (huespedes, habitaciones), y nadie importa hacia arriba."""

    def test_huespedes_no_importa_a_las_otras_apps(self):
        self.assertEqual(apps_importadas("huespedes"), {})

    def test_habitaciones_no_importa_a_las_otras_apps(self):
        self.assertEqual(apps_importadas("habitaciones"), {})

    def test_reservas_importa_de_huespedes_y_habitaciones_pero_no_de_oficina(self):
        importadas = apps_importadas("reservas")
        self.assertNotIn("oficina", importadas)
        self.assertIn("huespedes", importadas)
        self.assertIn("habitaciones", importadas)

    def test_oficina_importa_de_las_otras_apps(self):
        """Control: el detector encuentra imports reales (si no, los tests de arriba no probarían nada)."""
        importadas = apps_importadas("oficina")
        for app in ("huespedes", "habitaciones", "reservas"):
            with self.subTest(app=app):
                self.assertIn(app, importadas)

    def test_ninguna_de_las_tres_apps_nombra_a_oficina_en_urls_ni_textos(self):
        for app in ("huespedes", "habitaciones", "reservas"):
            for archivo in (RAIZ / app).rglob("*.py"):
                if archivo.name == "tests.py":
                    continue
                arbol = ast.parse(archivo.read_text(encoding="utf-8"))
                for nodo in ast.walk(arbol):
                    if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
                        with self.subTest(archivo=str(archivo.relative_to(RAIZ)), linea=nodo.lineno):
                            self.assertNotIn("oficina", nodo.value.lower())


# =====================================================================================
# Fase 3 (Dueño): permisos, cuentas, historial y acceso. ARQUITECTURA.md sección 15.
# Las cuentas se prueban con `hoy` fijo y con valores calculados a mano en cada test.
# =====================================================================================

HOY = date(2026, 7, 15)  # un día fijo: ningún test de cuentas depende del reloj


def dia(texto):
    """'2026-03-05' -> date(2026, 3, 5): para escribir las cuentas legibles."""
    return date.fromisoformat(texto)


def crear_habitacion_simple(numero=1, camas=4, precio="1000"):
    return Habitacion.objects.create(numero=numero, camas=camas, precio_noche=Decimal(precio))


def cobro(reserva, medio, monto, fecha, tipo=Pago.COBRO):
    """Un pago directo en la base (para fijar la fecha), sin pasar por el servicio."""
    return Pago.objects.create(reserva=reserva, tipo=tipo, medio=medio, monto=Decimal(monto), fecha=dia(fecha))


def reserva_para_pagos():
    """Una reserva cualquiera (confirmada, a futuro) para colgarle pagos."""
    huesped = Huesped.objects.create(nombre="Lucía Pérez", documento="AB123456", pais="Argentina")
    hoy = timezone.localdate()
    return Reserva.objects.create(
        huesped=huesped, habitacion=crear_habitacion_simple(numero=90), ingreso=hoy + timedelta(days=5),
        egreso=hoy + timedelta(days=7), personas=1, total=Decimal("2000"), total_lista=Decimal("2000"))


class PermisosDeOficinaTest(TestCase):
    """Todas las URL de oficina, recorridas desde urlpatterns: anónimo al login, Recepción 403 (D-68)."""

    # Las usan los dos roles (D-97, D-119, D-120): las prueban ActividadesVistasTest y PantallasDeRecepcionTest
    DE_TODO_EL_PERSONAL = {"mi_pagina", "crear_fecha_especial", "editar_fecha_especial", "cambiar_fecha_especial", "caja"}

    def setUp(self):
        usar_carpetas_temporales(self)
        self.duenio = crear_usuario("duenio", GRUPO_DUENIO)
        self.recepcion = crear_usuario("recepcion", GRUPO_RECEPCION)
        self.empleado = crear_empleado(usuario=self.recepcion, dni="30111222")
        self.categoria = CategoriaGasto.objects.create(nombre="Luz")
        self.promocion = Promocion.objects.create(
            nombre="Promo de prueba", descuento=10, desde=timezone.localdate(), hasta=timezone.localdate())
        self.gasto = Gasto.objects.create(fecha=HOY, categoria=self.categoria, monto=Decimal("100"))

    def direcciones(self):
        """[(nombre, url)] de cada ruta de oficina, con un pk que existe."""
        lista = []
        for ruta in rutas_de_oficina:
            pk = self.gasto.pk if "gasto" in ruta.name else self.empleado.pk
            if "promocion" in ruta.name:
                pk = self.promocion.pk
            argumentos = [pk] * len(ruta.pattern.converters)
            lista.append((ruta.name, reverse(f"oficina:{ruta.name}", args=argumentos)))
        return lista

    def test_se_recorren_todas_las_rutas_de_oficina(self):
        nombres = {nombre for nombre, _ in self.direcciones()}
        self.assertEqual(len(nombres), len(rutas_de_oficina))
        self.assertGreaterEqual(len(nombres), 15)

    def test_el_anonimo_va_al_login_en_cada_url_con_get_y_con_post(self):
        for nombre, url in self.direcciones():
            if "actividad" in nombre:  # públicas o de todo el personal (D-97): las prueba ActividadesVistasTest
                continue
            for metodo in ("get", "post"):
                with self.subTest(url=nombre, metodo=metodo):
                    respuesta = getattr(self.client, metodo)(url)
                    self.assertEqual(respuesta.status_code, 302)
                    self.assertTrue(respuesta["Location"].startswith(reverse(settings.LOGIN_URL)))

    def test_recepcion_recibe_403_en_cada_url(self):
        self.client.login(username="recepcion", password=CLAVE_DE_PRUEBA)
        for nombre, url in self.direcciones():
            if "actividad" in nombre or nombre in self.DE_TODO_EL_PERSONAL:
                continue
            for metodo in ("get", "post"):
                with self.subTest(url=nombre, metodo=metodo):
                    self.assertEqual(getattr(self.client, metodo)(url).status_code, 403)
        self.assertTrue(Empleado.objects.get(pk=self.empleado.pk).activo)
        self.assertFalse(Gasto.objects.get(pk=self.gasto.pk).anulado)

    def test_el_duenio_entra_a_las_pantallas_principales(self):
        self.client.login(username="duenio", password=CLAVE_DE_PRUEBA)
        for nombre in ("numeros", "listar_empleados", "listar_gastos", "historial", "crear_gasto", "crear_empleado"):
            with self.subTest(url=nombre):
                self.assertEqual(self.client.get(reverse(f"oficina:{nombre}")).status_code, 200)


class SueldosTest(TestCase):
    """D-85: sueldo × días trabajados / días del mes, hasta hoy, redondeado una sola vez."""

    def empleado(self, sueldo="900000", ingreso="2025-01-01", **extra):
        return crear_empleado(sueldo_mensual=Decimal(sueldo), fecha_ingreso=dia(ingreso), **extra)

    def devengado(self, empleado, desde, hasta, hoy=HOY):
        return numeros.sueldo_devengado(empleado, dia(desde), dia(hasta), hoy)

    def test_un_mes_entero_da_exactamente_el_sueldo_en_meses_de_28_30_y_31_dias(self):
        e = self.empleado(sueldo="1000001")
        for desde, hasta in (("2026-02-01", "2026-02-28"), ("2026-04-01", "2026-04-30"), ("2026-05-01", "2026-05-31")):
            with self.subTest(mes=desde):
                self.assertEqual(self.devengado(e, desde, hasta), Decimal("1000001"))

    def test_ingreso_a_mitad_de_mes_cuenta_los_dias_desde_el_ingreso_inclusive(self):
        e = self.empleado(ingreso="2026-04-16")  # del 16 al 30: 15 de 30 días
        self.assertEqual(self.devengado(e, "2026-04-01", "2026-04-30"), Decimal("450000"))

    def test_baja_a_mitad_de_mes_cuenta_hasta_el_ultimo_dia_inclusive(self):
        e = self.empleado(activo=False, fecha_egreso=dia("2026-04-10"))  # 10 de 30 días
        self.assertEqual(self.devengado(e, "2026-04-01", "2026-04-30"), Decimal("300000"))

    def test_antes_del_ingreso_y_despues_de_la_baja_no_se_cobra(self):
        e = self.empleado(ingreso="2026-04-16", activo=False, fecha_egreso=dia("2026-04-20"))
        self.assertEqual(self.devengado(e, "2026-03-01", "2026-04-15"), 0)
        self.assertEqual(self.devengado(e, "2026-04-21", "2026-05-31"), 0)

    def test_aumento_a_mitad_de_mes_parte_el_mes_en_dos_tramos(self):
        e = self.empleado()
        servicios_oficina.cambiar_sueldo(e, Decimal("1200000"), dia("2026-04-21"))
        # 20 días a 900.000 y 10 días a 1.200.000, de 30: 600.000 + 400.000
        self.assertEqual(self.devengado(e, "2026-04-01", "2026-04-30"), Decimal("1000000"))
        self.assertEqual(self.devengado(e, "2026-03-01", "2026-03-31"), Decimal("900000"))  # el pasado no cambia
        self.assertEqual(self.devengado(e, "2026-05-01", "2026-05-31"), Decimal("1200000"))

    def test_el_mes_en_curso_cuenta_solo_hasta_hoy_y_el_futuro_es_cero(self):
        e = self.empleado()
        self.assertEqual(self.devengado(e, "2026-04-01", "2026-04-30", hoy=dia("2026-04-12")), Decimal("360000"))
        self.assertEqual(self.devengado(e, "2026-05-01", "2026-05-31", hoy=dia("2026-04-12")), 0)

    def test_el_redondeo_se_hace_una_sola_vez_al_final(self):
        e = self.empleado(sueldo="1000001", ingreso="2026-04-16")  # 1.000.001 × 15 / 30 = 500.000,5
        self.assertEqual(self.devengado(e, "2026-04-01", "2026-04-30"), Decimal("500001"))

    def test_reactivado_no_cobra_el_hueco_entre_la_baja_y_hoy(self):
        e = self.empleado(ingreso="2026-03-01")
        with mock.patch("oficina.servicios.timezone.localdate", return_value=dia("2026-03-31")):
            servicios_oficina.dar_de_baja(e, dia("2026-03-31"), None)
        with mock.patch("oficina.servicios.timezone.localdate", return_value=dia("2026-06-10")):
            servicios_oficina.reactivar(e)
        e = Empleado.objects.get(pk=e.pk)
        hoy = dia("2026-06-30")
        self.assertEqual(self.devengado(e, "2026-03-01", "2026-03-31", hoy), Decimal("900000"))
        self.assertEqual(self.devengado(e, "2026-04-01", "2026-05-31", hoy), 0)
        # junio: del 10 al 30 son 21 de 30 días
        self.assertEqual(self.devengado(e, "2026-06-01", "2026-06-30", hoy), Decimal("630000"))
        self.assertEqual(self.devengado(e, "2026-03-01", "2026-06-30", hoy), Decimal("1530000"))

    def test_la_lista_de_sueldos_incluye_bajas_del_rango_y_suma_las_filas(self):
        activo = self.empleado(dni="30000001", nombre="Activa")
        baja_en_rango = self.empleado(dni="30000002", nombre="Se fue", activo=False, fecha_egreso=dia("2026-04-10"))
        self.empleado(dni="30000003", nombre="Ya se había ido", activo=False, fecha_egreso=dia("2026-03-31"))
        self.empleado(dni="30000004", nombre="Entra después de hoy", ingreso="2026-08-01")
        resultado = numeros.sueldos(dia("2026-04-01"), dia("2026-04-30"), HOY)
        filas = {f["empleado"].pk: f["monto"] for f in resultado["filas"]}
        self.assertEqual(filas, {activo.pk: Decimal("900000"), baja_en_rango.pk: Decimal("300000")})
        self.assertEqual(resultado["total"], Decimal("1200000"))


class IngresosTest(TestCase):
    """D-87: cobros y devoluciones por fecha de pago, con los días de los bordes adentro."""

    def setUp(self):
        usar_carpetas_temporales(self)
        self.reserva = reserva_para_pagos()
        self.desde, self.hasta = dia("2026-03-01"), dia("2026-03-31")

    def test_los_ingresos_suman_cobros_y_restan_devoluciones_con_los_bordes_incluidos(self):
        cobro(self.reserva, Reserva.EFECTIVO, "100000", "2026-03-05")
        cobro(self.reserva, Reserva.TRANSFERENCIA, "200000", "2026-03-10")
        cobro(self.reserva, Reserva.TRANSFERENCIA, "50000", "2026-03-31")  # borde final: entra
        cobro(self.reserva, Reserva.EFECTIVO, "70000", "2026-03-01")  # borde inicial: entra
        cobro(self.reserva, Reserva.EFECTIVO, "999", "2026-02-28")    # fuera
        cobro(self.reserva, Reserva.EFECTIVO, "999", "2026-04-01")    # fuera
        cobro(self.reserva, Reserva.EFECTIVO, "20000", "2026-03-12", tipo=Pago.DEVOLUCION)
        resultado = numeros.ingresos(self.desde, self.hasta)
        self.assertEqual(resultado["cobrado"], Decimal("420000"))   # 100+200+50+70 mil
        self.assertEqual(resultado["devuelto"], Decimal("20000"))
        self.assertEqual(resultado["total"], Decimal("400000"))
        netos = {m["medio"]: (m["monto"], m["porcentaje"]) for m in resultado["por_medio"]}
        self.assertEqual(netos, {  # efectivo 100+70-20, transferencia 200+50 (de 400)
            Reserva.EFECTIVO: (Decimal("150000"), 38),
            Reserva.TRANSFERENCIA: (Decimal("250000"), 63),
        })

    def test_por_medio_trae_siempre_las_dos_formas_en_orden_fijo_aunque_no_haya_nada(self):
        resultado = numeros.ingresos(self.desde, self.hasta)
        self.assertEqual([m["medio"] for m in resultado["por_medio"]], [c for c, _ in Reserva.FORMAS_DE_PAGO])
        self.assertTrue(all(m["monto"] == 0 and m["porcentaje"] == 0 for m in resultado["por_medio"]))
        self.assertEqual(resultado["total"], 0)

    def test_un_medio_con_neto_negativo_no_entra_en_los_porcentajes(self):
        cobro(self.reserva, Reserva.TRANSFERENCIA, "200000", "2026-03-06")
        cobro(self.reserva, Reserva.EFECTIVO, "30000", "2026-03-07", tipo=Pago.DEVOLUCION)
        resultado = numeros.ingresos(self.desde, self.hasta)
        porcentajes = {m["medio"]: m["porcentaje"] for m in resultado["por_medio"]}
        self.assertEqual(porcentajes, {Reserva.EFECTIVO: 0, Reserva.TRANSFERENCIA: 100})
        self.assertEqual(resultado["total"], Decimal("170000"))


class GastosYResumenTest(TestCase):
    """D-86, D-87: gastos sin anulados, sueldos primero, neto y grupos del gráfico."""

    def setUp(self):
        usar_carpetas_temporales(self)
        self.super = CategoriaGasto.objects.create(nombre="Supermercado")
        self.luz = CategoriaGasto.objects.create(nombre="Luz y gas")
        self.reserva = reserva_para_pagos()
        self.desde, self.hasta = dia("2026-03-01"), dia("2026-03-31")

    def gasto(self, categoria, monto, fecha, anulado=False):
        return Gasto.objects.create(categoria=categoria, monto=Decimal(monto), fecha=dia(fecha), anulado=anulado)

    def test_los_gastos_agrupan_por_categoria_de_mayor_a_menor_sin_los_anulados(self):
        self.gasto(self.super, "100000", "2026-03-03")
        self.gasto(self.super, "200000", "2026-03-20")
        self.gasto(self.luz, "150000", "2026-03-10")
        self.gasto(self.super, "500000", "2026-03-11", anulado=True)
        self.gasto(self.luz, "999", "2026-04-01")  # fuera del rango
        resultado = numeros.gastos(self.desde, self.hasta, HOY)
        self.assertEqual([(f["nombre"], f["monto"]) for f in resultado["filas"]],
                         [("Supermercado", Decimal("300000")), ("Luz y gas", Decimal("150000"))])
        self.assertEqual(resultado["total"], Decimal("450000"))

    def test_los_sueldos_van_primero_y_se_suman_al_total(self):
        crear_empleado(sueldo_mensual=Decimal("900000"), fecha_ingreso=dia("2025-01-01"))
        self.gasto(self.super, "300000", "2026-03-03")
        resultado = numeros.gastos(self.desde, self.hasta, HOY)
        self.assertEqual([(f["nombre"], f["monto"]) for f in resultado["filas"]],
                         [("Sueldos", Decimal("900000")), ("Supermercado", Decimal("300000"))])
        self.assertEqual(resultado["total"], Decimal("1200000"))

    def test_neto_negativo_es_ingresos_menos_gastos(self):
        cobro(self.reserva, Reserva.EFECTIVO, "100000", "2026-03-05")
        self.gasto(self.super, "250000", "2026-03-06")
        resultado = numeros.resumen(self.desde, self.hasta, HOY)
        self.assertEqual(resultado["neto"], Decimal("-150000"))
        self.assertEqual(resultado["neto"], resultado["ingresos"]["total"] - resultado["gastos"]["total"])

    def test_la_suma_de_los_grupos_semanales_da_los_totales_incluso_con_sueldos_que_no_cierran(self):
        crear_empleado(sueldo_mensual=Decimal("1000000"), fecha_ingreso=dia("2026-03-10"))
        cobro(self.reserva, Reserva.EFECTIVO, "100000", "2026-03-02")
        cobro(self.reserva, Reserva.TRANSFERENCIA, "77777", "2026-03-31")
        cobro(self.reserva, Reserva.EFECTIVO, "5000", "2026-03-20", tipo=Pago.DEVOLUCION)
        self.gasto(self.super, "33333", "2026-03-15")
        self.gasto(self.luz, "9999", "2026-03-15", anulado=True)
        for hoy in (dia("2026-03-20"), dia("2026-03-31"), HOY):
            with self.subTest(hoy=hoy):
                resultado = numeros.resumen(self.desde, self.hasta, hoy)
                grupos = resultado["grupos"]
                self.assertEqual(sum(g["ingresos"] for g in grupos), resultado["ingresos"]["total"])
                self.assertEqual(sum(g["egresos"] for g in grupos), resultado["gastos"]["total"])
                self.assertEqual(sum(g["neto"] for g in grupos), resultado["neto"])

    def test_hasta_31_dias_los_grupos_son_semanas_de_lunes_a_domingo(self):
        grupos = numeros.resumen(self.desde, self.hasta, HOY)["grupos"]  # el 1/3/2026 es domingo
        self.assertEqual([g["etiqueta"] for g in grupos], ["1", "2 al 8", "9 al 15", "16 al 22", "23 al 29", "30 al 31"])

    def test_mas_de_31_dias_los_grupos_son_meses(self):
        grupos = numeros.resumen(dia("2026-01-15"), dia("2026-03-10"), HOY)["grupos"]
        self.assertEqual([g["etiqueta"] for g in grupos], ["ene", "feb", "mar"])
        self.assertEqual(grupos[0]["nombre"], "enero de 2026")

    def test_la_pantalla_numeros_muestra_el_resumen_al_duenio(self):
        crear_usuario("duenio", GRUPO_DUENIO)
        self.client.login(username="duenio", password=CLAVE_DE_PRUEBA)
        respuesta = self.client.get(reverse("oficina:numeros"), {"desde": "2026-03-01", "hasta": "2026-03-31"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["desde"], self.desde)
        self.assertIn("grupos", respuesta.context["resumen"])


class RangoFormTest(TestCase):
    """D-87: el período de Números y Gastos."""

    def test_sin_datos_es_el_mes_actual(self):
        form = RangoForm({})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.rango(), numeros.mes_actual())

    def test_un_rango_valido_se_respeta(self):
        form = RangoForm({"desde": "2026-03-01", "hasta": "2026-03-31"})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.rango(), (dia("2026-03-01"), dia("2026-03-31")))

    def test_366_dias_se_aceptan_y_367_no(self):
        self.assertTrue(RangoForm({"desde": "2024-01-01", "hasta": "2024-12-31"}).is_valid())  # bisiesto: 366
        self.assertFalse(RangoForm({"desde": "2024-01-01", "hasta": "2025-01-01"}).is_valid())

    def test_los_casos_invalidos_muestran_error_y_usan_el_mes_actual(self):
        casos = {"al revés": {"desde": "2026-03-31", "hasta": "2026-03-01"},
                 "texto": {"desde": "ayer", "hasta": "hoy"},
                 "muy largo": {"desde": "2020-01-01", "hasta": "2026-01-01"}}
        for nombre, datos in casos.items():
            with self.subTest(caso=nombre):
                form = RangoForm(datos)
                self.assertFalse(form.is_valid())
                self.assertEqual(form.rango(), numeros.mes_actual())


class GastoYCategoriaTest(TestCase):
    """D-86: gastos que no se borran, categorías sin repetir y sin la palabra "Sueldos"."""

    def setUp(self):
        self.categoria = CategoriaGasto.objects.create(nombre="Supermercado")

    def datos(self, **cambios):
        datos = {"monto": "1500", "categoria": self.categoria.pk, "categoria_nueva": "", "detalle": "",
                 "fecha": timezone.localdate().isoformat()}
        datos.update(cambios)
        return datos

    def test_las_variantes_de_sueldos_se_rechazan_como_categoria(self):
        for nombre in ("Sueldos", "sueldo", "SALARIOS", "  Salario ", "Sueldós"):
            with self.subTest(nombre=nombre):
                with self.assertRaises(ValidationError):
                    CategoriaGasto(nombre=nombre).full_clean()

    def test_una_categoria_repetida_con_otra_mayuscula_o_acento_se_rechaza(self):
        CategoriaGasto.objects.create(nombre="Lavandería")
        for nombre in ("supermercado", "LAVANDERIA"):
            with self.subTest(nombre=nombre):
                with self.assertRaises(ValidationError):
                    CategoriaGasto(nombre=nombre).full_clean()

    def test_categoria_para_reusa_la_existente_y_crea_la_nueva(self):
        self.assertEqual(servicios_oficina.categoria_para("SUPERMERCADO"), self.categoria)
        nueva = servicios_oficina.categoria_para("Papelería")
        self.assertEqual(CategoriaGasto.objects.count(), 2)
        self.assertEqual(nueva.nombre, "Papelería")
        with self.assertRaises(ValidationError):
            servicios_oficina.categoria_para("Sueldos")

    def test_el_formulario_pide_exactamente_una_categoria(self):
        self.assertTrue(GastoForm(self.datos()).is_valid())
        self.assertTrue(GastoForm(self.datos(categoria="", categoria_nueva="Papelería")).is_valid())
        self.assertFalse(GastoForm(self.datos(categoria="", categoria_nueva="")).is_valid())
        self.assertFalse(GastoForm(self.datos(categoria_nueva="Papelería")).is_valid())

    def test_el_formulario_rechaza_sueldos_monto_cero_y_fecha_futura(self):
        manana = (timezone.localdate() + timedelta(days=1)).isoformat()
        casos = {"sueldos": self.datos(categoria="", categoria_nueva="Sueldos"),
                 "monto cero": self.datos(monto="0"), "futuro": self.datos(fecha=manana)}
        for nombre, datos in casos.items():
            with self.subTest(caso=nombre):
                self.assertFalse(GastoForm(datos).is_valid())

    def test_anular_marca_el_gasto_y_hacerlo_dos_veces_falla(self):
        gasto = Gasto.objects.create(categoria=self.categoria, monto=Decimal("100"), fecha=HOY)
        gasto.anular()
        self.assertTrue(Gasto.objects.get(pk=gasto.pk).anulado)
        with self.assertRaises(ValidationError):
            gasto.anular()

    def test_un_gasto_anulado_no_se_edita_por_la_vista(self):
        crear_usuario("duenio", GRUPO_DUENIO)
        self.client.login(username="duenio", password=CLAVE_DE_PRUEBA)
        gasto = Gasto.objects.create(categoria=self.categoria, monto=Decimal("100"), fecha=HOY, anulado=True)
        respuesta = self.client.post(reverse("oficina:editar_gasto", args=[gasto.pk]), self.datos(monto="777"))
        self.assertEqual(respuesta.status_code, 302)
        self.assertEqual(Gasto.objects.get(pk=gasto.pk).monto, Decimal("100"))

    def test_cambio_de_sueldo_antes_del_ingreso_es_invalido_y_el_mismo_dia_se_corrige(self):
        e = crear_empleado(fecha_ingreso=dia("2026-03-01"))
        with self.assertRaises(ValidationError):
            servicios_oficina.cambiar_sueldo(e, Decimal("1"), dia("2026-02-28"))
        servicios_oficina.cambiar_sueldo(e, Decimal("1200000"), dia("2026-04-01"))
        servicios_oficina.cambiar_sueldo(e, Decimal("1300000"), dia("2026-04-01"))
        self.assertEqual(e.cambios_sueldo.get().sueldo, Decimal("1300000"))

    def test_no_se_cambia_el_sueldo_de_quien_ya_no_trabaja(self):
        e = crear_empleado(activo=False, fecha_egreso=dia("2026-03-31"))
        with self.assertRaises(ValidationError):
            servicios_oficina.cambiar_sueldo(e, Decimal("1"), dia("2026-04-01"))
        self.assertFalse(CambioSueldo.objects.exists())


class AccesoTest(TestCase):
    """D-89: la baja corta el acceso de verdad, el puesto manda y nadie se da de baja a sí mismo."""

    def setUp(self):
        usar_carpetas_temporales(self)
        self.usuario_duenio = crear_usuario("duenio", GRUPO_DUENIO)
        self.duenio = crear_empleado(usuario=self.usuario_duenio, puesto=Empleado.DUENIO,
                                     dni="20111111", nombre="Dueña Uno")
        self.usuario_recepcion = crear_usuario("recepcion", GRUPO_RECEPCION)
        self.recepcionista = crear_empleado(usuario=self.usuario_recepcion, dni="20222222", nombre="Recepción Uno")
        self.client.login(username="duenio", password=CLAVE_DE_PRUEBA)

    def datos_edicion(self, empleado, **cambios):
        datos = {"nombre": empleado.nombre, "dni": empleado.dni, "puesto": empleado.puesto,
                 "fecha_ingreso": empleado.fecha_ingreso.isoformat(), "art": empleado.art, "poliza": ""}
        datos.update(cambios)
        return datos

    def puede_entrar(self, usuario="recepcion", clave=CLAVE_DE_PRUEBA):
        return Client().login(username=usuario, password=clave)

    def test_la_baja_corta_el_login_de_verdad_y_reactivar_lo_devuelve(self):
        self.assertTrue(self.puede_entrar())
        respuesta = self.client.post(reverse("oficina:baja_empleado", args=[self.recepcionista.pk]),
                                     {"fecha": timezone.localdate().isoformat()})
        self.assertEqual(respuesta.status_code, 302)
        self.recepcionista.refresh_from_db()
        self.assertFalse(self.recepcionista.activo)
        self.assertFalse(self.puede_entrar())
        self.client.post(reverse("oficina:reactivar_empleado", args=[self.recepcionista.pk]))
        self.assertTrue(self.puede_entrar())

    def test_la_baja_con_sesion_abierta_deja_afuera_en_el_siguiente_pedido(self):
        otro_navegador = Client()
        otro_navegador.login(username="recepcion", password=CLAVE_DE_PRUEBA)
        self.assertEqual(otro_navegador.get(reverse("reservas:panel")).status_code, 200)
        servicios_oficina.dar_de_baja(self.recepcionista, timezone.localdate(), self.usuario_duenio)
        self.assertEqual(otro_navegador.get(reverse("reservas:panel")).status_code, 302)

    def test_nadie_se_da_de_baja_a_si_mismo_ni_por_el_servicio_ni_por_la_vista(self):
        with self.assertRaises(ValidationError):
            servicios_oficina.dar_de_baja(self.duenio, timezone.localdate(), self.usuario_duenio)
        self.client.post(reverse("oficina:baja_empleado", args=[self.duenio.pk]),
                         {"fecha": timezone.localdate().isoformat()})
        self.duenio.refresh_from_db()
        self.assertTrue(self.duenio.activo)
        self.assertTrue(User.objects.get(pk=self.usuario_duenio.pk).is_active)

    def test_la_baja_no_puede_ser_futura_ni_anterior_al_ingreso(self):
        for fecha in (timezone.localdate() + timedelta(days=1), self.recepcionista.fecha_ingreso - timedelta(days=1)):
            with self.subTest(fecha=fecha):
                self.client.post(reverse("oficina:baja_empleado", args=[self.recepcionista.pk]),
                                 {"fecha": fecha.isoformat()})
                self.recepcionista.refresh_from_db()
                self.assertTrue(self.recepcionista.activo)

    def test_cambiar_el_puesto_cambia_el_grupo_y_el_acceso(self):
        url = reverse("oficina:editar_empleado", args=[self.recepcionista.pk])
        self.client.post(url, self.datos_edicion(self.recepcionista, puesto=Empleado.DUENIO))
        usuario = User.objects.get(pk=self.usuario_recepcion.pk)
        self.assertTrue(usuario.has_perm("oficina.ver_oficina"))
        self.assertEqual(list(usuario.groups.values_list("name", flat=True)), [GRUPO_DUENIO])
        self.client.post(url, self.datos_edicion(self.recepcionista, puesto=Empleado.LIMPIEZA))
        usuario = User.objects.get(pk=self.usuario_recepcion.pk)
        self.assertFalse(usuario.is_active)  # Limpieza no entra al sistema
        self.assertEqual(usuario.groups.count(), 0)
        self.assertFalse(self.puede_entrar())
        self.client.post(url, self.datos_edicion(self.recepcionista, puesto=Empleado.RECEPCION))
        self.assertTrue(self.puede_entrar())

    def test_nadie_se_cambia_el_puesto_a_si_mismo(self):
        url = reverse("oficina:editar_empleado", args=[self.duenio.pk])
        self.client.post(url, self.datos_edicion(self.duenio, puesto=Empleado.RECEPCION))
        self.duenio.refresh_from_db()
        self.assertEqual(self.duenio.puesto, Empleado.DUENIO)
        self.assertTrue(User.objects.get(pk=self.usuario_duenio.pk).has_perm("oficina.ver_oficina"))

    def test_dar_acceso_crea_el_usuario_con_su_grupo_y_solo_a_duenio_o_recepcion(self):
        nuevo = crear_empleado(dni="20333333", nombre="Nueva Recepción")
        limpieza = crear_empleado(dni="20444444", nombre="Limpia Uno", puesto=Empleado.LIMPIEZA)
        clave = "Otra-clave-4321"
        self.client.post(reverse("oficina:dar_acceso", args=[nuevo.pk]),
                         {"username": "nueva", "password1": clave, "password2": clave})
        nuevo.refresh_from_db()
        self.assertEqual(nuevo.usuario.username, "nueva")
        self.assertEqual(list(nuevo.usuario.groups.values_list("name", flat=True)), [GRUPO_RECEPCION])
        self.client.post(reverse("oficina:dar_acceso", args=[limpieza.pk]),
                         {"username": "limpia", "password1": clave, "password2": clave})
        limpieza.refresh_from_db()
        self.assertIsNone(limpieza.usuario)
        self.assertFalse(User.objects.filter(username="limpia").exists())

    def test_cambiar_la_clave_del_propio_usuario_no_cierra_su_sesion(self):
        clave = "Clave-nueva-2468"
        self.client.post(reverse("oficina:dar_acceso", args=[self.duenio.pk]),
                         {"new_password1": clave, "new_password2": clave})
        self.assertEqual(self.client.get(reverse("oficina:numeros")).status_code, 200)
        self.assertTrue(self.puede_entrar("duenio", clave))


# =====================================================================================
# Fase 4 (D-97): actividades del hostel, y la demo con opiniones. Responsable: Kevin.
# =====================================================================================

def crear_actividad(**cambios):
    """Una actividad válida de un solo día (mañana a las 20); cada test pisa lo que necesita."""
    datos = {"nombre": "Asado", "descripcion": "Con todo", "dia": timezone.localdate() + timedelta(days=1),
             "hora": time(20, 0), "lugar": "Quincho", "precio": Decimal("0")}
    datos.update(cambios)
    return Actividad.objects.create(**datos)


def datos_de_formulario(**cambios):
    datos = {"nombre": "Noche de juegos", "descripcion": "", "dia": (timezone.localdate() + timedelta(days=2)).isoformat(),
             "hora": "21:00", "lugar": "Living", "precio": "0"}
    datos.update(cambios)
    return datos


def a_las(dia, hora, minuto=0):
    """Un momento con zona horaria, para congelar el reloj en los tests que dependen de la hora."""
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


class ActividadModeloTest(TestCase):
    """Validaciones del modelo, cada una con un caso válido y uno inválido."""

    def armar(self, **cambios):
        datos = {"nombre": "Asado", "dia": timezone.localdate() + timedelta(days=1), "hora": time(20, 0),
                 "lugar": "Quincho", "precio": Decimal("1500")}
        datos.update(cambios)
        return Actividad(**datos)

    def test_una_actividad_valida_pasa_full_clean(self):
        self.armar().full_clean()

    def test_un_precio_negativo_es_invalido(self):
        with self.assertRaises(ValidationError) as error:
            self.armar(precio=Decimal("-1")).full_clean()
        self.assertIn("precio", error.exception.message_dict)

    def test_el_nombre_en_blanco_es_invalido(self):
        for nombre in ("", "   "):
            with self.subTest(nombre=nombre):
                with self.assertRaises(ValidationError) as error:
                    self.armar(nombre=nombre).full_clean()
                self.assertIn("nombre", error.exception.message_dict)

    def test_una_actividad_de_un_dia_no_puede_ser_de_una_fecha_pasada_al_crearla(self):
        with self.assertRaises(ValidationError) as error:
            self.armar(dia=timezone.localdate() - timedelta(days=1)).full_clean()
        self.assertIn("dia", error.exception.message_dict)

    def test_una_semanal_puede_arrancar_en_el_pasado(self):
        self.armar(dia=timezone.localdate() - timedelta(days=30), semanal=True).full_clean()

    def test_una_ya_guardada_se_puede_corregir_aunque_su_dia_haya_pasado(self):
        actividad = crear_actividad(dia=timezone.localdate() + timedelta(days=1))
        Actividad.objects.filter(pk=actividad.pk).update(dia=timezone.localdate() - timedelta(days=5))
        actividad.refresh_from_db()
        actividad.lugar = "Terraza"
        actividad.full_clean()


class ProximaFechaTest(TestCase):
    """Actividad.proxima: semanal y de un día, hoy, pasada, futura y antes del primer día."""

    def setUp(self):
        self.hoy = timezone.localdate()

    def armar(self, dia, semanal):
        return Actividad(nombre="X", dia=dia, hora=time(20, 0), lugar="Y", semanal=semanal)

    def test_un_dia_de_hoy_es_hoy(self):
        self.assertEqual(self.armar(self.hoy, False).proxima(), self.hoy)

    def test_un_dia_pasado_no_tiene_proxima(self):
        self.assertIsNone(self.armar(self.hoy - timedelta(days=1), False).proxima())

    def test_semanal_antes_del_primer_dia_es_el_primer_dia(self):
        primero = self.hoy + timedelta(days=12)
        self.assertEqual(self.armar(primero, True).proxima(), primero)

    def test_semanal_ya_empezada_cae_el_mismo_dia_de_la_semana_dentro_de_la_semana(self):
        for atras in range(1, 30):
            actividad = self.armar(self.hoy - timedelta(days=atras), True)
            proxima = actividad.proxima()
            with self.subTest(atras=atras):
                self.assertEqual(proxima.weekday(), actividad.dia.weekday())
                self.assertGreaterEqual(proxima, self.hoy)
                self.assertLess(proxima, self.hoy + timedelta(days=7))


class ProximasActividadesTest(TestCase):
    """servicios.proximas_actividades con el reloj congelado un jueves a las 18:00."""

    def setUp(self):
        self.hoy = date(2026, 12, 17)
        self.ahora = a_las(self.hoy, 18, 0)
        reloj = mock.patch("django.utils.timezone.now", return_value=self.ahora)
        reloj.start()
        self.addCleanup(reloj.stop)

    def nombres(self, **pedido):
        return [a.nombre for a in servicios_oficina.proximas_actividades(**pedido)]

    def test_una_de_hoy_con_la_hora_ya_pasada_no_sale_si_es_de_un_dia(self):
        crear_actividad(nombre="Pasada", dia=self.hoy, hora=time(10, 0))
        self.assertEqual(self.nombres(), [])

    def test_una_semanal_de_hoy_con_la_hora_ya_pasada_cuenta_la_semana_que_viene(self):
        crear_actividad(nombre="Semanal", dia=self.hoy, hora=time(10, 0), semanal=True)
        (actividad,) = servicios_oficina.proximas_actividades()
        self.assertEqual(actividad.fecha_proxima, self.hoy + timedelta(days=7))

    def test_salen_ordenadas_por_fecha_y_hora(self):
        crear_actividad(nombre="C", dia=self.hoy + timedelta(days=3), hora=time(9, 0))
        crear_actividad(nombre="B", dia=self.hoy + timedelta(days=1), hora=time(22, 0))
        crear_actividad(nombre="A", dia=self.hoy + timedelta(days=1), hora=time(8, 0))
        crear_actividad(nombre="Hoy", dia=self.hoy, hora=time(19, 0))
        self.assertEqual(self.nombres(), ["Hoy", "A", "B", "C"])

    def test_las_quitadas_no_salen(self):
        crear_actividad(nombre="Quitada", activa=False)
        crear_actividad(nombre="Visible")
        self.assertEqual(self.nombres(), ["Visible"])


class ActividadesVistasTest(TestCase):
    """Páginas públicas y de administración."""

    def setUp(self):
        crear_grupos()
        self.recepcion = crear_usuario("recepcion", GRUPO_RECEPCION)
        self.duenio = crear_usuario("duenio", GRUPO_DUENIO)
        self.hoy = timezone.localdate()

    def entrar(self, usuario="recepcion"):
        self.client.login(username=usuario, password=CLAVE_DE_PRUEBA)

    def test_la_pagina_publica_se_ve_sin_login_y_lista_las_proximas(self):
        crear_actividad(nombre="ASADO-VISIBLE")
        respuesta = self.client.get(reverse("oficina:actividades"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual([a.nombre for a in respuesta.context["actividades"]], ["ASADO-VISIBLE"])
        self.assertContains(respuesta, "ASADO-VISIBLE")

    def test_una_quitada_no_aparece_ni_en_actividades_ni_en_la_portada(self):
        crear_actividad(nombre="ASADO-QUITADO", activa=False)
        for nombre in ("oficina:actividades", "reservas:portada"):
            with self.subTest(pagina=nombre):
                self.assertNotContains(self.client.get(reverse(nombre)), "ASADO-QUITADO")

    def test_administrar_crear_y_editar_exigen_login(self):
        actividad = crear_actividad()
        urls = [reverse("oficina:administrar_actividades"), reverse("oficina:crear_actividad"),
                reverse("oficina:editar_actividad", args=[actividad.pk]),
                reverse("oficina:lista_actividad", args=[actividad.pk]),
                reverse("oficina:cambiar_actividad", args=[actividad.pk])]
        for url in urls:
            for metodo in ("get", "post"):
                with self.subTest(url=url, metodo=metodo):
                    respuesta = getattr(self.client, metodo)(url, datos_de_formulario())
                    self.assertEqual(respuesta.status_code, 302)
                    self.assertTrue(respuesta["Location"].startswith(reverse(settings.LOGIN_URL)))
        actividad.refresh_from_db()
        self.assertTrue(actividad.activa)
        self.assertEqual(Actividad.objects.count(), 1)

    def test_la_lista_para_anotarse_trae_los_renglones_y_dice_si_esta_incluida_o_cuanto_sale(self):
        self.entrar()
        incluida = crear_actividad(nombre="Noche de pizza", precio=Decimal("0"))
        con_precio = crear_actividad(nombre="Noche de sushi", precio=Decimal("18000"))
        respuesta = self.client.get(reverse("oficina:lista_actividad", args=[incluida.pk]))
        self.assertContains(respuesta, "Incluida en tu estadía")
        self.assertEqual(len(respuesta.context["renglones"]), 20)
        self.assertNotContains(respuesta, "<th scope=\"col\">Pagó</th>")
        respuesta = self.client.get(reverse("oficina:lista_actividad", args=[con_precio.pk]))
        self.assertContains(respuesta, "18.000 por persona")
        self.assertContains(respuesta, "<th scope=\"col\">Pagó</th>")

    def test_recepcion_puede_administrar_actividades(self):
        self.entrar("recepcion")
        crear_actividad(nombre="Activa")
        respuesta = self.client.get(reverse("oficina:administrar_actividades"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual([a.nombre for a in respuesta.context["activas"]], ["Activa"])
        self.assertEqual(self.client.get(reverse("oficina:crear_actividad")).status_code, 200)

    def test_el_alta_rechaza_precio_negativo_nombre_en_blanco_y_dia_pasado(self):
        self.entrar()
        ayer = (self.hoy - timedelta(days=1)).isoformat()
        for cambios in ({"precio": "-5"}, {"nombre": "   "}, {"lugar": ""}, {"dia": ayer}, {"hora": ""}, {"dia": ""}):
            with self.subTest(cambios=cambios):
                respuesta = self.client.post(reverse("oficina:crear_actividad"), datos_de_formulario(**cambios))
                self.assertEqual(respuesta.status_code, 200)
                self.assertTrue(respuesta.context["form"].errors)
                self.assertEqual(Actividad.objects.count(), 0)

    def test_al_editar_no_se_puede_mover_una_futura_a_un_dia_pasado(self):
        self.entrar()
        actividad = crear_actividad()
        ayer = (self.hoy - timedelta(days=3)).isoformat()
        respuesta = self.client.post(reverse("oficina:editar_actividad", args=[actividad.pk]),
                                     datos_de_formulario(dia=ayer))
        self.assertEqual(respuesta.status_code, 200)
        actividad.refresh_from_db()
        self.assertGreaterEqual(actividad.dia, self.hoy)

    def test_al_editar_una_pasada_se_pueden_corregir_otros_datos(self):
        self.entrar()
        actividad = crear_actividad()
        pasado = self.hoy - timedelta(days=4)
        Actividad.objects.filter(pk=actividad.pk).update(dia=pasado)
        respuesta = self.client.post(reverse("oficina:editar_actividad", args=[actividad.pk]),
                                     datos_de_formulario(dia=pasado.isoformat(), lugar="Terraza"))
        self.assertRedirects(respuesta, reverse("oficina:administrar_actividades"))
        actividad.refresh_from_db()
        self.assertEqual(actividad.lugar, "Terraza")

    def test_quitar_y_volver_a_mostrar_es_solo_por_post(self):
        self.entrar()
        actividad = crear_actividad()
        url = reverse("oficina:cambiar_actividad", args=[actividad.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        actividad.refresh_from_db()
        self.assertTrue(actividad.activa)
        self.assertRedirects(self.client.post(url), reverse("oficina:administrar_actividades"))
        actividad.refresh_from_db()
        self.assertFalse(actividad.activa)
        self.client.post(url)
        actividad.refresh_from_db()
        self.assertTrue(actividad.activa)


class HistorialTest(TestCase):
    """D-101: un renglón por cada cosa que carga, cambia o elimina el personal. Nada más."""

    def setUp(self):
        self.usuario = User.objects.create_user("recepcion", password=CLAVE_DE_PRUEBA)
        self.usuario.groups.add(Group.objects.get(name=GRUPO_RECEPCION))
        self.empleado = crear_empleado(nombre="Sofía Ruiz", puesto=Empleado.RECEPCION, usuario=self.usuario)
        RegistroCambio.objects.all().delete()

    def frases(self):
        return [r.frase for r in RegistroCambio.objects.order_by("pk")]

    def test_cargar_cambiar_y_eliminar_dejan_un_renglon_con_el_nombre_del_empleado(self):
        with actuando_como(self.usuario):
            comodidad = Comodidad.objects.create(nombre="Sauna")
            comodidad.nombre = "Sauna seco"
            comodidad.save()
            comodidad.delete()
        self.assertEqual(self.frases(), [
            "Sofía Ruiz cargó comodidad: Sauna",
            "Sofía Ruiz cambió comodidad: Sauna seco",
            "Sofía Ruiz eliminó comodidad: Sauna seco",
        ])

    def test_lo_que_hace_un_visitante_o_un_comando_no_se_anota(self):
        Comodidad.objects.create(nombre="Sauna")
        with actuando_como(AnonymousUser()):
            Comodidad.objects.create(nombre="Pileta")
        self.assertEqual(self.frases(), [])

    def test_cada_pedido_web_queda_a_nombre_de_quien_entro(self):
        self.client.login(username="recepcion", password=CLAVE_DE_PRUEBA)
        self.client.post(reverse("habitaciones:crear_comodidad"), {"nombre": "Sauna", "icono": ""})
        self.assertEqual(self.frases(), ["Sofía Ruiz cargó comodidad: Sauna"])

    def test_si_algo_falla_el_usuario_se_olvida_igual(self):
        with self.assertRaises(ZeroDivisionError):
            with actuando_como(self.usuario):
                1 / 0
        Comodidad.objects.create(nombre="Sauna")
        self.assertEqual(self.frases(), [])

    def test_el_renglon_de_una_reserva_dice_en_que_estado_quedo(self):
        habitacion = Habitacion.objects.create(numero=7, camas=2, precio_noche=Decimal("1000"))
        huesped = Huesped.objects.create(nombre="Ana Paz", documento="AB123456", pais="Chile")
        ingreso = timezone.localdate() + timedelta(days=5)
        reserva = servicios.crear_reserva(huesped, habitacion, ingreso, ingreso + timedelta(days=1), 1)
        with actuando_como(self.usuario):
            servicios.cancelar_reserva(reserva)
        self.assertIn("· Cancelada", self.frases()[0])

    def test_la_baja_automatica_no_se_anota_a_nombre_de_quien_abre_la_pagina(self):
        habitacion = Habitacion.objects.create(numero=7, camas=2, precio_noche=Decimal("1000"))
        huesped = Huesped.objects.create(nombre="Ana Paz", documento="AB123456", pais="Chile")
        ingreso = timezone.localdate() + timedelta(days=5)
        reserva = servicios.crear_reserva(huesped, habitacion, ingreso, ingreso + timedelta(days=1), 1, horas=2)
        Reserva.objects.filter(pk=reserva.pk).update(vence_en=timezone.now() - timedelta(minutes=1))
        RegistroCambio.objects.all().delete()
        with actuando_como(self.usuario):
            servicios.dar_de_baja_a_quienes_no_pagaron()
        self.assertFalse(Huesped.objects.get(pk=huesped.pk).activo)
        self.assertEqual(self.frases(), [])

    def test_la_clave_nueva_nunca_aparece(self):
        with actuando_como(self.usuario):
            self.empleado.save()
            self.usuario.set_password("Otra-clave-9911")
            self.usuario.save()
        self.assertNotIn("Otra-clave-9911", " ".join(self.frases()))


class PromocionTest(TestCase):
    """D-114: una promoción pone un precio más barato en sus fechas, y nada más."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.desde = self.hoy + timedelta(days=10)
        self.hasta = self.hoy + timedelta(days=14)
        self.habitacion = Habitacion.objects.create(numero=1, camas=2, precio_noche=Decimal("10000"))

    def promo(self, **cambios):
        datos = {"nombre": "Escapada", "descuento": 15, "desde": self.desde, "hasta": self.hasta, **cambios}
        return servicios_oficina.crear_promocion(Promocion(**datos))

    def una_noche(self, dia):
        return servicios.cotizar(self.habitacion, dia, dia + timedelta(days=1))["total"]

    def temporada(self, desde, hasta, ajuste):
        return Temporada.objects.create(nombre="Alta", desde=desde, hasta=hasta, ajuste=ajuste)

    def test_el_descuento_vale_de_la_primera_a_la_ultima_noche(self):
        promo = self.promo()
        self.assertTrue(promo.vigente)
        self.assertEqual(self.una_noche(self.desde), Decimal("8500"))
        self.assertEqual(self.una_noche(self.hasta), Decimal("8500"))
        self.assertEqual(self.una_noche(self.desde - timedelta(days=1)), Decimal("10000"))
        self.assertEqual(self.una_noche(self.hasta + timedelta(days=1)), Decimal("10000"))

    def test_en_temporada_alta_descuenta_sobre_el_precio_de_esa_temporada(self):
        self.temporada(self.hoy, self.hoy + timedelta(days=60), 25)
        promo = self.promo(descuento=10)
        self.assertEqual(promo.temporada.ajuste, 12)  # 125 x 0,90 = 112,5: redondea a favor del huésped
        self.assertEqual(self.una_noche(self.desde), Decimal("11200"))

    def buscar(self, desde, hasta):
        return self.client.get(reverse("reservas:disponibilidad"), {
            "ingreso": desde.isoformat(), "egreso": hasta.isoformat(), "personas": 2})

    def test_el_ahorro_es_lo_prometido_aunque_sea_temporada_alta(self):
        self.temporada(self.hoy, self.hoy + timedelta(days=60), 25)
        self.promo(descuento=20)  # la noche baja de 12.500 a 10.000: el precio normal, pero 20 % menos
        cotizacion = servicios.cotizar(self.habitacion, self.desde, self.desde + timedelta(days=2))
        self.assertEqual(
            (cotizacion["lista"], cotizacion["total"], cotizacion["ahorro"]),
            (Decimal("25000"), Decimal("20000"), Decimal("5000")))

    def test_solo_ahorran_las_noches_que_toca_la_promocion(self):
        self.promo()  # la noche de antes sale lo de siempre
        cotizacion = servicios.cotizar(self.habitacion, self.desde - timedelta(days=1), self.desde + timedelta(days=1))
        self.assertEqual((cotizacion["lista"], cotizacion["ahorro"]), (Decimal("20000"), Decimal("1500")))

    def test_la_busqueda_muestra_el_ahorro_solo_si_hay_promocion(self):
        self.assertNotContains(self.buscar(self.desde, self.hasta), "Ahorrás")
        self.promo()
        self.assertContains(self.buscar(self.desde, self.desde + timedelta(days=2)), "Ahorrás $&nbsp;3.000")
        self.assertNotContains(self.buscar(self.hoy + timedelta(days=30), self.hoy + timedelta(days=32)), "Ahorrás")

    def test_la_portada_anuncia_la_promocion_solo_mientras_vale(self):
        portada = reverse("reservas:portada")
        self.assertNotContains(self.client.get(portada), "15&nbsp;% menos")
        promo = self.promo()
        self.assertContains(self.client.get(portada), "15&nbsp;% menos")
        servicios_oficina.quitar_promocion(promo)
        self.assertNotContains(self.client.get(portada), "15&nbsp;% menos")

    def test_si_las_fechas_mezclan_precios_no_se_crea(self):
        self.temporada(self.desde + timedelta(days=2), self.hoy + timedelta(days=60), 25)
        with self.assertRaises(ValidationError) as ctx:
            self.promo()
        self.assertIn("una promoción para cada parte", " ".join(ctx.exception.messages))
        self.assertEqual((Promocion.objects.count(), Temporada.objects.count()), (0, 1))

    def test_dos_promociones_no_se_pisan(self):
        self.promo()
        with self.assertRaises(ValidationError):
            self.promo(nombre="Otra", desde=self.hasta, hasta=self.hasta + timedelta(days=3))
        self.promo(nombre="Después", desde=self.hasta + timedelta(days=1), hasta=self.hasta + timedelta(days=3))
        self.assertEqual(Promocion.objects.count(), 2)

    def test_datos_que_no_sirven(self):
        casos = {
            "descuento": [4, 41], "nombre": ["   "], "desde": [self.hoy - timedelta(days=1)],
            "hasta": [self.desde - timedelta(days=1)],
        }
        for campo, valores in casos.items():
            for valor in valores:
                with self.subTest(campo=campo, valor=valor):
                    with self.assertRaises(ValidationError) as ctx:
                        self.promo(**{campo: valor})
                    self.assertIn(campo, ctx.exception.message_dict)
        self.assertEqual(Temporada.objects.count(), 0)

    def test_los_bordes_del_descuento_sirven(self):
        self.promo(descuento=5)
        self.promo(descuento=40, desde=self.hasta + timedelta(days=1), hasta=self.hasta + timedelta(days=2))
        self.assertEqual(Promocion.objects.count(), 2)

    def test_quitarla_devuelve_el_precio_y_no_toca_las_reservas_hechas(self):
        promo = self.promo()
        huesped = Huesped.objects.create(nombre="Ana Paz", documento="AB123456", pais="Chile")
        reserva = servicios.crear_reserva(huesped, self.habitacion, self.desde, self.desde + timedelta(days=1), 1)
        promo = servicios_oficina.quitar_promocion(promo)
        self.assertEqual(promo.estado, "Quitada")
        self.assertEqual(self.una_noche(self.desde), Decimal("10000"))
        reserva.refresh_from_db()
        self.assertEqual(reserva.total, Decimal("8500"))
        with self.assertRaises(ValidationError):
            servicios_oficina.quitar_promocion(promo)

    def test_si_se_borra_el_precio_desde_precios_por_fechas_queda_quitada(self):
        promo = self.promo()
        promo.temporada.delete()
        promo.refresh_from_db()
        self.assertEqual((promo.vigente, promo.estado), (False, "Quitada"))


class DiasFlojosTest(TestCase):
    """D-114: los días con poca gente de los próximos 30."""

    def setUp(self):
        self.manana = timezone.localdate() + timedelta(days=1)
        self.huesped = Huesped.objects.create(nombre="Ana Paz", documento="AB123456", pais="Chile")
        self.habitaciones = [
            Habitacion.objects.create(numero=n, camas=2, precio_noche=Decimal("1000")) for n in range(1, 6)]

    def ocupar(self, cuantas, desde, noches):
        for habitacion in self.habitaciones[:cuantas]:
            ingreso = self.manana + timedelta(days=desde)
            servicios.crear_reserva(self.huesped, habitacion, ingreso, ingreso + timedelta(days=noches), 1)

    def test_vacio_se_parte_en_tramos_de_7_noches(self):
        tramos = servicios_oficina.dias_flojos()
        self.assertEqual([t["noches"] for t in tramos], [7, 7, 7, 7])
        self.assertEqual(tramos[0]["desde"], self.manana)
        self.assertEqual(tramos[0]["ocupacion"], 0)

    def test_justo_el_40_por_ciento_ya_no_es_flojo_y_menos_si(self):
        self.ocupar(2, desde=0, noches=7)  # 2 de 5 = 40 %
        self.assertEqual(servicios_oficina.dias_flojos()[0]["desde"], self.manana + timedelta(days=7))
        Reserva.objects.first().cancelar()  # queda 1 de 5 = 20 %
        tramo = servicios_oficina.dias_flojos()[0]
        self.assertEqual((tramo["desde"], tramo["ocupacion"]), (self.manana, 20))

    def test_los_dias_con_promocion_no_se_vuelven_a_ofrecer(self):
        servicios_oficina.crear_promocion(Promocion(
            nombre="Escapada", descuento=10, desde=self.manana, hasta=self.manana + timedelta(days=6)))
        self.assertEqual(servicios_oficina.dias_flojos()[0]["desde"], self.manana + timedelta(days=7))

    def test_un_cambio_de_precio_corta_el_tramo(self):
        Temporada.objects.create(nombre="Alta", desde=self.manana + timedelta(days=3),
                                 hasta=self.manana + timedelta(days=60), ajuste=20)
        tramo = servicios_oficina.dias_flojos()[0]
        self.assertEqual((tramo["noches"], tramo["hasta"]), (3, self.manana + timedelta(days=2)))

    def test_sin_habitaciones_no_hay_nada_que_ofrecer(self):
        Habitacion.objects.update(activo=False)
        self.assertEqual(servicios_oficina.dias_flojos(), [])


class PromocionVistasTest(TestCase):
    """D-114: crear, mandar por WhatsApp o mail y quitar, solo el Dueño."""

    def setUp(self):
        crear_grupos()
        crear_usuario("duenio", GRUPO_DUENIO)
        self.client.login(username="duenio", password=CLAVE_DE_PRUEBA)
        self.habitacion = Habitacion.objects.create(numero=1, camas=2, precio_noche=Decimal("10000"))
        self.desde = timezone.localdate() + timedelta(days=10)
        self.hasta = self.desde + timedelta(days=4)
        self.ana = Huesped.objects.create(nombre="Ana Paz", telefono="+5492944111111", email="ana@example.com")
        self.sin_mail = Huesped.objects.create(nombre="Beto Luna", telefono="+5492944222222")

    def promo(self):
        return servicios_oficina.crear_promocion(Promocion(
            nombre="Escapada & lago", descuento=15, desde=self.desde, hasta=self.hasta, mensaje="Volvé cuando quieras."))

    def pagina(self, canal):
        return self.client.get(reverse("oficina:enviar_promocion", args=[self.promo().pk]), {"canal": canal})

    def test_crear_pone_el_precio_y_lleva_a_mandarla(self):
        respuesta = self.client.post(reverse("oficina:crear_promocion"), {
            "nombre": "Escapada", "descuento": 15, "desde": self.desde.isoformat(), "hasta": self.hasta.isoformat()})
        promo = Promocion.objects.get()
        self.assertRedirects(respuesta, reverse("oficina:enviar_promocion", args=[promo.pk]))
        self.assertEqual(promo.temporada.ajuste, -15)

    def test_crear_con_fechas_dadas_vuelta_marca_el_campo(self):
        respuesta = self.client.post(reverse("oficina:crear_promocion"), {
            "nombre": "Escapada", "descuento": 15, "desde": self.hasta.isoformat(), "hasta": self.desde.isoformat()})
        self.assertIn("hasta", respuesta.context["form"].errors)
        self.assertEqual(Promocion.objects.count(), 0)

    def test_por_whatsapp_cada_huesped_tiene_su_link_con_el_mensaje(self):
        respuesta = self.pagina("whatsapp")
        self.assertEqual(respuesta.context["huespedes"], [self.ana, self.sin_mail])
        link = respuesta.context["huespedes"][0].link
        self.assertTrue(link.startswith("https://wa.me/5492944111111?text="))
        texto = unquote(link.split("text=")[1])
        self.assertIn("Hola Ana,", texto)
        self.assertIn("Escapada & lago: 15 % de descuento", texto)
        self.assertIn(reverse("reservas:disponibilidad"), texto)
        self.assertNotIn("&", link.split("text=")[1])  # el & va codificado: si no, corta el mensaje

    def test_por_mail_van_en_copia_oculta_y_solo_quienes_tienen_mail(self):
        respuesta = self.pagina("mail")
        self.assertEqual(respuesta.context["huespedes"], [self.ana])
        (tanda,) = respuesta.context["tandas"]
        self.assertEqual(tanda["cantidad"], 1)
        self.assertTrue(tanda["link"].startswith("mailto:?bcc=ana%40example.com&subject="))
        self.assertNotIn("+", tanda["link"])  # en un mailto el + se lee como un signo más

    def test_muchos_mails_se_parten_en_tandas_de_30(self):
        for numero in range(30):
            Huesped.objects.create(nombre=f"Huesped {numero}", telefono="+5492944333333", email=f"h{numero}@example.com")
        self.assertEqual([t["cantidad"] for t in self.pagina("mail").context["tandas"]], [30, 1])

    def test_no_se_le_ofrece_a_quien_ya_reservo_esas_fechas_ni_a_los_de_baja(self):
        servicios.crear_reserva(self.ana, self.habitacion, self.hasta, self.hasta + timedelta(days=1), 1)
        self.sin_mail.dar_de_baja()
        self.assertEqual(self.pagina("whatsapp").context["huespedes"], [])

    def test_quitar_pregunta_primero(self):
        url = reverse("oficina:quitar_promocion", args=[self.promo().pk])
        self.assertContains(self.client.get(url), "¿Quitar la promoción?")
        self.assertEqual(Temporada.objects.count(), 1)
        self.client.post(url)
        self.assertEqual(Temporada.objects.count(), 0)

    def test_la_portada_muestra_solo_las_activas(self):
        promo = self.promo()
        self.assertContains(self.client.get(reverse("reservas:portada")), "Escapada &amp; lago")
        servicios_oficina.quitar_promocion(promo)
        self.assertNotContains(self.client.get(reverse("reservas:portada")), "Escapada &amp; lago")

    def test_el_margen_de_numeros_es_none_si_no_entro_nada(self):
        self.assertIsNone(numeros.resumen(self.desde, self.hasta)["margen"])


class DemoCompletaTest(TestCase):
    """La demo trae todo lo que se muestra en la exposición, y repetirla no duplica nada."""

    def contar(self):
        return [m.objects.count() for m in (Reserva, Pago, Pedido, Resena, Gasto, CambioSueldo, Actividad, Temporada, Promocion,
                                            Evento, Acompanante, FechaEspecial, PaginaWeb, CierreCaja)]

    def test_trae_de_todo_y_repetirla_no_duplica(self):
        with tempfile.TemporaryDirectory() as carpeta, override_settings(
            MEDIA_ROOT=carpeta, PRIVADO_ROOT=carpeta, DEBUG=True,
        ):
            call_command("cargar_demo", stdout=StringIO())
            primera = self.contar()
            self.assertTrue(all(primera))
            call_command("cargar_demo", stdout=StringIO())
            self.assertEqual(self.contar(), primera)
        self.assertEqual(Pedido.objects.filter(estado=Pedido.NUEVO).count(), 2)
        self.assertEqual(Resena.objects.filter(estado=Resena.PUBLICADA).count(), 4)


class MiPaginaTest(TestCase):
    """D-119: la portada cambia de temática por un tiempo y vuelve sola a la de siempre."""

    def setUp(self):
        self.hoy = timezone.localdate()

    def portada(self):
        return self.client.get(reverse("reservas:portada"))

    def test_sin_tocar_nada_se_ve_la_portada_de_siempre(self):
        self.assertEqual(servicios_oficina.portada_de_hoy()["clave"], SIEMPRE)
        self.assertContains(self.portada(), TEMATICAS[SIEMPRE]["titulo"])

    def test_la_tematica_elegida_se_ve_hasta_su_ultimo_dia_inclusive(self):
        PaginaWeb(tema="navidad", hasta=self.hoy).save()
        self.assertEqual(servicios_oficina.portada_de_hoy()["clave"], "navidad")
        self.assertContains(self.portada(), TEMATICAS["navidad"]["titulo"])

    def test_pasado_el_ultimo_dia_vuelve_sola_la_de_siempre(self):
        PaginaWeb(tema="navidad", hasta=self.hoy - timedelta(days=1), titulo="Título viejo").save()
        self.assertEqual(servicios_oficina.portada_de_hoy()["clave"], SIEMPRE)
        self.assertNotContains(self.portada(), "Título viejo")

    def test_el_titulo_y_el_texto_propios_reemplazan_a_los_de_la_tematica(self):
        PaginaWeb(tema="invierno", titulo="Vení a la nieve").save()
        hoy = servicios_oficina.portada_de_hoy()
        self.assertEqual((hoy["titulo"], hoy["texto"]), ("Vení a la nieve", TEMATICAS["invierno"]["texto"]))

    def test_hay_una_sola_portada_guardada(self):
        PaginaWeb(tema="verano").save()
        PaginaWeb(tema="otonio").save()
        self.assertEqual(PaginaWeb.objects.count(), 1)
        self.assertEqual(PaginaWeb.actual().tema, "otonio")

    def test_un_ultimo_dia_que_ya_paso_es_invalido_y_hoy_es_valido(self):
        with self.assertRaises(ValidationError) as ctx:
            PaginaWeb(tema="verano", hasta=self.hoy - timedelta(days=1)).full_clean()
        self.assertIn("hasta", ctx.exception.message_dict)
        PaginaWeb(tema="verano", hasta=self.hoy).full_clean()

    def test_cada_tematica_tiene_su_foto(self):
        for clave, tema in TEMATICAS.items():
            with self.subTest(tema=clave):
                self.assertTrue((settings.BASE_DIR / "static" / "img" / "fotos" / "lugar" / f"{tema['foto']}.jpg").exists())


class FechaEspecialTest(TestCase):
    """D-119: las invitaciones por fechas ("Pasá la Navidad con nosotros")."""

    def setUp(self):
        self.hoy = timezone.localdate()

    def armar(self, **cambios):
        datos = dict(titulo="Pasá la Navidad con nosotros", texto="Cena y brindis.",
                     ingreso=self.hoy + timedelta(days=5), egreso=self.hoy + timedelta(days=7))
        datos.update(cambios)
        return FechaEspecial(**datos)

    def test_fecha_valida_pasa_full_clean(self):
        self.armar().full_clean()

    def test_lo_que_la_hace_invalida(self):
        casos = {
            "titulo": {"titulo": "   "}, "texto": {"texto": " "},
            "egreso": {"egreso": self.hoy + timedelta(days=5)}, "ingreso": {"ingreso": self.hoy - timedelta(days=1)},
        }
        for campo, cambio in casos.items():
            with self.subTest(campo=campo), self.assertRaises(ValidationError) as ctx:
                self.armar(**cambio).full_clean()
            self.assertIn(campo, ctx.exception.message_dict)

    def test_en_la_portada_se_ven_solo_las_activas_que_no_pasaron(self):
        self.armar(titulo="VISIBLE").save()
        self.armar(titulo="QUITADA", activa=False).save()
        self.armar(titulo="PASADA", ingreso=self.hoy - timedelta(days=3), egreso=self.hoy - timedelta(days=1)).save()
        respuesta = self.client.get(reverse("reservas:portada"))
        self.assertContains(respuesta, "VISIBLE")
        self.assertNotContains(respuesta, "QUITADA")
        self.assertNotContains(respuesta, "PASADA")


class CajaTest(TestCase):
    """D-120: se cuenta solo el efectivo, desde el último cierre."""

    def setUp(self):
        usar_carpetas_temporales(self)
        self.reserva = reserva_para_pagos()

    def pagar(self, medio, monto, tipo=Pago.COBRO):
        return Pago.objects.create(reserva=self.reserva, tipo=tipo, medio=medio, monto=Decimal(monto))

    def cerrar(self, contado, nota="", **extra):
        return servicios_oficina.cerrar_caja(Decimal(contado), nota, "Sofía", **extra)

    def test_cuenta_el_efectivo_resta_devoluciones_y_deja_aparte_las_transferencias(self):
        self.pagar(Reserva.EFECTIVO, "5000")
        self.pagar(Reserva.EFECTIVO, "1200", tipo=Pago.DEVOLUCION)
        self.pagar(Reserva.TRANSFERENCIA, "9000")
        caja = servicios_oficina.caja_abierta()
        self.assertEqual((caja["cobrado"], caja["devuelto"], caja["esperado"]), (5000, 1200, 3800))
        self.assertEqual(caja["transferencias"], 9000)

    def test_lo_de_dias_anteriores_no_entra_si_nunca_se_cerro(self):
        viejo = self.pagar(Reserva.EFECTIVO, "5000")
        Pago.objects.filter(pk=viejo.pk).update(creado=timezone.now() - timedelta(days=2))
        self.assertEqual(servicios_oficina.caja_abierta()["esperado"], 0)

    def test_despues_de_cerrar_se_empieza_de_cero(self):
        self.pagar(Reserva.EFECTIVO, "5000")
        cierre = self.cerrar("5000")
        self.assertEqual(cierre.resultado, "Coincide")
        self.assertEqual(servicios_oficina.caja_abierta()["esperado"], 0)
        self.pagar(Reserva.EFECTIVO, "700")
        self.assertEqual(servicios_oficina.caja_abierta()["esperado"], 700)

    def test_si_no_coincide_hay_que_decir_por_que(self):
        self.pagar(Reserva.EFECTIVO, "5000")
        with self.assertRaises(ValidationError) as ctx:
            self.cerrar("4500")
        self.assertIn("nota", ctx.exception.message_dict)
        self.assertEqual(CierreCaja.objects.count(), 0)
        cierre = self.cerrar("4500", "Compré pan")
        self.assertEqual((cierre.diferencia, cierre.resultado), (Decimal("-500"), f"Faltan {en_pesos(500)}"))

    def test_contado_negativo_es_invalido(self):
        with self.assertRaises(ValidationError):
            self.cerrar("-1", "Error")

    def test_si_entro_un_pago_mientras_se_contaba_no_cierra(self):
        self.pagar(Reserva.EFECTIVO, "5000")
        with self.assertRaises(ValidationError):
            self.cerrar("3000", esperado_visto=Decimal("3000"))
        self.assertEqual(CierreCaja.objects.count(), 0)


class PantallasDeRecepcionTest(TestCase):
    """D-119 y D-120: Mi página y Caja son del Dueño y de Recepción; un visitante va al login."""

    def setUp(self):
        usar_carpetas_temporales(self)
        crear_usuario("duenio", GRUPO_DUENIO)
        self.empleado = crear_empleado(usuario=crear_usuario("recepcion", GRUPO_RECEPCION), dni="30111222")
        self.hoy = timezone.localdate()
        self.fecha = FechaEspecial.objects.create(
            titulo="Año Nuevo", texto="Brindis.", ingreso=self.hoy + timedelta(days=3), egreso=self.hoy + timedelta(days=5))
        self.urls = [reverse("oficina:mi_pagina"), reverse("oficina:crear_fecha_especial"),
                     reverse("oficina:editar_fecha_especial", args=[self.fecha.pk]), reverse("oficina:caja")]

    def entrar(self, usuario="recepcion"):
        self.client.login(username=usuario, password=CLAVE_DE_PRUEBA)

    def test_entran_los_dos_roles(self):
        for usuario in ("duenio", "recepcion"):
            self.entrar(usuario)
            for url in self.urls:
                with self.subTest(usuario=usuario, url=url):
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_recepcion_cambia_la_tematica(self):
        self.entrar()
        self.client.post(reverse("oficina:mi_pagina"), {"tema": "navidad", "hasta": "", "titulo": "", "texto": ""})
        self.assertEqual(PaginaWeb.actual().tema, "navidad")

    def test_publicar_y_quitar_una_fecha_especial(self):
        self.entrar()
        self.client.post(reverse("oficina:crear_fecha_especial"), {
            "titulo": "Pasá la Navidad con nosotros", "texto": "Cena y brindis.",
            "ingreso": (self.hoy + timedelta(days=5)).isoformat(), "egreso": (self.hoy + timedelta(days=7)).isoformat()})
        self.assertEqual(servicios_oficina.fechas_especiales().count(), 2)
        url = reverse("oficina:cambiar_fecha_especial", args=[self.fecha.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        self.assertEqual(servicios_oficina.fechas_especiales().count(), 1)

    def test_el_cierre_queda_a_nombre_de_quien_lo_hizo(self):
        self.entrar()
        self.client.post(reverse("oficina:caja"), {"contado": "0", "nota": "", "esperado": "0"})
        self.assertEqual(CierreCaja.objects.get().quien, self.empleado.nombre)

    def test_si_no_coincide_la_pantalla_pide_la_aclaracion(self):
        self.entrar()
        respuesta = self.client.post(reverse("oficina:caja"), {"contado": "500", "nota": "", "esperado": "0"})
        self.assertIn("nota", respuesta.context["form"].errors)
        self.assertEqual(CierreCaja.objects.count(), 0)
