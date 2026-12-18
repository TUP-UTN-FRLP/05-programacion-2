"""Tests de la app reservas (ARQUITECTURA.md secciones 11 y 14).

Las fechas son siempre relativas a hoy. Los archivos que se suben van a carpetas
temporales (MEDIA_ROOT y PRIVADO_ROOT) que se borran al terminar cada test.
No se importa `oficina`: los grupos se buscan por su nombre.
"""
import importlib
import re
import shutil
import tempfile
from datetime import datetime, time, timedelta
from itertools import combinations
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode

from django.apps import apps
from django.conf import settings
from django.contrib.auth.models import Group, Permission, User
from django.contrib.messages import constants as niveles
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.test import Client, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import get_resolver, reverse
from django.utils import timezone
from PIL import Image

from habitaciones.models import Habitacion, Temporada
from huespedes.mensajes import leer_respuesta
from huespedes.models import Huesped

from . import eventos, servicios
from .forms import DatosReservaForm
from .models import Acompanante, Evento, Pago, Pedido, Reserva, Resena
from .validaciones import validar_comprobante

CLAVE = "clave-de-prueba-123"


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


def archivo_de(formato, nombre):
    """Un archivo subido con una imagen real del formato dado (PNG, JPEG o WEBP)."""
    contenido = BytesIO()
    Image.new("RGB", (10, 10), "navy").save(contenido, formato)
    return SimpleUploadedFile(nombre, contenido.getvalue())


def pdf_de(nombre="comprobante.pdf", relleno=0):
    """Un PDF mínimo (lo que importa para el validador es el encabezado `%PDF-`)."""
    return SimpleUploadedFile(nombre, b"%PDF-1.4\n" + b"0" * relleno, content_type="application/pdf")


def en_el_dia(dia, hora, minuto=0):
    """Fecha y hora con zona horaria de un día dado."""
    return timezone.make_aware(datetime.combine(dia, time(hora, minuto)))


def crear_huesped(documento="AB123456", nombre="Lucía Pérez", pais="Argentina", **extra):
    return Huesped.objects.create(nombre=nombre, documento=documento, pais=pais, **extra)


def crear_habitacion(numero=3, camas=4, precio="1000.00", **extra):
    return Habitacion.objects.create(numero=numero, camas=camas, precio_noche=Decimal(precio), **extra)


def crear_reserva_directa(huesped, habitacion, ingreso, egreso, personas=1,
                          estado=Reserva.CONFIRMADA):
    """Inserta una reserva sin pasar por el servicio (para armar escenarios, incluso pasados)."""
    noches = (egreso - ingreso).days
    return Reserva.objects.create(
        huesped=huesped, habitacion=habitacion, ingreso=ingreso, egreso=egreso,
        personas=personas, total=habitacion.precio_noche * noches, estado=estado,
    )


class ReservaModeloTest(TestCase):
    """RN-01, RV-07, RV-08, D-05 y métodos de dominio."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion()

    def armar(self, **cambios):
        datos = dict(huesped=self.huesped, habitacion=self.habitacion,
                     ingreso=self.hoy + timedelta(days=5),
                     egreso=self.hoy + timedelta(days=8), personas=2)
        datos.update(cambios)
        return Reserva(**datos)

    def test_reserva_valida_pasa_full_clean(self):
        self.armar().full_clean(exclude=["total"])

    def test_egreso_igual_al_ingreso_es_invalido(self):
        dia = self.hoy + timedelta(days=5)
        with self.assertRaises(ValidationError) as ctx:
            self.armar(ingreso=dia, egreso=dia).full_clean(exclude=["total"])
        self.assertIn("egreso", ctx.exception.message_dict)

    def test_ingreso_hoy_es_valido(self):
        self.armar(ingreso=self.hoy, egreso=self.hoy + timedelta(days=2)).full_clean(exclude=["total"])

    def test_ingreso_en_el_pasado_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(ingreso=self.hoy - timedelta(days=1),
                       egreso=self.hoy + timedelta(days=2)).full_clean(exclude=["total"])
        self.assertIn("ingreso", ctx.exception.message_dict)

    def test_reserva_guardada_con_ingreso_pasado_sigue_siendo_valida(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy - timedelta(days=10), self.hoy - timedelta(days=7))
        reserva.full_clean()

    def test_cero_personas_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(personas=0).full_clean(exclude=["total"])
        self.assertIn("personas", ctx.exception.message_dict)

    def test_estadia_de_30_noches_es_valida(self):
        self.armar(ingreso=self.hoy + timedelta(days=5),
                   egreso=self.hoy + timedelta(days=35)).full_clean(exclude=["total"])

    def test_estadia_de_31_noches_es_invalida(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(ingreso=self.hoy + timedelta(days=5),
                       egreso=self.hoy + timedelta(days=36)).full_clean(exclude=["total"])
        self.assertIn("egreso", ctx.exception.message_dict)

    def test_ingreso_a_365_dias_es_valido(self):
        ingreso = self.hoy + timedelta(days=365)
        self.armar(ingreso=ingreso, egreso=ingreso + timedelta(days=2)).full_clean(exclude=["total"])

    def test_ingreso_a_mas_de_un_anio_es_invalido(self):
        ingreso = self.hoy + timedelta(days=366)
        with self.assertRaises(ValidationError) as ctx:
            self.armar(ingreso=ingreso, egreso=ingreso + timedelta(days=2)).full_clean(exclude=["total"])
        self.assertIn("ingreso", ctx.exception.message_dict)

    def test_huesped_inactivo_no_puede_reservar(self):
        self.huesped.dar_de_baja()
        with self.assertRaises(ValidationError) as ctx:
            self.armar().full_clean(exclude=["total"])
        self.assertIn("huesped", ctx.exception.message_dict)

    def test_habitacion_inactiva_no_puede_reservarse(self):
        self.habitacion.dar_de_baja()
        with self.assertRaises(ValidationError) as ctx:
            self.armar().full_clean(exclude=["total"])
        self.assertIn("habitacion", ctx.exception.message_dict)

    def test_noches_es_la_diferencia_de_fechas(self):
        self.assertEqual(self.armar().noches, 3)

    def test_cancelar_cambia_el_estado(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy + timedelta(days=5), self.hoy + timedelta(days=8))
        self.assertTrue(reserva.puede_cancelarse)
        reserva.cancelar()
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CANCELADA)
        self.assertEqual(Reserva.objects.count(), 1)  # no se borra: queda el historial

    def test_cancelar_dos_veces_lanza_error(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy + timedelta(days=5), self.hoy + timedelta(days=8))
        reserva.cancelar()
        self.assertFalse(reserva.puede_cancelarse)
        with self.assertRaises(ValidationError):
            reserva.cancelar()

    def test_no_se_puede_cancelar_una_reserva_terminada(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                        self.hoy - timedelta(days=10), self.hoy - timedelta(days=7))
        self.assertFalse(reserva.puede_cancelarse)
        with self.assertRaises(ValidationError):
            reserva.cancelar()
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)


class DisponibilidadTest(TestCase):
    """RN-02: sin solapamiento por habitación (solo cuentan las confirmadas)."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion()
        self.ingreso = self.hoy + timedelta(days=10)
        self.egreso = self.hoy + timedelta(days=14)
        self.existente = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)

    def test_fechas_libres_no_lanzan_error(self):
        servicios.validar_disponibilidad(self.habitacion, self.hoy + timedelta(days=20),
                                         self.hoy + timedelta(days=22))

    def test_fechas_solapadas_lanzan_error(self):
        with self.assertRaises(ValidationError) as ctx:
            servicios.validar_disponibilidad(self.habitacion, self.hoy + timedelta(days=12),
                                             self.hoy + timedelta(days=16))
        mensaje = " ".join(ctx.exception.messages)
        self.assertIn("ya está reservada", mensaje)
        self.assertIn(f"{self.ingreso:%d/%m/%Y}", mensaje)
        self.assertIn(f"{self.egreso:%d/%m/%Y}", mensaje)

    def test_reserva_contenida_dentro_de_otra_lanza_error(self):
        with self.assertRaises(ValidationError):
            servicios.validar_disponibilidad(self.habitacion, self.hoy + timedelta(days=11),
                                             self.hoy + timedelta(days=12))

    def test_reserva_que_empieza_el_dia_del_egreso_no_se_solapa(self):
        servicios.validar_disponibilidad(self.habitacion, self.egreso, self.egreso + timedelta(days=2))

    def test_reserva_que_termina_el_dia_del_ingreso_no_se_solapa(self):
        servicios.validar_disponibilidad(self.habitacion, self.ingreso - timedelta(days=2), self.ingreso)

    def test_reserva_cancelada_no_bloquea_fechas(self):
        self.existente.cancelar()
        servicios.validar_disponibilidad(self.habitacion, self.ingreso, self.egreso)

    def test_otra_habitacion_no_se_ve_afectada(self):
        otra = crear_habitacion(numero=4)
        servicios.validar_disponibilidad(otra, self.ingreso, self.egreso)


class CapacidadTest(TestCase):
    """RN-03: personas <= capacidad de la habitación (D-58: una persona por cama si no se carga)."""

    def setUp(self):
        self.habitacion = crear_habitacion(numero=3, camas=4)

    def test_personas_igual_a_camas_es_valido(self):
        servicios.validar_capacidad(self.habitacion, 4)

    def test_personas_menor_a_camas_es_valido(self):
        servicios.validar_capacidad(self.habitacion, 1)

    def test_personas_mayor_a_camas_lanza_error(self):
        with self.assertRaises(ValidationError) as ctx:
            servicios.validar_capacidad(self.habitacion, 6)
        mensaje = " ".join(ctx.exception.messages)
        self.assertIn("3", mensaje)
        self.assertIn("4 personas", mensaje)
        self.assertIn("alojar a 6", mensaje)


class TotalTest(TestCase):
    """RN-04: total = suma de las noches (cada una redondeada a pesos), guardado y congelado."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion(precio="1500.50")

    def armar(self, habitacion, noches):
        return Reserva(huesped=self.huesped, habitacion=habitacion,
                       ingreso=self.hoy + timedelta(days=5),
                       egreso=self.hoy + timedelta(days=5 + noches), personas=1)

    def test_sin_temporada_y_con_precio_entero_el_total_es_noches_por_precio(self):
        habitacion = crear_habitacion(numero=7, precio="1500.00")
        total = servicios.calcular_total(self.armar(habitacion, 3))
        self.assertIsInstance(total, Decimal)
        self.assertEqual(total, Decimal("4500"))

    def test_cada_noche_se_redondea_a_pesos_y_despues_se_suma(self):
        # 1500,50 por noche: cada noche vale 1501 y tres noches suman 4503 (no 4501,50)
        self.assertEqual(servicios.calcular_total(self.armar(self.habitacion, 3)), Decimal("4503"))

    def test_total_no_cambia_si_despues_cambia_el_precio(self):
        reserva = servicios.crear_reserva(self.huesped, self.habitacion,
                                          self.hoy + timedelta(days=5), self.hoy + timedelta(days=7), 2)
        self.habitacion.precio_noche = Decimal("9999.00")
        self.habitacion.save()
        reserva.refresh_from_db()
        self.assertEqual(reserva.total, Decimal("3002.00"))


class CrearReservaTest(TestCase):
    """Servicio completo: RN-01 a RN-04 juntas."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion(camas=4, precio="1000.00")

    def test_crear_reserva_valida_queda_confirmada_con_total(self):
        reserva = servicios.crear_reserva(self.huesped, self.habitacion,
                                          self.hoy + timedelta(days=5), self.hoy + timedelta(days=8), 3)
        self.assertIsNotNone(reserva.pk)
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)
        self.assertEqual(reserva.total, Decimal("3000.00"))
        self.assertEqual(Reserva.objects.count(), 1)

    def test_crear_reserva_con_egreso_invalido_no_guarda_nada(self):
        with self.assertRaises(ValidationError):
            servicios.crear_reserva(self.huesped, self.habitacion,
                                    self.hoy + timedelta(days=8), self.hoy + timedelta(days=5), 2)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_crear_reserva_con_mas_personas_que_camas_no_guarda_nada(self):
        with self.assertRaises(ValidationError):
            servicios.crear_reserva(self.huesped, self.habitacion,
                                    self.hoy + timedelta(days=5), self.hoy + timedelta(days=8), 5)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_crear_reserva_solapada_no_guarda_nada(self):
        servicios.crear_reserva(self.huesped, self.habitacion,
                                self.hoy + timedelta(days=5), self.hoy + timedelta(days=8), 2)
        with self.assertRaises(ValidationError):
            servicios.crear_reserva(self.huesped, self.habitacion,
                                    self.hoy + timedelta(days=7), self.hoy + timedelta(days=10), 2)
        self.assertEqual(Reserva.objects.count(), 1)


class ReservaVistasTest(TestCase):
    """Vistas con login: alta en 3 pasos, listado, detalle y cancelación (RF-03, RF-04, RN-02, D-24, D-39, D-79)."""

    def setUp(self):
        usar_carpetas_temporales(self)
        self.hoy = timezone.localdate()
        self.usuario = User.objects.create_user("recepcion", password=CLAVE)
        self.client.login(username="recepcion", password=CLAVE)
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion(numero=3, camas=4, precio="1000.00")
        self.ingreso = self.hoy + timedelta(days=10)
        self.egreso = self.hoy + timedelta(days=13)

    def fechas(self, **cambios):
        datos = {"ingreso": self.ingreso.isoformat(), "egreso": self.egreso.isoformat(), "personas": 2}
        datos.update(cambios)
        return datos

    def url_paso(self, **cambios):
        """La URL de la nueva reserva con las fechas en la dirección (todo viaja en el querystring)."""
        return reverse("reservas:crear_reserva") + "?" + urlencode(self.fechas(**cambios))

    def url_paso_3(self, **cambios):
        return self.url_paso(habitacion=self.habitacion.pk, **cambios)

    def datos_alta(self, **cambios):
        """Lo que manda el paso 3: es la primera vez que viene y paga todo en efectivo."""
        datos = {"primera_vez": "si", "nombre": "Marco Rossi", "telefono": "2944123456",
                 "forma_pago": Reserva.EFECTIVO, "pago": "ahora"}
        datos.update(cambios)
        return datos

    def mensajes(self, respuesta):
        # El monto usa un espacio que no corta el renglón: se lo cambia por uno común para comparar
        return [str(m).replace("\u00a0", " ") for m in respuesta.context["messages"]]

    # ------------------------------------------------------------ los 3 pasos

    def test_paso_1_sin_fechas_muestra_la_busqueda(self):
        respuesta = self.client.get(reverse("reservas:crear_reserva"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["paso"], 1)
        self.assertIn("busqueda", respuesta.context)
        self.assertIsNone(respuesta.context["huesped"])

    def test_paso_2_lista_las_habitaciones_libres(self):
        respuesta = self.client.get(self.url_paso())
        self.assertEqual(respuesta.context["paso"], 2)
        self.assertEqual([r["habitacion"] for r in respuesta.context["resultados"]], [self.habitacion])
        resultado = respuesta.context["resultados"][0]
        self.assertEqual(resultado["noches"], 3)
        self.assertEqual(resultado["total"], Decimal("3000"))

    def test_paso_2_no_ofrece_la_ocupada_ni_la_inactiva_ni_la_chica(self):
        ocupada = crear_habitacion(numero=4, camas=4)
        inactiva = crear_habitacion(numero=5, camas=4)
        inactiva.dar_de_baja()
        chica = crear_habitacion(numero=6, camas=1)
        crear_reserva_directa(self.huesped, ocupada, self.ingreso, self.egreso)
        respuesta = self.client.get(self.url_paso())
        ofrecidas = [r["habitacion"] for r in respuesta.context["resultados"]]
        self.assertEqual(ofrecidas, [self.habitacion])
        self.assertNotIn(chica, ofrecidas)

    def test_paso_3_trae_formulario_cotizacion_y_datos_elegidos(self):
        respuesta = self.client.get(self.url_paso_3())
        self.assertEqual(respuesta.context["paso"], 3)
        self.assertIsInstance(respuesta.context["form"], DatosReservaForm)
        self.assertEqual(respuesta.context["habitacion"], self.habitacion)
        self.assertEqual(respuesta.context["cotizacion"]["total"], Decimal("3000"))
        self.assertEqual(respuesta.context["ingreso"], self.ingreso)
        self.assertEqual(respuesta.context["egreso"], self.egreso)
        self.assertEqual(respuesta.context["personas"], 2)
        self.assertEqual(respuesta.context["form"]["forma_pago"].value(), Reserva.TRANSFERENCIA)
        self.assertEqual(respuesta.context["form"]["pago"].value(), "24")

    def test_si_la_habitacion_ya_no_esta_libre_vuelve_al_paso_2_con_un_aviso(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        respuesta = self.client.get(self.url_paso_3(), follow=True)
        self.assertEqual(respuesta.redirect_chain[0][0], self.url_paso())
        self.assertEqual(respuesta.context["paso"], 2)
        self.assertTrue(any("ya no está libre" in m for m in self.mensajes(respuesta)))

    # ------------------------------------------------------------ fechas inválidas (modelo)

    def test_egreso_anterior_al_ingreso_marca_el_campo_y_no_deja_avanzar(self):
        respuesta = self.client.get(self.url_paso(egreso=(self.ingreso - timedelta(days=1)).isoformat()))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["paso"], 1)
        self.assertIn("egreso", respuesta.context["busqueda"].errors)

    # ------------------------------------------------------------ guardar (paso 3)

    def test_alta_valida_redirige_al_detalle(self):
        respuesta = self.client.post(self.url_paso_3(), self.datos_alta())
        reserva = Reserva.objects.get()
        self.assertRedirects(respuesta, reverse("reservas:detalle_reserva", args=[reserva.pk]))
        self.assertEqual(reserva.total, Decimal("3000.00"))
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)

    def test_alta_rapida_crea_el_huesped_nuevo_con_nombre_y_telefono(self):
        self.client.post(self.url_paso_3(), self.datos_alta())
        nuevo = Huesped.objects.get(nombre="Marco Rossi")
        self.assertEqual(nuevo.telefono, "+5492944123456")
        self.assertEqual(Reserva.objects.get().huesped, nuevo)

    def test_alta_rapida_reutiliza_al_huesped_con_el_mismo_nombre_y_telefono(self):
        self.client.post(self.url_paso_3(), self.datos_alta())
        self.habitacion = crear_habitacion(numero=4)
        self.client.post(self.url_paso_3(), self.datos_alta())
        self.assertEqual(Huesped.objects.filter(nombre="Marco Rossi").count(), 1)
        self.assertEqual(Reserva.objects.count(), 2)

    def test_alta_con_alergias_de_31_letras_es_invalida(self):
        respuesta = self.client.post(self.url_paso_3(), self.datos_alta(tiene_alergias="on", alergias="a" * 31))
        self.assertIn("alergias", respuesta.context["form"].errors)
        self.assertEqual(Huesped.objects.count(), 1)

    def test_guardar_el_lugar_24_horas_deja_la_reserva_pendiente_sin_pagos(self):
        antes = timezone.now()
        self.client.post(self.url_paso_3(), self.datos_alta(pago="24"))
        reserva = Reserva.objects.get()
        self.assertEqual(reserva.estado, Reserva.PENDIENTE)
        self.assertEqual(reserva.pagos.count(), 0)
        self.assertGreaterEqual(reserva.vence_en, antes + timedelta(hours=24))
        self.assertLess(reserva.vence_en, timezone.now() + timedelta(hours=24, seconds=5))

    def test_ya_pago_con_transferencia_cobra_lo_mismo_que_en_efectivo(self):
        self.client.post(self.url_paso_3(), self.datos_alta(forma_pago=Reserva.TRANSFERENCIA, verificado="on"))
        reserva = Reserva.objects.get()
        self.assertEqual(reserva.total, Decimal("3000"))
        self.assertEqual(reserva.descuento, 0)
        self.assertEqual(reserva.pagado, Decimal("3000"))
        self.assertEqual(reserva.saldo, 0)
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)

    def test_monto_con_el_lugar_guardado_es_invalido(self):
        respuesta = self.client.post(self.url_paso_3(), self.datos_alta(pago="24", monto="1000"))
        self.assertIn("monto", respuesta.context["form"].errors)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_comprobante_con_el_pago_queda_en_la_carpeta_privada(self):
        respuesta = self.client.post(self.url_paso_3(), self.datos_alta(comprobante=archivo_de("PNG", "pago.png")))
        pago = Pago.objects.get()
        self.assertEqual(respuesta.status_code, 302)
        self.assertTrue((self.privado / pago.comprobante.name).is_file())
        self.assertEqual(list(self.media.rglob("*.png")), [])

    def test_si_falla_el_pago_no_queda_huesped_reserva_ni_pago(self):
        respuesta = self.client.post(self.url_paso_3(), self.datos_alta(monto="999999"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(any("solo le faltan" in m for m in self.mensajes(respuesta)))
        self.assertEqual(Huesped.objects.filter(nombre="Marco Rossi").count(), 0)
        self.assertEqual(Reserva.objects.count(), 0)
        self.assertEqual(Pago.objects.count(), 0)

    def test_solapada_al_guardar_vuelve_al_paso_2_y_no_guarda(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.ingreso + timedelta(days=1), self.egreso)
        respuesta = self.client.post(self.url_paso_3(), self.datos_alta(), follow=True)
        self.assertEqual(respuesta.context["paso"], 2)
        self.assertTrue(any("ya no está libre" in m for m in self.mensajes(respuesta)))
        self.assertEqual(Reserva.objects.count(), 1)

    # ------------------------------------------------------------ listado y detalle

    def test_listado_filtra_por_estado(self):
        confirmada = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        cancelada = crear_reserva_directa(self.huesped, self.habitacion,
                                          self.ingreso + timedelta(days=20), self.egreso + timedelta(days=20),
                                          estado=Reserva.CANCELADA)
        respuesta = self.client.get(reverse("reservas:listar_reservas"), {"estado": "cancelada"})
        reservas = list(respuesta.context["page_obj"])
        self.assertIn(cancelada, reservas)
        self.assertNotIn(confirmada, reservas)

    def test_listado_filtra_pendientes_y_vencidas(self):
        vigente = servicios.crear_reserva(self.huesped, self.habitacion, self.ingreso, self.egreso, 2, horas=24)
        vencida = servicios.crear_reserva(self.huesped, crear_habitacion(numero=4), self.ingreso, self.egreso, 2, horas=2)
        Reserva.objects.filter(pk=vencida.pk).update(vence_en=timezone.now() - timedelta(minutes=1))
        url = reverse("reservas:listar_reservas")
        pendientes = list(self.client.get(url, {"estado": "pendiente"}).context["page_obj"])
        vencidas = list(self.client.get(url, {"estado": "vencida"}).context["page_obj"])
        self.assertEqual(pendientes, [vigente])
        self.assertEqual(vencidas, [vencida])

    def test_listado_busca_tambien_por_telefono(self):
        otro = crear_huesped(documento="XY654321", nombre="Marco Rossi", telefono="+5492944123456")
        mia = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        ajena = crear_reserva_directa(otro, self.habitacion,
                                      self.ingreso + timedelta(days=20), self.egreso + timedelta(days=20))
        respuesta = self.client.get(reverse("reservas:listar_reservas"), {"q": "2944123456"})
        reservas = list(respuesta.context["page_obj"])
        self.assertIn(ajena, reservas)
        self.assertNotIn(mia, reservas)

    def test_listado_ordena_vigentes_por_cercania_luego_terminadas_y_al_final_canceladas(self):
        h = self.habitacion
        lejana = crear_reserva_directa(self.huesped, h, self.hoy + timedelta(days=30), self.hoy + timedelta(days=32))
        cercana = crear_reserva_directa(self.huesped, h, self.hoy + timedelta(days=2), self.hoy + timedelta(days=4))
        en_curso = crear_reserva_directa(self.huesped, h, self.hoy - timedelta(days=1), self.hoy + timedelta(days=1))
        vieja = crear_reserva_directa(self.huesped, h, self.hoy - timedelta(days=20), self.hoy - timedelta(days=18))
        reciente = crear_reserva_directa(self.huesped, h, self.hoy - timedelta(days=5), self.hoy - timedelta(days=3))
        cancelada = crear_reserva_directa(self.huesped, h, self.hoy + timedelta(days=1), self.hoy + timedelta(days=3),
                                          estado=Reserva.CANCELADA)
        respuesta = self.client.get(reverse("reservas:listar_reservas"))
        self.assertEqual(list(respuesta.context["page_obj"]),
                         [en_curso, cercana, lejana, reciente, vieja, cancelada])

    def test_detalle_responde_200_con_la_reserva_y_sus_pagos(self):
        reserva = servicios.crear_reserva(self.huesped, self.habitacion, self.ingreso, self.egreso, 2)
        servicios.registrar_pago(reserva, Decimal("1000"), Reserva.EFECTIVO)
        respuesta = self.client.get(reverse("reservas:detalle_reserva", args=[reserva.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["reserva"], reserva)
        self.assertEqual(len(respuesta.context["pagos"]), 1)

    # ------------------------------------------------------------ cancelar

    def test_cancelar_por_get_muestra_confirmacion_sin_cambiar(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        respuesta = self.client.get(reverse("reservas:cancelar_reserva", args=[reserva.pk]))
        self.assertEqual(respuesta.status_code, 200)
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)

    def test_cancelar_por_post_cancela(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        respuesta = self.client.post(reverse("reservas:cancelar_reserva", args=[reserva.pk]))
        self.assertRedirects(respuesta, reverse("reservas:detalle_reserva", args=[reserva.pk]))
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CANCELADA)
        self.assertEqual(Reserva.objects.count(), 1)

    def test_cancelar_con_plata_cobrada_avisa_que_hay_que_devolverla(self):
        reserva = servicios.crear_reserva(self.huesped, self.habitacion, self.ingreso, self.egreso, 2)
        servicios.registrar_pago(reserva, Decimal("1000"), Reserva.EFECTIVO)
        respuesta = self.client.post(reverse("reservas:cancelar_reserva", args=[reserva.pk]), follow=True)
        self.assertTrue(any("$ 1.000" in m for m in self.mensajes(respuesta)))
        self.assertEqual(Pago.objects.count(), 1)  # no devuelve sola la plata en efectivo

    def test_cancelar_libera_las_fechas_para_otra_reserva(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        self.client.post(reverse("reservas:cancelar_reserva", args=[reserva.pk]))
        self.client.post(self.url_paso_3(), self.datos_alta())
        self.assertEqual(Reserva.objects.filter(estado=Reserva.CONFIRMADA).count(), 1)
        self.assertEqual(Reserva.objects.count(), 2)


class AutenticacionTest(TestCase):
    """RF-08 (bonus): la gestión pide login; portada y catálogo son públicos."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.usuario = User.objects.create_user("recepcion", password="clave-de-prueba-123")
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion()
        self.reserva = crear_reserva_directa(self.huesped, self.habitacion,
                                             self.hoy + timedelta(days=5), self.hoy + timedelta(days=8))

    def urls_de_gestion(self):
        return [
            reverse("reservas:listar_reservas"),
            reverse("reservas:crear_reserva"),
            reverse("reservas:detalle_reserva", args=[self.reserva.pk]),
            reverse("reservas:cancelar_reserva", args=[self.reserva.pk]),
            reverse("huespedes:listar_huespedes"),
            reverse("huespedes:crear_huesped"),
            reverse("huespedes:detalle_huesped", args=[self.huesped.pk]),
            reverse("huespedes:editar_huesped", args=[self.huesped.pk]),
            reverse("huespedes:dar_de_baja_huesped", args=[self.huesped.pk]),
            reverse("habitaciones:listar_habitaciones"),
            reverse("habitaciones:crear_habitacion"),
            reverse("habitaciones:editar_habitacion", args=[self.habitacion.pk]),
            reverse("habitaciones:dar_de_baja_habitacion", args=[self.habitacion.pk]),
            reverse("habitaciones:listar_comodidades"),
            reverse("habitaciones:crear_comodidad"),
        ]

    def test_anonimo_es_redirigido_al_login_en_cada_vista_de_gestion(self):
        for url in self.urls_de_gestion():
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertRedirects(respuesta, f"{reverse('login')}?next={url}")

    def test_portada_y_catalogo_son_publicos(self):
        for nombre in ("reservas:portada", "habitaciones:catalogo", "reservas:disponibilidad"):
            with self.subTest(nombre=nombre):
                self.assertEqual(self.client.get(reverse(nombre)).status_code, 200)

    def test_login_correcto_redirige_al_panel_de_hoy(self):
        respuesta = self.client.post(reverse("login"), {"username": "recepcion",
                                                         "password": "clave-de-prueba-123"})
        self.assertRedirects(respuesta, reverse("reservas:panel"))

    def test_login_con_clave_incorrecta_no_inicia_sesion(self):
        respuesta = self.client.post(reverse("login"), {"username": "recepcion", "password": "incorrecta"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_por_post_redirige_a_la_portada(self):
        self.client.login(username="recepcion", password="clave-de-prueba-123")
        respuesta = self.client.post(reverse("logout"))
        self.assertRedirects(respuesta, reverse("reservas:portada"))
        self.assertNotIn("_auth_user_id", self.client.session)


class ReservaAdminTest(TestCase):
    """RF-09: el admin de reservas solo consulta y cancela."""

    def setUp(self):
        hoy = timezone.localdate()
        User.objects.create_superuser("admin", password="clave-de-prueba-123")
        self.client.login(username="admin", password="clave-de-prueba-123")
        crear_reserva_directa(crear_huesped(), crear_habitacion(),
                              hoy + timedelta(days=5), hoy + timedelta(days=8))

    def test_admin_lista_reservas_para_superusuario(self):
        respuesta = self.client.get(reverse("admin:reservas_reserva_changelist"))
        self.assertEqual(respuesta.status_code, 200)

    def test_admin_no_permite_agregar_reservas(self):
        respuesta = self.client.get(reverse("admin:reservas_reserva_add"))
        self.assertEqual(respuesta.status_code, 403)


class DisponibilidadVistaTest(TestCase):
    """Página pública de disponibilidad y caja de reserva del detalle."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.privada = crear_habitacion(numero=2, camas=1, capacidad=2, precio="3000.00")
        self.url = reverse("reservas:disponibilidad")
        self.fechas = {"ingreso": (self.hoy + timedelta(days=10)).isoformat(),
                       "egreso": (self.hoy + timedelta(days=12)).isoformat(), "personas": 2}

    def test_con_fechas_muestra_las_libres_sin_login(self):
        respuesta = self.client.get(self.url, self.fechas)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(len(respuesta.context["resultados"]), 1)
        self.assertContains(respuesta, "Consultar por WhatsApp")  # el visitante consulta, no reserva (D-64)

    def test_con_fechas_invertidas_marca_el_error_en_el_campo(self):
        datos = dict(self.fechas, ingreso=self.fechas["egreso"], egreso=self.fechas["ingreso"])
        respuesta = self.client.get(self.url, datos)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("egreso", respuesta.context["form"].errors)
        self.assertIsNone(respuesta.context["resultados"])

    def test_desde_la_caja_de_reserva_confirma_la_habitacion_libre(self):
        respuesta = self.client.get(self.url, dict(self.fechas, habitacion=self.privada.pk))
        self.assertEqual(respuesta.context["elegida"]["total"], Decimal("6000.00"))
        self.assertContains(respuesta, "está libre")


class PortadaTest(TestCase):
    """Portada pública (D-56): buscador por fechas y las más reservadas con datos reales."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.h1 = crear_habitacion(numero=1, camas=2)
        self.h2 = crear_habitacion(numero=2, camas=2)

    def test_portada_es_publica_y_trae_el_buscador_por_fechas(self):
        respuesta = self.client.get(reverse("reservas:portada"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, reverse("reservas:disponibilidad"))
        self.assertNotContains(respuesta, "favoritas")  # 2.1: sin afirmaciones falsas

    def test_sin_reservas_no_dice_las_mas_reservadas(self):
        respuesta = self.client.get(reverse("reservas:portada"))
        self.assertFalse(respuesta.context["son_las_mas_reservadas"])
        self.assertContains(respuesta, "Algunas de nuestras habitaciones")

    def test_las_mas_reservadas_se_ordenan_por_reservas_confirmadas(self):
        for dias in (5, 10):
            crear_reserva_directa(self.huesped, self.h2, self.hoy + timedelta(days=dias),
                                  self.hoy + timedelta(days=dias + 2))
        crear_reserva_directa(self.huesped, self.h1, self.hoy + timedelta(days=5),
                              self.hoy + timedelta(days=7))
        crear_reserva_directa(self.huesped, self.h1, self.hoy + timedelta(days=20),
                              self.hoy + timedelta(days=22), estado=Reserva.CANCELADA)
        mas_reservadas = list(servicios.habitaciones_mas_reservadas())
        self.assertEqual(mas_reservadas, [self.h2, self.h1])
        self.assertEqual(mas_reservadas[0].veces, 2)
        self.assertEqual(mas_reservadas[1].veces, 1)  # la cancelada no cuenta


class PanelHoyTest(TestCase):
    """D-61: panel "Hoy" del personal con llegadas, salidas, ocupación e ingresos."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.h1 = crear_habitacion(numero=1, camas=2, precio="1000.00")
        self.h2 = crear_habitacion(numero=2, camas=2, precio="1000.00")
        self.llega = crear_reserva_directa(self.huesped, self.h1, self.hoy, self.hoy + timedelta(days=2))
        self.se_va = crear_reserva_directa(self.huesped, self.h2, self.hoy - timedelta(days=2), self.hoy)
        User.objects.create_user("recepcion", password="clave-de-prueba-123")

    def test_panel_pide_login(self):
        respuesta = self.client.get(reverse("reservas:panel"))
        self.assertRedirects(respuesta, f"{reverse('login')}?next={reverse('reservas:panel')}")

    def test_resumen_cuenta_llegadas_salidas_y_ocupacion(self):
        resumen = servicios.resumen_de_hoy()
        self.assertEqual(list(resumen["llegadas"]), [self.llega])
        self.assertEqual(list(resumen["salidas"]), [self.se_va])
        self.assertEqual(resumen["habitaciones_ocupadas"], 1)  # la que se va hoy ya no duerme acá
        self.assertEqual(resumen["ocupacion"], 50)

    def test_panel_muestra_los_datos_del_dia(self):
        self.client.login(username="recepcion", password="clave-de-prueba-123")
        respuesta = self.client.get(reverse("reservas:panel"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, "Llegan hoy")
        self.assertContains(respuesta, "una habitación nunca se reserva dos veces")


# ======================================================================== Fase 2: Recepción (ARQUITECTURA.md sección 14)


class Escenario(TestCase):
    """Base de los tests de la Fase 2: un huésped, una habitación de 4 camas a $ 1.000 y una estadía de 3 noches."""

    def setUp(self):
        usar_carpetas_temporales(self)
        self.hoy = timezone.localdate()
        self.huesped = crear_huesped()
        self.habitacion = crear_habitacion(numero=3, camas=4, precio="1000.00")
        self.ingreso = self.hoy + timedelta(days=10)
        self.egreso = self.hoy + timedelta(days=13)

    def reserva(self, forma_pago=Reserva.EFECTIVO, horas=None, personas=2, habitacion=None,
                ingreso=None, egreso=None):
        """Una reserva creada por el servicio (3 noches a 1.000: total 3.000)."""
        return servicios.crear_reserva(
            self.huesped, habitacion or self.habitacion, ingreso or self.ingreso,
            egreso or self.egreso, personas, forma_pago=forma_pago, horas=horas,
        )

    def vencer(self, reserva, minutos=1):
        """Hace que el plazo de una pendiente haya terminado hace `minutos`."""
        Reserva.objects.filter(pk=reserva.pk).update(vence_en=timezone.now() - timedelta(minutes=minutos))
        reserva.refresh_from_db()
        return reserva

    def pendiente_directa(self, habitacion, ingreso, egreso, vence_en, huesped=None):
        """Una pendiente armada sin pasar por el servicio (para fijar el plazo exacto)."""
        noches = (egreso - ingreso).days
        return Reserva.objects.create(
            huesped=huesped or self.huesped, habitacion=habitacion, ingreso=ingreso, egreso=egreso,
            personas=1, total=habitacion.precio_noche * noches, total_lista=habitacion.precio_noche * noches,
            estado=Reserva.PENDIENTE, vence_en=vence_en,
        )


class ReservaPendienteModeloTest(Escenario):
    """D-78: reservas que esperan el pago, plazo y propiedades calculadas."""

    def armar(self, **cambios):
        datos = dict(huesped=self.huesped, habitacion=self.habitacion, ingreso=self.ingreso,
                     egreso=self.egreso, personas=2, estado=Reserva.PENDIENTE,
                     vence_en=timezone.now() + timedelta(hours=2))
        datos.update(cambios)
        return Reserva(**datos)

    def test_pendiente_sin_plazo_es_invalida(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(vence_en=None).full_clean(exclude=["total"])
        self.assertIn("vence_en", ctx.exception.message_dict)

    def test_pendiente_con_plazo_es_valida(self):
        self.armar().full_clean(exclude=["total"])

    def test_en_los_otros_estados_el_plazo_se_vacia(self):
        for estado in (Reserva.CONFIRMADA, Reserva.CANCELADA):
            with self.subTest(estado=estado):
                reserva = self.armar(estado=estado)
                reserva.full_clean(exclude=["total"])
                self.assertIsNone(reserva.vence_en)

    def test_pendiente_con_plazo_vigente_no_esta_vencida_y_guarda_el_lugar(self):
        reserva = self.armar()
        self.assertFalse(reserva.vencida)
        self.assertTrue(reserva.guarda_lugar)
        self.assertEqual(reserva.etapa, "Esperando el pago")

    def test_pendiente_con_plazo_pasado_esta_vencida_y_no_guarda_el_lugar(self):
        reserva = self.armar(vence_en=timezone.now() - timedelta(minutes=1))
        self.assertTrue(reserva.vencida)
        self.assertFalse(reserva.guarda_lugar)
        self.assertEqual(reserva.etapa, "Venció el plazo")

    def test_confirmada_guarda_el_lugar_y_cancelada_no(self):
        self.assertTrue(self.armar(estado=Reserva.CONFIRMADA).guarda_lugar)
        self.assertFalse(self.armar(estado=Reserva.CANCELADA).guarda_lugar)
        self.assertFalse(self.armar(estado=Reserva.CONFIRMADA).vencida)

    def test_pagado_resta_las_devoluciones_y_saldo_nunca_es_negativo(self):
        reserva = self.reserva()
        servicios.registrar_pago(reserva, Decimal("3000"), Reserva.EFECTIVO)
        servicios.registrar_devolucion(reserva, Decimal("500"), Reserva.EFECTIVO)
        self.assertEqual(reserva.pagado, Decimal("2500"))
        self.assertEqual(reserva.saldo, Decimal("500"))
        Reserva.objects.filter(pk=reserva.pk).update(total=Decimal("100"))
        reserva.refresh_from_db()
        self.assertEqual(reserva.saldo, 0)  # pagó de más respecto del total: el saldo no baja de 0

    def test_sin_descuento_el_total_es_el_mismo_con_cualquier_forma_de_pago(self):
        for numero, (forma, _) in enumerate(Reserva.FORMAS_DE_PAGO, start=10):
            with self.subTest(forma=forma):
                reserva = self.reserva(forma_pago=forma, habitacion=crear_habitacion(numero=numero))
                self.assertEqual((reserva.total, reserva.total_lista), (Decimal("3000"), Decimal("3000")))
                self.assertEqual(reserva.descuento, 0)

    def test_solo_se_paga_con_efectivo_o_transferencia(self):
        self.assertEqual([clave for clave, _ in Reserva.FORMAS_DE_PAGO], ["efectivo", "transferencia"])
        with self.assertRaises(ValidationError) as ctx:
            self.armar(forma_pago="tarjeta").full_clean(exclude=["total"])
        self.assertIn("forma_pago", ctx.exception.message_dict)

    def test_puede_cobrarse_solo_si_no_esta_cancelada_y_falta_plata(self):
        reserva = self.reserva()
        self.assertTrue(reserva.puede_cobrarse)
        servicios.registrar_pago(reserva, Decimal("3000"), Reserva.EFECTIVO)
        self.assertFalse(reserva.puede_cobrarse)
        otra = self.reserva(habitacion=crear_habitacion(numero=4))
        servicios.cancelar_reserva(otra)
        otra.refresh_from_db()
        self.assertFalse(otra.puede_cobrarse)


class DisponibilidadFase2Test(Escenario):
    """D-70 y D-78: pendientes que bloquean, vencidas que no, y mantenimiento."""

    def test_una_pendiente_con_plazo_vigente_bloquea_la_habitacion(self):
        self.reserva(horas=24)
        with self.assertRaises(ValidationError) as ctx:
            servicios.validar_disponibilidad(self.habitacion, self.ingreso, self.egreso)
        self.assertIn("ya está reservada", " ".join(ctx.exception.messages))

    def test_una_pendiente_vencida_no_bloquea(self):
        self.vencer(self.reserva(horas=2))
        servicios.validar_disponibilidad(self.habitacion, self.ingreso, self.egreso)
        self.assertEqual(servicios.reservas_que_se_cruzan(self.ingreso, self.egreso).count(), 0)

    def test_borde_exacto_del_plazo_a_la_hora_justa_ya_no_bloquea(self):
        ahora = timezone.now()
        self.pendiente_directa(self.habitacion, self.ingreso, self.egreso, vence_en=ahora)
        with mock.patch("django.utils.timezone.now", return_value=ahora):
            servicios.validar_disponibilidad(self.habitacion, self.ingreso, self.egreso)

    def test_excluir_deja_afuera_a_la_propia_reserva(self):
        reserva = self.reserva(horas=24)
        servicios.validar_disponibilidad(self.habitacion, self.ingreso, self.egreso, excluir=reserva)

    def test_mantenimiento_el_ultimo_dia_todavia_bloquea_el_ingreso(self):
        hasta = self.hoy + timedelta(days=5)
        self.habitacion.marcar_mantenimiento(hasta)
        with self.assertRaises(ValidationError) as ctx:
            servicios.validar_disponibilidad(self.habitacion, hasta, hasta + timedelta(days=2))
        mensaje = " ".join(ctx.exception.messages)
        self.assertIn("no está disponible hasta el", mensaje)
        self.assertIn(f"{hasta:%d/%m}", mensaje)

    def test_mantenimiento_el_dia_siguiente_ya_se_puede_ingresar(self):
        hasta = self.hoy + timedelta(days=5)
        self.habitacion.marcar_mantenimiento(hasta)
        dia = hasta + timedelta(days=1)
        servicios.validar_disponibilidad(self.habitacion, dia, dia + timedelta(days=2))

    def test_crear_reserva_en_mantenimiento_no_guarda_nada(self):
        self.habitacion.marcar_mantenimiento(self.ingreso)
        with self.assertRaises(ValidationError):
            self.reserva()
        self.assertEqual(Reserva.objects.count(), 0)

    def test_habitaciones_disponibles_deja_afuera_las_que_estan_en_mantenimiento(self):
        otra = crear_habitacion(numero=4, camas=4)
        self.habitacion.marcar_mantenimiento(self.ingreso)
        libres = [r["habitacion"] for r in servicios.habitaciones_disponibles(self.ingreso, self.egreso, 2)]
        self.assertEqual(libres, [otra])

    def test_habitaciones_disponibles_deja_afuera_las_que_guardan_lugar_pendiente(self):
        otra = crear_habitacion(numero=4, camas=4)
        self.reserva(horas=24)
        libres = [r["habitacion"] for r in servicios.habitaciones_disponibles(self.ingreso, self.egreso, 2)]
        self.assertEqual(libres, [otra])

    def test_habitaciones_disponibles_trae_el_total_de_la_estadia(self):
        resultado = servicios.habitaciones_disponibles(self.ingreso, self.egreso, 2)[0]
        self.assertEqual((resultado["noches"], resultado["total"]), (3, Decimal("3000")))


class CotizacionTest(Escenario):
    """D-77: total por noche, con las temporadas."""

    def temporada(self, desde, hasta, ajuste, nombre="Temporada"):
        return Temporada.objects.create(nombre=nombre, desde=desde, hasta=hasta, ajuste=ajuste)

    def test_sin_temporadas_el_total_es_noches_por_precio(self):
        cotizacion = servicios.cotizar(self.habitacion, self.ingreso, self.egreso)
        self.assertEqual(cotizacion["noches"], 3)
        self.assertEqual(cotizacion["total"], Decimal("3000"))
        self.assertEqual(len(cotizacion["detalle"]), 3)
        self.assertTrue(all(d["temporada"] is None for d in cotizacion["detalle"]))

    def test_temporada_a_mitad_de_la_estadia_solo_ajusta_las_noches_que_cubre(self):
        temporada = self.temporada(self.ingreso + timedelta(days=1), self.ingreso + timedelta(days=20), 50)
        cotizacion = servicios.cotizar(self.habitacion, self.ingreso, self.egreso)
        self.assertEqual([d["precio"] for d in cotizacion["detalle"]],
                         [Decimal("1000"), Decimal("1500"), Decimal("1500")])
        self.assertEqual(cotizacion["total"], Decimal("4000"))
        self.assertIsNone(cotizacion["detalle"][0]["temporada"])
        self.assertEqual(cotizacion["detalle"][1]["temporada"], temporada)

    def test_el_dia_del_egreso_no_cuenta_como_noche(self):
        self.temporada(self.egreso, self.egreso + timedelta(days=5), 100)
        self.assertEqual(servicios.cotizar(self.habitacion, self.ingreso, self.egreso)["total"], Decimal("3000"))

    def test_una_temporada_mas_barata_no_se_muestra_como_ahorro(self):
        self.temporada(self.ingreso, self.egreso, -20)
        cotizacion = servicios.cotizar(self.habitacion, self.ingreso, self.egreso)
        self.assertEqual((cotizacion["total"], cotizacion["lista"]), (Decimal("2400"), Decimal("2400")))
        self.assertEqual(cotizacion["ahorro"], 0)

    def test_el_total_guardado_no_cambia_si_despues_se_borra_la_temporada(self):
        temporada = self.temporada(self.ingreso, self.egreso, 50)
        reserva = self.reserva()
        temporada.delete()
        reserva.refresh_from_db()
        self.assertEqual(reserva.total, Decimal("4500"))


class CrearReservaFase2Test(Escenario):
    """D-78: reservas confirmadas o pendientes con plazo de 2 o 24 horas."""

    def test_sin_horas_nace_confirmada_y_sin_plazo(self):
        reserva = self.reserva()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)
        self.assertIsNone(reserva.vence_en)

    def test_con_horas_nace_pendiente_con_plazo(self):
        for horas in (2, 24):
            with self.subTest(horas=horas):
                habitacion = crear_habitacion(numero=20 + horas)
                antes = timezone.now()
                reserva = self.reserva(horas=horas, habitacion=habitacion)
                self.assertEqual(reserva.estado, Reserva.PENDIENTE)
                self.assertGreaterEqual(reserva.vence_en, antes + timedelta(hours=horas))
                self.assertLess(reserva.vence_en, timezone.now() + timedelta(hours=horas, seconds=5))

    def test_un_plazo_que_no_es_2_ni_24_es_error_y_no_guarda(self):
        for horas in (1, 5, 48, 0):
            with self.subTest(horas=horas):
                with self.assertRaises(ValidationError):
                    self.reserva(horas=horas)
        self.assertEqual(Reserva.objects.count(), 0)


class PagoModeloTest(Escenario):
    """D-80: validaciones del modelo Pago."""

    def setUp(self):
        super().setUp()
        self.reserva_base = self.reserva()

    def armar(self, **cambios):
        datos = dict(reserva=self.reserva_base, tipo=Pago.COBRO, medio=Reserva.EFECTIVO, monto=Decimal("1000"))
        datos.update(cambios)
        return Pago(**datos)

    def test_pago_valido_pasa_full_clean(self):
        self.armar().full_clean()

    def test_monto_cero_o_negativo_es_invalido(self):
        for monto in (Decimal("0"), Decimal("-5")):
            with self.subTest(monto=monto):
                with self.assertRaises(ValidationError) as ctx:
                    self.armar(monto=monto).full_clean()
                self.assertIn("monto", ctx.exception.message_dict)

    def test_una_reserva_pendiente_no_puede_tener_pagos(self):
        pendiente = self.reserva(horas=24, habitacion=crear_habitacion(numero=4))
        with self.assertRaises(ValidationError) as ctx:
            self.armar(reserva=pendiente).full_clean()
        self.assertIn("reserva", ctx.exception.message_dict)

    def test_medio_inventado_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(medio="trueque").full_clean()
        self.assertIn("medio", ctx.exception.message_dict)


class RegistrarPagoTest(Escenario):
    """D-80: cobros parciales y totales, y todos los motivos para rechazarlos."""

    def test_pago_parcial_deja_saldo_y_confirma(self):
        reserva = self.reserva()
        pago = servicios.registrar_pago(reserva, Decimal("1000"), Reserva.EFECTIVO)
        reserva.refresh_from_db()
        self.assertEqual(pago.tipo, Pago.COBRO)
        self.assertEqual(reserva.pagado, Decimal("1000"))
        self.assertEqual(reserva.saldo, Decimal("2000"))
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)
        self.assertTrue(reserva.puede_cobrarse)

    def test_pago_total_deja_el_saldo_en_cero(self):
        reserva = self.reserva()
        servicios.registrar_pago(reserva, Decimal("3000"), Reserva.EFECTIVO)
        reserva.refresh_from_db()
        self.assertEqual(reserva.saldo, 0)
        self.assertFalse(reserva.puede_cobrarse)

    def test_pagar_de_mas_es_error_y_no_deja_pago(self):
        reserva = self.reserva()
        with self.assertRaises(ValidationError) as ctx:
            servicios.registrar_pago(reserva, Decimal("3001"), Reserva.EFECTIVO)
        self.assertIn("solo le faltan", " ".join(ctx.exception.messages))
        self.assertEqual(Pago.objects.count(), 0)

    def test_monto_cero_negativo_o_vacio_es_error(self):
        reserva = self.reserva()
        for monto in (Decimal("0"), Decimal("-1"), None):
            with self.subTest(monto=monto):
                with self.assertRaises(ValidationError):
                    servicios.registrar_pago(reserva, monto, Reserva.EFECTIVO)
        self.assertEqual(Pago.objects.count(), 0)

    def test_no_se_puede_pagar_una_cancelada(self):
        reserva = self.reserva()
        servicios.cancelar_reserva(reserva)
        with self.assertRaises(ValidationError) as ctx:
            servicios.registrar_pago(reserva, Decimal("100"), Reserva.EFECTIVO)
        self.assertIn("cancelada", " ".join(ctx.exception.messages))
        self.assertEqual(Pago.objects.count(), 0)

    def test_un_medio_de_pago_que_no_existe_es_error(self):
        reserva = self.reserva(horas=24)
        with self.assertRaises(ValidationError):
            servicios.registrar_pago(reserva, Decimal("100"), "tarjeta")
        self.assertEqual(Pago.objects.count(), 0)

    def test_al_confirmar_queda_la_forma_en_que_pago_de_verdad(self):
        reserva = self.reserva(forma_pago=Reserva.TRANSFERENCIA, horas=24)
        servicios.registrar_pago(reserva, Decimal("500"), Reserva.EFECTIVO)
        reserva.refresh_from_db()
        self.assertEqual(reserva.forma_pago, Reserva.EFECTIVO)

    def test_cualquier_pago_confirma_una_pendiente_y_le_saca_el_plazo(self):
        reserva = self.reserva(horas=24)
        servicios.registrar_pago(reserva, Decimal("500"), Reserva.EFECTIVO)
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)
        self.assertIsNone(reserva.vence_en)
        self.assertEqual(reserva.pagos.count(), 1)

    def test_pagar_una_vencida_cuyo_lugar_sigue_libre_la_confirma(self):
        reserva = self.vencer(self.reserva(horas=2))
        servicios.registrar_pago(reserva, Decimal("500"), Reserva.EFECTIVO)
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)
        self.assertEqual(reserva.pagado, Decimal("500"))

    def test_pagar_una_vencida_cuyo_lugar_ocupo_otra_falla_y_no_deja_pago(self):
        vencida = self.vencer(self.reserva(horas=2))
        otra = crear_huesped(documento="OT123456", nombre="Otra Persona")
        servicios.crear_reserva(otra, self.habitacion, self.ingreso, self.egreso, 2)
        with self.assertRaises(ValidationError) as ctx:
            servicios.registrar_pago(vencida, Decimal("500"), Reserva.EFECTIVO)
        self.assertIn("ya está reservada", " ".join(ctx.exception.messages))
        vencida.refresh_from_db()
        self.assertEqual(vencida.estado, Reserva.PENDIENTE)
        self.assertEqual(Pago.objects.count(), 0)

    def test_el_comprobante_se_guarda_en_la_carpeta_privada(self):
        pago = servicios.registrar_pago(self.reserva(), Decimal("500"), Reserva.TRANSFERENCIA,
                                        archivo_de("PNG", "pago.png"))
        self.assertTrue(pago.comprobante.name.startswith("comprobantes/"))
        self.assertTrue((self.privado / pago.comprobante.name).is_file())
        self.assertEqual(list(self.media.rglob("*")), [])


class DevolucionTest(Escenario):
    """D-80: devoluciones hasta lo pagado."""

    def setUp(self):
        super().setUp()
        self.reserva_paga = self.reserva()
        servicios.registrar_pago(self.reserva_paga, Decimal("3000"), Reserva.EFECTIVO)

    def test_devolver_una_parte_baja_lo_pagado_y_vuelve_a_haber_saldo(self):
        pago = servicios.registrar_devolucion(self.reserva_paga, Decimal("1000"), Reserva.EFECTIVO)
        reserva = Reserva.objects.get(pk=self.reserva_paga.pk)
        self.assertEqual(pago.tipo, Pago.DEVOLUCION)
        self.assertEqual(reserva.pagado, Decimal("2000"))
        self.assertEqual(reserva.saldo, Decimal("1000"))

    def test_devolver_de_mas_es_error(self):
        with self.assertRaises(ValidationError) as ctx:
            servicios.registrar_devolucion(self.reserva_paga, Decimal("3001"), Reserva.EFECTIVO)
        self.assertIn("no se puede devolver más", " ".join(ctx.exception.messages))
        self.assertEqual(Pago.objects.filter(tipo=Pago.DEVOLUCION).count(), 0)

    def test_no_se_puede_devolver_dos_veces_lo_mismo(self):
        servicios.registrar_devolucion(self.reserva_paga, Decimal("3000"), Reserva.EFECTIVO)
        with self.assertRaises(ValidationError):
            servicios.registrar_devolucion(self.reserva_paga, Decimal("1"), Reserva.EFECTIVO)

    def test_devolver_cero_o_negativo_es_error(self):
        for monto in (Decimal("0"), Decimal("-10"), None):
            with self.subTest(monto=monto):
                with self.assertRaises(ValidationError):
                    servicios.registrar_devolucion(self.reserva_paga, monto, Reserva.EFECTIVO)

    def test_vale_tambien_para_una_cancelada(self):
        servicios.cancelar_reserva(self.reserva_paga)
        servicios.registrar_devolucion(self.reserva_paga, Decimal("3000"), Reserva.EFECTIVO)
        self.assertEqual(Reserva.objects.get(pk=self.reserva_paga.pk).pagado, 0)


class DescuentoTest(Escenario):
    """D-109: el descuento del Dueño baja el total, nunca por debajo de lo que ya se pagó."""

    def test_un_descuento_baja_el_total_y_queda_anotado(self):
        reserva = servicios.hacer_descuento(self.reserva(), Decimal("500"))
        self.assertEqual((reserva.total, reserva.total_lista), (Decimal("2500"), Decimal("3000")))
        self.assertEqual(reserva.descuento, Decimal("500"))
        self.assertEqual(reserva.saldo, Decimal("2500"))

    def test_otro_descuento_reemplaza_al_anterior_y_con_0_se_saca(self):
        reserva = servicios.hacer_descuento(self.reserva(), Decimal("500"))
        reserva = servicios.hacer_descuento(reserva, Decimal("200"))
        self.assertEqual(reserva.total, Decimal("2800"))
        self.assertEqual(servicios.hacer_descuento(reserva, Decimal("0")).total, Decimal("3000"))

    def test_descuentos_que_no_sirven(self):
        reserva = self.reserva()
        for monto in (Decimal("-1"), None, Decimal("3000"), Decimal("5000")):
            with self.subTest(monto=monto):
                with self.assertRaises(ValidationError):
                    servicios.hacer_descuento(reserva, monto)
        reserva.refresh_from_db()
        self.assertEqual(reserva.total, Decimal("3000"))

    def test_el_total_no_puede_quedar_por_debajo_de_lo_pagado(self):
        reserva = self.reserva()
        servicios.registrar_pago(reserva, Decimal("2000"), Reserva.EFECTIVO)
        with self.assertRaises(ValidationError) as ctx:
            servicios.hacer_descuento(reserva, Decimal("1001"))
        self.assertIn("Ya pagó", " ".join(ctx.exception.messages))
        self.assertEqual(servicios.hacer_descuento(reserva, Decimal("1000")).saldo, 0)  # el borde sí

    def test_una_cancelada_no_se_descuenta(self):
        reserva = self.reserva()
        servicios.cancelar_reserva(reserva)
        with self.assertRaises(ValidationError):
            servicios.hacer_descuento(reserva, Decimal("100"))


class DescuentoVistaTest(Escenario):
    """D-109: el descuento lo hace solo quien tiene el permiso (el Dueño)."""

    def setUp(self):
        super().setUp()
        User.objects.create_user("recepcion", password=CLAVE)
        duenio = User.objects.create_user("duenio", password=CLAVE)
        duenio.user_permissions.add(Permission.objects.get(codename="hacer_descuento"))
        self.mia = self.reserva()
        self.url = reverse("reservas:hacer_descuento", args=[self.mia.pk])
        self.plata = reverse("reservas:registrar_pago", args=[self.mia.pk])

    def total(self):
        return Reserva.objects.get(pk=self.mia.pk).total

    def test_recepcion_no_ve_el_formulario_ni_puede_descontar(self):
        self.client.login(username="recepcion", password=CLAVE)
        self.assertIsNone(self.client.get(self.plata).context["form_descuento"])
        self.assertEqual(self.client.post(self.url, {"monto": "500"}).status_code, 403)
        self.assertEqual(self.total(), Decimal("3000"))

    def test_el_duenio_descuenta_y_se_ve_en_la_ficha(self):
        self.client.login(username="duenio", password=CLAVE)
        self.assertIsNotNone(self.client.get(self.plata).context["form_descuento"])
        respuesta = self.client.post(self.url, {"monto": "500"}, follow=True)
        self.assertEqual(self.total(), Decimal("2500"))
        self.assertContains(respuesta, "Tiene un descuento de $ 500")

    def test_un_monto_invalido_o_de_mas_avisa_y_no_cambia_nada(self):
        self.client.login(username="duenio", password=CLAVE)
        for monto in ("", "-5", "abc", "3000"):
            with self.subTest(monto=monto):
                self.assertRedirects(self.client.post(self.url, {"monto": monto}), self.plata)
        self.assertEqual(self.total(), Decimal("3000"))


class RecuperarReservaTest(Escenario):
    """D-78: una vencida se recupera si el lugar sigue libre."""

    def test_recuperar_una_vencida_da_un_plazo_nuevo(self):
        reserva = self.vencer(self.reserva(horas=2))
        servicios.recuperar_reserva(reserva, 24)
        reserva.refresh_from_db()
        self.assertFalse(reserva.vencida)
        self.assertTrue(reserva.guarda_lugar)
        self.assertGreater(reserva.vence_en, timezone.now() + timedelta(hours=23))

    def test_una_reserva_que_no_vencio_no_se_recupera(self):
        reserva = self.reserva(horas=24)
        with self.assertRaises(ValidationError) as ctx:
            servicios.recuperar_reserva(reserva, 24)
        self.assertIn("vencieron", " ".join(ctx.exception.messages))

    def test_un_plazo_que_no_es_2_ni_24_es_error(self):
        reserva = self.vencer(self.reserva(horas=2))
        with self.assertRaises(ValidationError):
            servicios.recuperar_reserva(reserva, 5)

    def test_si_otra_reserva_ocupo_el_lugar_no_se_recupera(self):
        vencida = self.vencer(self.reserva(horas=2))
        otra = crear_huesped(documento="OT123456", nombre="Otra Persona")
        servicios.crear_reserva(otra, self.habitacion, self.ingreso, self.egreso, 2)
        with self.assertRaises(ValidationError):
            servicios.recuperar_reserva(vencida, 24)
        vencida.refresh_from_db()
        self.assertTrue(vencida.vencida)

    def test_si_ya_paso_el_ingreso_no_se_recupera(self):
        reserva = self.pendiente_directa(self.habitacion, self.hoy - timedelta(days=1), self.hoy + timedelta(days=2),
                                         vence_en=timezone.now() - timedelta(hours=1))
        with self.assertRaises(ValidationError) as ctx:
            servicios.recuperar_reserva(reserva, 24)
        self.assertIn("fecha de ingreso", " ".join(ctx.exception.messages))


class ReservarDesdeFormularioTest(Escenario):
    """D-83: el alta del paso 3 es todo o nada (huésped, reserva y pago en una transacción)."""

    def datos(self, **cambios):
        datos = {"huesped": None, "nombre": "Marco Rossi", "telefono": "+5492944123456",
                 "tiene_alergias": False, "alergias": "", "forma_pago": Reserva.TRANSFERENCIA,
                 "pago": "ahora", "monto": None, "comprobante": None}
        datos.update(cambios)
        return datos

    def reservar(self, **cambios):
        return servicios.reservar_desde_formulario(
            self.datos(**cambios), self.habitacion, self.ingreso, self.egreso, 2)

    def test_ya_pago_confirma_y_cobra_todo(self):
        reserva = self.reservar()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)
        self.assertEqual(reserva.pagado, Decimal("3000"))
        self.assertEqual(reserva.saldo, 0)
        self.assertEqual(reserva.pagos.get().medio, Reserva.TRANSFERENCIA)

    def test_guardar_el_lugar_deja_la_reserva_pendiente_sin_pagos(self):
        reserva = self.reservar(pago="2")
        self.assertEqual(reserva.estado, Reserva.PENDIENTE)
        self.assertEqual(reserva.pagos.count(), 0)

    def test_crea_el_huesped_nuevo_y_lo_reutiliza_la_segunda_vez(self):
        self.reservar()
        self.assertEqual(Huesped.objects.filter(nombre="Marco Rossi").count(), 1)
        servicios.reservar_desde_formulario(
            self.datos(), crear_habitacion(numero=4), self.ingreso, self.egreso, 2)
        self.assertEqual(Huesped.objects.filter(nombre="Marco Rossi").count(), 1)

    def test_si_falla_el_pago_no_queda_huesped_ni_reserva_ni_pago(self):
        with self.assertRaises(ValidationError):
            self.reservar(monto=Decimal("999999"))
        self.assertFalse(Huesped.objects.filter(nombre="Marco Rossi").exists())
        self.assertEqual(Reserva.objects.count(), 0)
        self.assertEqual(Pago.objects.count(), 0)

    def test_si_la_habitacion_se_ocupo_no_queda_el_huesped_nuevo(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)
        with self.assertRaises(ValidationError):
            self.reservar()
        self.assertFalse(Huesped.objects.filter(nombre="Marco Rossi").exists())
        self.assertEqual(Reserva.objects.count(), 1)


class ValidarComprobanteTest(TestCase):
    """D-81: el comprobante es una foto o un PDF de verdad, de hasta 5 MB."""

    def test_cada_extension_valida_con_su_contenido_real_pasa(self):
        casos = [("pago.jpg", archivo_de("JPEG", "pago.jpg")), ("pago.jpeg", archivo_de("JPEG", "pago.jpeg")),
                 ("pago.png", archivo_de("PNG", "pago.png")), ("pago.webp", archivo_de("WEBP", "pago.webp")),
                 ("pago.pdf", pdf_de("pago.pdf"))]
        for nombre, archivo in casos:
            with self.subTest(nombre=nombre):
                validar_comprobante(archivo)

    def test_un_ejecutable_es_invalido(self):
        with self.assertRaises(ValidationError):
            validar_comprobante(SimpleUploadedFile("virus.exe", b"MZ\x90\x00"))

    def test_un_html_renombrado_a_jpg_es_invalido(self):
        falso = SimpleUploadedFile("pago.jpg", b"<html><script>alert(1)</script></html>")
        with self.assertRaises(ValidationError) as ctx:
            validar_comprobante(falso)
        self.assertIn("no es una foto ni un PDF válido", " ".join(ctx.exception.messages))

    def test_una_imagen_cortada_a_la_mitad_es_invalida(self):
        completa = archivo_de("PNG", "pago.png").read()
        with self.assertRaises(ValidationError):
            validar_comprobante(SimpleUploadedFile("pago.png", completa[: len(completa) // 2]))

    def test_si_la_extension_no_coincide_con_el_contenido_es_invalido(self):
        casos = [archivo_de("PNG", "pago.jpg"), archivo_de("JPEG", "pago.png"),
                 archivo_de("PNG", "pago.pdf"), pdf_de("pago.png")]
        for archivo in casos:
            with self.subTest(nombre=archivo.name):
                with self.assertRaises(ValidationError):
                    validar_comprobante(archivo)

    def test_un_pdf_de_mas_de_5_mb_es_invalido(self):
        grande = pdf_de("pago.pdf", relleno=5 * 1024 * 1024)
        with self.assertRaises(ValidationError) as ctx:
            validar_comprobante(grande)
        self.assertIn("5 MB", " ".join(ctx.exception.messages))


class VerComprobanteTest(Escenario):
    """D-81: el comprobante lo entrega una vista con login y permiso, y vive fuera de media."""

    def setUp(self):
        super().setUp()
        self.reserva_paga = self.reserva(forma_pago=Reserva.TRANSFERENCIA)
        self.pago = servicios.registrar_pago(
            self.reserva_paga, Decimal("1000"), Reserva.TRANSFERENCIA, archivo_de("PNG", "pago-de-marco.png"))
        self.url = reverse("reservas:ver_comprobante", args=[self.pago.pk])

    def entrar_como(self, nombre, grupo=None):
        usuario = User.objects.create_user(nombre, password=CLAVE)
        if grupo:
            usuario.groups.add(Group.objects.get(name=grupo))
        self.client.login(username=nombre, password=CLAVE)
        return usuario

    def test_el_archivo_queda_en_privado_con_nombre_al_azar_y_no_en_media(self):
        self.assertTrue(self.pago.comprobante.name.startswith("comprobantes/"))
        self.assertTrue((self.privado / self.pago.comprobante.name).is_file())
        self.assertNotIn("pago-de-marco", self.pago.comprobante.name)
        self.assertEqual(list(self.media.rglob("*")), [])

    def test_el_comprobante_no_tiene_direccion_publica(self):
        with self.assertRaises(ValueError):
            self.pago.comprobante.url

    def test_anonimo_es_redirigido_al_login(self):
        self.assertRedirects(self.client.get(self.url), f"{reverse('login')}?next={self.url}",
                             fetch_redirect_response=False)

    def test_usuario_con_login_pero_sin_permiso_recibe_403(self):
        self.entrar_como("suelto")
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_recepcion_lo_ve(self):
        self.entrar_como("recepcion", "Recepción")
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Content-Type"], "image/png")
        self.assertEqual(respuesta["X-Content-Type-Options"], "nosniff")
        self.assertEqual(respuesta["Cache-Control"], "private")
        self.assertEqual(respuesta["Content-Disposition"], "inline")
        self.assertTrue(b"".join(respuesta.streaming_content).startswith(b"\x89PNG"))

    def test_pago_sin_comprobante_da_404(self):
        sin = servicios.registrar_pago(self.reserva_paga, Decimal("100"), Reserva.EFECTIVO)
        self.entrar_como("recepcion", "Recepción")
        self.assertEqual(self.client.get(reverse("reservas:ver_comprobante", args=[sin.pk])).status_code, 404)


class PanelDeHabitacionesTest(Escenario):
    """D-70: estado de cada habitación a una hora dada (se pasa `ahora`, nunca se espera al reloj)."""

    def ahora(self, hora, minuto=0, dia=None):
        return en_el_dia(dia or self.hoy, hora, minuto)

    def fila(self, habitacion, ahora):
        return next(f for f in servicios.estado_de_habitaciones(ahora) if f["habitacion"] == habitacion)

    def estado(self, habitacion, ahora):
        return self.fila(habitacion, ahora)["estado"]

    def test_sin_reservas_esta_disponible_sin_detalle(self):
        fila = self.fila(self.habitacion, self.ahora(12))
        self.assertEqual((fila["estado"], fila["detalle"], fila["reserva"]), ("disponible", "", None))

    def test_el_dia_de_ingreso_a_las_1400_ya_esta_ocupada(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.hoy, self.hoy + timedelta(days=2))
        fila = self.fila(self.habitacion, self.ahora(14, 0))
        self.assertEqual(fila["estado"], "ocupada")
        self.assertEqual(fila["detalle"], f"Se va el {self.hoy + timedelta(days=2):%d/%m}")

    def test_el_dia_de_salida_a_las_1000_pasa_a_limpieza(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=2), self.hoy)
        fila = self.fila(self.habitacion, self.ahora(10, 0))
        self.assertEqual(fila["estado"], "limpieza")
        self.assertEqual(fila["detalle"], "Se fue hoy")

    def test_el_dia_de_salida_a_las_1400_vuelve_a_estar_disponible(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=2), self.hoy)
        self.assertEqual(self.estado(self.habitacion, self.ahora(14, 0)), "disponible")

    def test_la_marca_para_limpiar_pone_en_limpieza(self):
        self.habitacion.marcar_sucia()
        fila = self.fila(self.habitacion, self.ahora(15))
        self.assertEqual((fila["estado"], fila["detalle"]), ("limpieza", "Para limpiar"))

    def test_mantenimiento_es_no_disponible_con_la_fecha(self):
        hasta = self.hoy + timedelta(days=3)
        self.habitacion.marcar_mantenimiento(hasta)
        fila = self.fila(self.habitacion, self.ahora(15))
        self.assertEqual((fila["estado"], fila["palabra"]), ("no_disponible", "No disponible"))
        self.assertEqual(fila["detalle"], f"Hasta el {hasta:%d/%m}")

    def test_precedencia_mantenimiento_gana_a_ocupada(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=1), self.hoy + timedelta(days=2))
        self.habitacion.marcar_mantenimiento(self.hoy + timedelta(days=1))
        fila = self.fila(self.habitacion, self.ahora(15))
        self.assertEqual((fila["estado"], fila["reserva"]), ("no_disponible", None))

    def test_precedencia_ocupada_gana_a_para_limpiar(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=1), self.hoy + timedelta(days=2))
        self.habitacion.marcar_sucia()
        self.assertEqual(self.estado(Habitacion.objects.get(pk=self.habitacion.pk), self.ahora(15)), "ocupada")

    def test_para_limpiar_gana_a_ocupada_si_el_huesped_llega_hoy_y_todavia_no_llego(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.hoy, self.hoy + timedelta(days=2))
        self.habitacion.marcar_sucia()
        fila = self.fila(Habitacion.objects.get(pk=self.habitacion.pk), self.ahora(16))
        self.assertEqual((fila["estado"], fila["reserva"]), ("limpieza", reserva))
        self.assertIn("Llega hoy", fila["detalle"])

    def test_con_la_llegada_registrada_figura_ocupada_aunque_este_marcada_para_limpiar(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.hoy, self.hoy + timedelta(days=2))
        Reserva.objects.filter(pk=reserva.pk).update(llegada=self.ahora(15))
        self.habitacion.marcar_sucia()
        self.assertEqual(self.estado(Habitacion.objects.get(pk=self.habitacion.pk), self.ahora(16)), "ocupada")

    def test_una_pendiente_vigente_deja_la_habitacion_disponible_y_avisa_hasta_cuando_se_guarda(self):
        ahora = self.ahora(12)
        pendiente = self.pendiente_directa(self.habitacion, self.hoy, self.hoy + timedelta(days=2),
                                           vence_en=ahora + timedelta(hours=2))
        fila = self.fila(self.habitacion, ahora)
        self.assertEqual(fila["estado"], "disponible")
        self.assertEqual(fila["detalle"], "Guardada hasta las 14:00")
        self.assertEqual(fila["reserva"], pendiente)

    def test_no_hace_una_consulta_por_habitacion(self):
        for numero in range(10, 22):
            habitacion = crear_habitacion(numero=numero)
            crear_reserva_directa(self.huesped, habitacion, self.hoy - timedelta(days=1), self.hoy + timedelta(days=2))
        with CaptureQueriesContext(connection) as consultas:
            filas = servicios.estado_de_habitaciones(self.ahora(15))
        self.assertEqual(len(filas), 13)
        self.assertLessEqual(len(consultas), 3)


class ResumenDeHoyTest(Escenario):
    """D-61: lo que alimenta el panel Hoy."""

    def test_por_vencer_trae_las_pendientes_vigentes_la_mas_urgente_primero(self):
        otra = crear_habitacion(numero=4)
        lejos = self.pendiente_directa(self.habitacion, self.ingreso, self.egreso, timezone.now() + timedelta(hours=5))
        cerca = self.pendiente_directa(otra, self.ingreso, self.egreso, timezone.now() + timedelta(hours=1))
        self.pendiente_directa(crear_habitacion(numero=5), self.ingreso, self.egreso, timezone.now() - timedelta(hours=1))
        self.assertEqual(list(servicios.resumen_de_hoy()["por_vencer"]), [cerca, lejos])

    def test_vencidas_trae_las_de_los_ultimos_2_dias_con_ingreso_hoy_o_futuro(self):
        reciente = self.pendiente_directa(self.habitacion, self.ingreso, self.egreso, timezone.now() - timedelta(hours=1))
        de_hoy = self.pendiente_directa(crear_habitacion(numero=4), self.hoy, self.hoy + timedelta(days=2),
                                        timezone.now() - timedelta(hours=3))
        self.pendiente_directa(crear_habitacion(numero=5), self.ingreso, self.egreso, timezone.now() - timedelta(days=3))
        self.pendiente_directa(crear_habitacion(numero=6), self.hoy - timedelta(days=1), self.hoy + timedelta(days=1),
                               timezone.now() - timedelta(hours=1))
        self.pendiente_directa(crear_habitacion(numero=7), self.ingreso, self.egreso, timezone.now() + timedelta(hours=1))
        self.assertEqual(list(servicios.resumen_de_hoy()["vencidas"]), [reciente, de_hoy])


class MarcarMantenimientoTest(Escenario):
    """D-70: marcar mantenimiento avisa de las reservas afectadas pero no las cancela."""

    def test_devuelve_las_reservas_que_caen_en_esas_noches_y_no_las_cancela(self):
        afectada = crear_reserva_directa(self.huesped, self.habitacion, self.hoy + timedelta(days=1), self.hoy + timedelta(days=3))
        quedan = servicios.marcar_mantenimiento(self.habitacion, self.hoy + timedelta(days=2))
        self.assertEqual(quedan, [afectada])
        afectada.refresh_from_db()
        self.assertEqual(afectada.estado, Reserva.CONFIRMADA)
        self.habitacion.refresh_from_db()
        self.assertEqual(self.habitacion.excepcion, Habitacion.MANTENIMIENTO)

    def test_una_reserva_que_empieza_el_ultimo_dia_si_se_ve_afectada(self):
        afectada = crear_reserva_directa(self.huesped, self.habitacion, self.hoy + timedelta(days=2), self.hoy + timedelta(days=4))
        self.assertEqual(servicios.marcar_mantenimiento(self.habitacion, self.hoy + timedelta(days=2)), [afectada])

    def test_una_fecha_pasada_es_error_y_no_marca(self):
        with self.assertRaises(ValidationError):
            servicios.marcar_mantenimiento(self.habitacion, self.hoy - timedelta(days=1))
        self.habitacion.refresh_from_db()
        self.assertEqual(self.habitacion.excepcion, "")


class PanelVistaTest(Escenario):
    """D-70: el panel Hoy muestra las cuatro marcas y la vista de marcar."""

    def setUp(self):
        super().setUp()
        User.objects.create_user("recepcion", password=CLAVE)
        self.client.login(username="recepcion", password=CLAVE)

    def test_el_panel_muestra_las_cuatro_marcas(self):
        mantenimiento = crear_habitacion(numero=10)
        mantenimiento.marcar_mantenimiento(self.hoy + timedelta(days=1))
        sucia = crear_habitacion(numero=11)
        sucia.marcar_sucia()
        ocupada = crear_habitacion(numero=12)
        crear_reserva_directa(self.huesped, ocupada, self.hoy - timedelta(days=1), self.hoy + timedelta(days=2))
        respuesta = self.client.get(reverse("reservas:panel"))
        self.assertEqual(respuesta.context["conteo"],
                         {"disponible": 1, "ocupada": 1, "limpieza": 1, "no_disponible": 1})
        for estado in ("disponible", "ocupada", "limpieza", "no_disponible"):
            with self.subTest(estado=estado):
                self.assertContains(respuesta, f"cp-hab-estado--{estado}")

    def test_el_panel_trae_las_pendientes_y_vencidas(self):
        pendiente = self.pendiente_directa(self.habitacion, self.ingreso, self.egreso, timezone.now() + timedelta(hours=3))
        respuesta = self.client.get(reverse("reservas:panel"))
        self.assertEqual(list(respuesta.context["por_vencer"]), [pendiente])
        self.assertIn("vencidas", respuesta.context)


class MarcarHabitacionVistaTest(Escenario):
    """D-70 y D-111: marcar una habitación, siempre con una pregunta antes de guardar."""

    def setUp(self):
        super().setUp()
        User.objects.create_user("recepcion", password=CLAVE)
        self.client.login(username="recepcion", password=CLAVE)
        self.url = reverse("reservas:marcar_habitacion", args=[self.habitacion.pk])

    def mensajes(self, respuesta):
        return [str(m) for m in respuesta.context["messages"]]

    def test_anonimo_es_redirigido_al_login(self):
        self.client.logout()
        self.assertRedirects(self.client.get(self.url), f"{reverse('login')}?next={self.url}",
                             fetch_redirect_response=False)

    def test_primero_pregunta_y_no_cambia_nada(self):
        respuesta = self.client.post(self.url, {"marca": Habitacion.SUCIA})
        self.assertTemplateUsed(respuesta, "reservas/confirmar_marca.html")
        self.assertContains(respuesta, "¿Seguro que querés cambiarla?")
        self.assertIsNone(respuesta.context["aviso"])
        self.habitacion.refresh_from_db()
        self.assertEqual(self.habitacion.excepcion, "")

    def test_si_hay_alguien_alojado_avisa_que_se_supone_ocupada(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=1),
                                        self.hoy + timedelta(days=2))
        respuesta = self.client.post(self.url, {"marca": ""})
        self.assertEqual(respuesta.context["aviso"], {"ocupada": True, "reserva": reserva})
        self.assertContains(respuesta, "se supone que está ocupada")
        self.assertContains(respuesta, self.huesped.nombre)
        # Si igual se confirma, se guarda
        self.assertRedirects(self.client.post(self.url, {"marca": "", "confirmado": "si"}), reverse("reservas:panel"))

    def test_marcar_para_limpiar_y_volver_al_panel(self):
        respuesta = self.client.post(self.url, {"marca": Habitacion.SUCIA, "confirmado": "si"})
        self.assertRedirects(respuesta, reverse("reservas:panel"))
        self.habitacion.refresh_from_db()
        self.assertEqual(self.habitacion.excepcion, Habitacion.SUCIA)

    def test_marcar_mantenimiento_con_fecha(self):
        hasta = self.hoy + timedelta(days=4)
        self.client.post(self.url, {"marca": Habitacion.MANTENIMIENTO, "hasta": hasta.isoformat(), "confirmado": "si"})
        self.habitacion.refresh_from_db()
        self.assertTrue(self.habitacion.en_mantenimiento)
        self.assertEqual(self.habitacion.excepcion_hasta, hasta)

    def test_mantenimiento_sin_fecha_no_llega_a_la_pregunta(self):
        respuesta = self.client.post(self.url, {"marca": Habitacion.MANTENIMIENTO})
        self.assertIn("hasta", respuesta.context["form"].errors)
        self.assertTemplateUsed(respuesta, "reservas/marcar_habitacion.html")

    def test_mantenimiento_con_una_reserva_en_esas_noches_avisa_y_no_la_cancela(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.hoy + timedelta(days=1), self.hoy + timedelta(days=3))
        datos = {"marca": Habitacion.MANTENIMIENTO, "hasta": (self.hoy + timedelta(days=2)).isoformat()}
        self.assertEqual(self.client.post(self.url, datos).context["afectadas"], [reserva])
        respuesta = self.client.post(self.url, {**datos, "confirmado": "si"}, follow=True)
        self.assertTrue(any(self.huesped.nombre in m and f"#{reserva.pk}" in m for m in self.mensajes(respuesta)))
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)


class AvisoAlMarcarTest(Escenario):
    """D-111: cuándo se supone que hay alguien en la habitación."""

    def aviso(self, hora=12):
        ahora = timezone.make_aware(datetime.combine(self.hoy, time(hora)))
        return servicios.aviso_al_marcar(self.habitacion, ahora)

    def estadia(self, desde, hasta, **marcas):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.hoy + timedelta(days=desde),
                                        self.hoy + timedelta(days=hasta))
        if marcas:
            Reserva.objects.filter(pk=reserva.pk).update(**marcas)
        return reserva

    def test_vacia_no_avisa(self):
        self.estadia(3, 5)  # todavía falta
        self.assertIsNone(self.aviso())

    def test_en_medio_de_la_estadia_esta_ocupada(self):
        reserva = self.estadia(-1, 2)
        self.assertEqual(self.aviso(), {"ocupada": True, "reserva": reserva})

    def test_el_dia_de_salida_hasta_las_10_esta_ocupada(self):
        self.estadia(-2, 0)
        self.assertTrue(self.aviso(hora=9)["ocupada"])
        self.assertIsNone(self.aviso(hora=10))

    def test_si_llego_y_no_se_registro_la_salida_sigue_ocupada_despues_de_las_10(self):
        self.estadia(-2, 0, llegada=timezone.now() - timedelta(days=2))
        self.assertTrue(self.aviso(hora=13)["ocupada"])

    def test_con_la_salida_registrada_no_avisa(self):
        self.estadia(-2, 1, llegada=timezone.now() - timedelta(days=2), salida=timezone.now())
        self.assertIsNone(self.aviso())

    def test_quien_llega_hoy_se_avisa_sin_decir_que_esta_ocupada(self):
        reserva = self.estadia(0, 2)
        self.assertEqual(self.aviso(), {"ocupada": False, "reserva": reserva})

    def test_si_uno_sigue_adentro_y_otro_llega_gana_el_que_esta(self):
        adentro = self.estadia(-2, 0, llegada=timezone.now() - timedelta(days=2))
        self.estadia(0, 2)
        self.assertEqual(self.aviso(hora=13)["reserva"], adentro)


class HojaDelDiaTest(Escenario):
    """D-112: las hojas para imprimir."""

    def setUp(self):
        super().setUp()
        User.objects.create_user("recepcion", password=CLAVE)
        self.client.login(username="recepcion", password=CLAVE)
        self.url = reverse("reservas:hoja_del_dia")
        self.otra = crear_habitacion(numero=4)
        self.se_va = crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=2), self.hoy)
        self.llega = crear_reserva_directa(self.huesped, self.habitacion, self.hoy, self.hoy + timedelta(days=1), personas=3)
        self.sigue = crear_reserva_directa(self.huesped, self.otra, self.hoy - timedelta(days=1),
                                           self.hoy + timedelta(days=2), personas=2)
        crear_reserva_directa(self.huesped, self.otra, self.hoy + timedelta(days=5), self.hoy + timedelta(days=6),
                              estado=Reserva.CANCELADA)

    def test_la_de_hoy_trae_llegadas_salidas_y_quien_duerme(self):
        hoja = servicios.hoja_del_dia(self.hoy)
        self.assertEqual((hoja["llegan"], hoja["se_van"]), ([self.llega], [self.se_va]))
        self.assertEqual(hoja["duermen"], [self.llega, self.sigue])
        self.assertEqual(hoja["personas"], 5)

    def test_la_limpieza_pone_primero_la_que_recibe_gente(self):
        chica = crear_habitacion(numero=1)
        chica.marcar_sucia()
        limpieza = servicios.hoja_del_dia(self.hoy)["limpieza"]
        self.assertEqual([(f["habitacion"].numero, f["motivo"]) for f in limpieza],
                         [(3, "Se van"), (1, "Marcada para limpiar")])
        self.assertEqual(limpieza[0]["llega"], self.llega)

    def test_la_de_manana_no_usa_las_marcas_de_hoy(self):
        self.otra.marcar_sucia()
        hoja = servicios.hoja_del_dia(self.hoy + timedelta(days=1))
        self.assertEqual(hoja["se_van"], [self.llega])
        self.assertEqual([f["habitacion"] for f in hoja["limpieza"]], [self.habitacion])

    def test_las_alergias_salen_para_el_desayuno(self):
        self.assertEqual(servicios.hoja_del_dia(self.hoy)["alergias"], [])
        self.huesped.tiene_alergias, self.huesped.alergias = True, "Celiaquía"
        self.huesped.save()
        self.assertEqual(len(servicios.hoja_del_dia(self.hoy)["alergias"]), 2)

    def test_se_puede_elegir_el_dia_y_una_sola_hoja(self):
        respuesta = self.client.get(self.url, {"dia": "manana", "hoja": "limpieza"})
        self.assertEqual(respuesta.context["dia"], self.hoy + timedelta(days=1))
        self.assertContains(respuesta, "Habitaciones para limpiar")
        self.assertNotContains(respuesta, "Llegan (")
        self.assertEqual(self.client.get(self.url, {"hoja": "inventada"}).context["hoja"], "todo")

    def test_las_hojas_piden_login(self):
        self.client.logout()
        for url in (self.url, reverse("reservas:ficha_para_firmar", args=[self.llega.pk])):
            self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}", fetch_redirect_response=False)

    def test_la_ficha_para_firmar_trae_los_datos_y_la_plata(self):
        respuesta = self.client.get(reverse("reservas:ficha_para_firmar", args=[self.llega.pk]))
        self.assertContains(respuesta, self.huesped.nombre)
        self.assertContains(respuesta, "Firma del huésped")
        self.assertContains(respuesta, "Falta pagar")

    def test_una_cancelada_no_tiene_ficha(self):
        servicios.cancelar_reserva(self.llega)
        respuesta = self.client.get(reverse("reservas:ficha_para_firmar", args=[self.llega.pk]))
        self.assertRedirects(respuesta, reverse("reservas:detalle_reserva", args=[self.llega.pk]))


class RecordatorioDeLlegadaTest(Escenario):
    """D-112: en "Hoy", a quien llega mañana se le puede mandar un recordatorio."""

    def panel(self, en_dias):
        User.objects.create_user("recepcion", password=CLAVE)
        self.client.login(username="recepcion", password=CLAVE)
        crear_reserva_directa(self.huesped, self.habitacion, self.hoy + timedelta(days=en_dias),
                              self.hoy + timedelta(days=en_dias + 2))
        return self.client.get(reverse("reservas:panel"))

    def setUp(self):
        super().setUp()
        self.huesped.telefono = "+5492944123456"
        self.huesped.save()

    def test_a_quien_llega_manana_se_le_puede_recordar(self):
        respuesta = self.panel(1)
        self.assertContains(respuesta, "Recordarle")
        self.assertContains(respuesta, "https://wa.me/5492944123456?text=Hola%20")

    def test_a_quien_llega_pasado_manana_todavia_no(self):
        self.assertNotContains(self.panel(2), "Recordarle")


class HuespedConocidoTest(Escenario):
    """D-110: en "Nueva reserva" se pregunta si es la primera vez; si ya vino, se lo busca escribiendo."""

    def setUp(self):
        super().setUp()
        User.objects.create_user("recepcion", password=CLAVE)
        self.client.login(username="recepcion", password=CLAVE)
        self.ana = crear_huesped(documento="AN111111", nombre="Ana Pérez", telefono="+5492944111111")
        self.url = reverse("reservas:crear_reserva") + "?" + urlencode({
            "ingreso": self.ingreso.isoformat(), "egreso": self.egreso.isoformat(), "personas": 2,
            "habitacion": self.habitacion.pk})

    def enviar(self, **datos):
        return self.client.post(self.url, {"forma_pago": Reserva.EFECTIVO, "pago": "24", **datos})

    def test_si_no_se_contesta_la_pregunta_no_se_guarda(self):
        respuesta = self.enviar(nombre="Marco Rossi", telefono="2944123456")
        self.assertIn("primera_vez", respuesta.context["form"].errors)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_la_opcion_elegida_de_la_lista_encuentra_al_huesped(self):
        self.enviar(primera_vez="no", buscar=self.ana.para_elegir)
        self.assertEqual(Reserva.objects.get().huesped, self.ana)

    def test_el_nombre_completo_alcanza_aunque_falten_los_acentos(self):
        self.enviar(primera_vez="no", buscar="ana perez")
        self.assertEqual(Reserva.objects.get().huesped, self.ana)

    def test_con_una_parte_del_nombre_se_pregunta_quien_es(self):
        respuesta = self.enviar(primera_vez="no", buscar="ana")
        self.assertEqual(respuesta.context["form"].coincidencias, [self.ana])
        self.assertEqual(Reserva.objects.count(), 0)  # ante la duda no adivina
        self.enviar(primera_vez="no", buscar="ana", huesped=self.ana.pk)
        self.assertEqual(Reserva.objects.get().huesped, self.ana)

    def test_dos_personas_con_el_mismo_nombre_se_eligen(self):
        otra = crear_huesped(documento="AN222222", nombre="Ana Pérez", telefono="+5492944222222")
        respuesta = self.enviar(primera_vez="no", buscar="Ana Pérez")
        self.assertCountEqual(respuesta.context["form"].coincidencias, [self.ana, otra])

    def test_si_no_hay_nadie_asi_o_no_se_escribio_nada_avisa(self):
        for texto in ("Zzz", ""):
            with self.subTest(texto=texto):
                self.assertIn("buscar", self.enviar(primera_vez="no", buscar=texto).context["form"].errors)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_si_hay_demasiados_pide_el_apellido(self):
        for numero in range(9):
            crear_huesped(documento=f"LU00000{numero}", nombre=f"Lucas Apellido{numero}", telefono="")
        errores = self.enviar(primera_vez="no", buscar="lucas").context["form"].errors["buscar"]
        self.assertIn("apellido", errores[0])

    def test_un_huesped_elegido_que_no_coincide_con_lo_escrito_no_sirve(self):
        self.enviar(primera_vez="no", buscar="Zzz", huesped=self.ana.pk)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_desde_la_ficha_del_huesped_ya_viene_elegido(self):
        form = self.client.get(self.url + f"&huesped={self.ana.pk}").context["form"]
        self.assertEqual((form["primera_vez"].value(), form["buscar"].value()), ("no", self.ana.para_elegir))

    def test_primera_vez_sin_nombre_ni_telefono_marca_los_campos(self):
        errores = self.enviar(primera_vez="si").context["form"].errors
        self.assertIn("nombre", errores)
        self.assertIn("telefono", errores)


class VistasDePagosTest(Escenario):
    """D-79 a D-81: pagos, devoluciones y recuperar, desde la ficha."""

    def setUp(self):
        super().setUp()
        User.objects.create_user("recepcion", password=CLAVE)
        self.client.login(username="recepcion", password=CLAVE)
        self.reserva_a_cobrar = self.reserva()  # total 3.000
        self.detalle = reverse("reservas:detalle_reserva", args=[self.reserva_a_cobrar.pk])

    def url(self, nombre, reserva=None):
        return reverse(f"reservas:{nombre}", args=[(reserva or self.reserva_a_cobrar).pk])

    def mensajes(self, respuesta):
        return [str(m).replace(" ", " ") for m in respuesta.context["messages"]]

    def recargar(self):
        return Reserva.objects.get(pk=self.reserva_a_cobrar.pk)

    # ---- acceso

    def test_anonimo_es_redirigido_al_login_en_cada_vista_nueva(self):
        self.client.logout()
        urls = [self.url("registrar_pago"), self.url("registrar_devolucion"), self.url("hacer_descuento"),
                self.url("recuperar_reserva"),
                reverse("reservas:marcar_habitacion", args=[self.habitacion.pk]),
                reverse("reservas:ver_comprobante", args=[1]), reverse("reservas:panel"),
                reverse("habitaciones:listar_temporadas")]
        for url in urls:
            with self.subTest(url=url):
                self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}",
                                     fetch_redirect_response=False)

    # ---- registrar pago

    def test_registrar_pago_por_get_muestra_el_formulario_con_el_saldo(self):
        respuesta = self.client.get(self.url("registrar_pago"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, f"{self.huesped.nombre} · Hab. {self.habitacion.numero}")
        self.assertEqual(respuesta.context["form"].fields["monto"].initial, 3000)

    def test_registrar_un_pago_parcial_vuelve_a_la_ficha(self):
        respuesta = self.client.post(self.url("registrar_pago"), {"monto": "1000", "medio": Reserva.EFECTIVO})
        self.assertRedirects(respuesta, self.detalle)
        self.assertEqual(self.recargar().pagado, Decimal("1000"))

    def test_registrar_sin_monto_marca_el_campo(self):
        respuesta = self.client.post(self.url("registrar_pago"), {"medio": Reserva.EFECTIVO})
        self.assertIn("monto", respuesta.context["form"].errors)
        self.assertEqual(Pago.objects.count(), 0)

    def test_registrar_con_comprobante_lo_guarda_en_privado(self):
        self.client.post(self.url("registrar_pago"), {
            "monto": "1000", "medio": Reserva.TRANSFERENCIA, "verificado": "on",
            "comprobante": archivo_de("PNG", "pago.png")})
        pago = Pago.objects.get()
        self.assertTrue((self.privado / pago.comprobante.name).is_file())

    def test_solo_se_ofrece_efectivo_o_transferencia_y_una_tarjeta_no_se_acepta(self):
        respuesta = self.client.get(self.url("registrar_pago"))
        medios = [valor for valor, _ in respuesta.context["form"].fields["medio"].choices]
        self.assertEqual(medios, [Reserva.EFECTIVO, Reserva.TRANSFERENCIA])
        enviado = self.client.post(self.url("registrar_pago"), {"monto": "100", "medio": "otro"})
        self.assertIn("medio", enviado.context["form"].errors)
        self.assertEqual(Pago.objects.count(), 0)

    def test_una_reserva_ya_paga_no_ofrece_cobrar(self):
        servicios.registrar_pago(self.reserva_a_cobrar, Decimal("3000"), Reserva.EFECTIVO)
        self.assertIsNone(self.client.get(self.url("registrar_pago")).context["form"])

    # ---- devolución

    def test_devolver_una_parte(self):
        servicios.registrar_pago(self.reserva_a_cobrar, Decimal("2000"), Reserva.EFECTIVO)
        respuesta = self.client.post(self.url("registrar_devolucion"), {"monto": "500", "medio": Reserva.EFECTIVO})
        self.assertRedirects(respuesta, self.detalle)
        self.assertEqual(self.recargar().pagado, Decimal("1500"))

    def test_devolver_de_mas_muestra_el_error(self):
        servicios.registrar_pago(self.reserva_a_cobrar, Decimal("2000"), Reserva.EFECTIVO)
        respuesta = self.client.post(self.url("registrar_devolucion"), {"monto": "2500", "medio": Reserva.EFECTIVO},
                                     follow=True)
        self.assertTrue(any("no se puede devolver más" in m for m in self.mensajes(respuesta)))
        self.assertEqual(self.recargar().pagado, Decimal("2000"))

    # ---- recuperar

    def test_recuperar_una_vencida_por_get_y_por_post(self):
        vencida = self.vencer(self.reserva(horas=2, habitacion=crear_habitacion(numero=4)))
        respuesta = self.client.get(self.url("recuperar_reserva", vencida))
        self.assertEqual(respuesta.context["titulo"], "Recuperar la reserva")
        self.assertTrue(respuesta.context["ayuda"].startswith(f"{self.huesped.nombre} · Hab. 4 · "))
        self.client.post(self.url("recuperar_reserva", vencida), {"horas": "24"})
        vencida.refresh_from_db()
        self.assertFalse(vencida.vencida)



class AdminFase2Test(Escenario):
    """D-81: Reserva y Pago son de solo consulta en el admin, sin comprobante."""

    def setUp(self):
        super().setUp()
        User.objects.create_superuser("admin", password=CLAVE)
        self.client.login(username="admin", password=CLAVE)
        self.reserva_paga = self.reserva()
        self.pago = servicios.registrar_pago(self.reserva_paga, Decimal("1000"), Reserva.TRANSFERENCIA,
                                             archivo_de("PNG", "pago.png"))

    def test_no_se_pueden_agregar(self):
        for nombre in ("reserva", "pago"):
            with self.subTest(nombre=nombre):
                self.assertEqual(self.client.get(reverse(f"admin:reservas_{nombre}_add")).status_code, 403)

    def test_no_se_pueden_borrar(self):
        objetos = {"reserva": self.reserva_paga, "pago": self.pago}
        for nombre, objeto in objetos.items():
            with self.subTest(nombre=nombre):
                self.assertEqual(self.client.get(reverse(f"admin:reservas_{nombre}_delete", args=[objeto.pk])).status_code, 403)

    def test_el_pago_se_ve_sin_el_comprobante(self):
        respuesta = self.client.get(reverse("admin:reservas_pago_change", args=[self.pago.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.assertNotIn("comprobante", [campo.name for campo in respuesta.context["adminform"].form])
        self.assertNotContains(respuesta, self.pago.comprobante.name)

# =====================================================================================
# Circuito del huésped (D-90 a D-94): pedido, aceptar, pago, llegada, salida y cambios.
# ARQUITECTURA.md sección 16.5. Las fechas son siempre relativas a hoy.
# =====================================================================================

PUBLICAS = {"portada", "disponibilidad", "crear_pedido", "estado_pedido", "opiniones", "opinar"}  # las demás exigen login


def rutas_del_sitio(patrones=None, prefijo=""):
    """Cada ruta de todo el sitio, como texto con sus <convertidores>, recorrida desde las URL raíz."""
    patrones = get_resolver().url_patterns if patrones is None else patrones
    for patron in patrones:
        texto = prefijo + str(patron.pattern)
        if hasattr(patron, "url_patterns"):
            yield from rutas_del_sitio(patron.url_patterns, texto)
        else:
            yield texto


def foto_del_dinero():
    """Todo lo que hay en Reserva y Pago, campo por campo: sirve para ver que nada cambió."""
    return list(Reserva.objects.order_by("pk").values()), list(Pago.objects.order_by("pk").values())


class CircuitoBase(Escenario):
    """Escenario con un usuario del personal (sin entrar) y atajos para armar pedidos."""

    def setUp(self):
        super().setUp()
        User.objects.create_user("recepcion", password=CLAVE)
        self.n_telefono = 0

    def entrar(self):
        self.client.login(username="recepcion", password=CLAVE)

    def telefono(self):
        self.n_telefono += 1
        return f"29441234{self.n_telefono:02d}"

    def datos_servicio(self, **cambios):
        datos = {"nombre": "Marco Rossi", "telefono": "2944123456", "habitacion": self.habitacion,
                 "ingreso": self.ingreso, "egreso": self.egreso, "personas": 2}
        datos.update(cambios)
        return datos

    def pedido(self, **cambios):
        cambios.setdefault("telefono", self.telefono())
        return servicios.crear_pedido(self.datos_servicio(**cambios))

    def url_pedir(self, habitacion=None, ingreso=None, egreso=None, personas=2):
        return reverse("reservas:crear_pedido") + "?" + urlencode({
            "habitacion": (habitacion or self.habitacion).pk, "ingreso": (ingreso or self.ingreso).isoformat(),
            "egreso": (egreso or self.egreso).isoformat(), "personas": personas})

    def datos_pedido(self, **cambios):
        datos = {"nombre": "Marco Rossi", "telefono": self.telefono(), "forma_pago": Reserva.TRANSFERENCIA}
        datos.update(cambios)
        return datos

    def niveles(self, respuesta):
        return [m.level for m in respuesta.context["messages"]]


class PedidoNoOcupaLugarTest(CircuitoBase):
    """El cliente NUNCA crea ni confirma una reserva: manda un Pedido y un Pedido no ocupa lugar."""

    def setUp(self):
        super().setUp()
        self.reserva_ajena = self.reserva(habitacion=crear_habitacion(numero=5))
        self.pago_ajeno = servicios.registrar_pago(self.reserva_ajena, Decimal("1000"), Reserva.EFECTIVO)
        self.pendiente_ajena = self.reserva(habitacion=crear_habitacion(numero=6), horas=24)
        self.pedido_existente = self.pedido(habitacion=crear_habitacion(numero=7))

    def test_un_pedido_no_ocupa_lugar_y_la_misma_habitacion_se_puede_reservar(self):
        self.pedido()
        libres = [r["habitacion"] for r in servicios.habitaciones_disponibles(self.ingreso, self.egreso, 2)]
        self.assertIn(self.habitacion, libres)
        reserva = self.reserva()  # misma habitación y mismas fechas que el pedido
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)

    def test_pedir_por_la_pagina_deja_un_pedido_y_ninguna_reserva_ni_pago(self):
        antes = foto_del_dinero()
        respuesta = self.client.post(self.url_pedir(), self.datos_pedido())
        pedido = Pedido.objects.exclude(pk=self.pedido_existente.pk).get()
        self.assertRedirects(respuesta, pedido.get_absolute_url())
        self.assertEqual((pedido.estado, pedido.reserva), (Pedido.NUEVO, None))
        self.assertEqual(foto_del_dinero(), antes)

    def test_ninguna_url_publica_crea_ni_cambia_reservas_ni_pagos_con_get_ni_con_post(self):
        antes = foto_del_dinero()
        consulta = "?" + urlencode({"habitacion": self.habitacion.pk, "ingreso": self.ingreso.isoformat(),
                                    "egreso": self.egreso.isoformat(), "personas": 2})
        datos = {**self.datos_pedido(), "habitacion": self.habitacion.pk, "ingreso": self.ingreso.isoformat(),
                 "egreso": self.egreso.isoformat(), "personas": 2, "monto": "1000", "medio": Reserva.EFECTIVO,
                 "estado": Reserva.CONFIRMADA, "total": "1", "horas": 24, "pago": "ahora", "verificado": "on",
                 "email": "a@b.com", "username": "recepcion", "password": CLAVE}
        self.client.raise_request_exception = False
        visitadas = 0
        for ruta in rutas_del_sitio():
            if ruta.startswith("admin/"):
                continue
            url = re.sub(r"<int:\w+>", str(self.reserva_ajena.pk), ruta)
            url = "/" + re.sub(r"<[^>]+>", self.pedido_existente.codigo, url) + consulta
            for metodo in ("get", "post"):
                with self.subTest(url=ruta, metodo=metodo):
                    respuesta = getattr(Client(raise_request_exception=False), metodo)(url, *([datos] if metodo == "post" else []))
                    self.assertLess(respuesta.status_code, 500)
                    self.assertEqual(foto_del_dinero(), antes)
            visitadas += 1
        self.assertGreater(visitadas, 40)
        self.pedido_existente.refresh_from_db()
        self.assertEqual((self.pedido_existente.estado, self.pedido_existente.reserva), (Pedido.NUEVO, None))
        self.assertFalse(Pedido.objects.filter(reserva__isnull=False).exists())

    def test_las_urls_del_personal_de_reservas_mandan_al_login_al_anonimo_con_get_y_con_post(self):
        urlpatterns = importlib.import_module("reservas.urls").urlpatterns
        recorridas = 0
        for ruta in urlpatterns:
            if ruta.name in PUBLICAS:
                continue
            url = reverse(f"reservas:{ruta.name}", args=[self.reserva_ajena.pk] * len(ruta.pattern.converters))
            for metodo in ("get", "post"):
                with self.subTest(url=ruta.name, metodo=metodo):
                    respuesta = getattr(self.client, metodo)(url)
                    self.assertEqual(respuesta.status_code, 302)
                    self.assertTrue(respuesta["Location"].startswith(reverse(settings.LOGIN_URL)))
            recorridas += 1
        self.assertGreaterEqual(recorridas, 15)
        self.assertEqual(foto_del_dinero()[0][0]["estado"], Reserva.CONFIRMADA)

    def test_los_datos_invalidos_o_sin_lugar_no_dejan_pedido(self):
        cantidad = Pedido.objects.count()
        ocupada = crear_habitacion(numero=8)
        crear_reserva_directa(self.huesped, ocupada, self.ingreso, self.egreso)
        casos = {
            "teléfono inválido": (self.url_pedir(), self.datos_pedido(telefono="123")),
            "sin nombre": (self.url_pedir(), self.datos_pedido(nombre="")),
            "sin lugar": (self.url_pedir(habitacion=ocupada), self.datos_pedido()),
            "más personas que camas": (self.url_pedir(personas=9), self.datos_pedido()),
            "egreso antes del ingreso": (self.url_pedir(ingreso=self.egreso, egreso=self.ingreso), self.datos_pedido()),
            "fecha pasada": (self.url_pedir(ingreso=self.hoy - timedelta(days=2), egreso=self.hoy + timedelta(days=1)), self.datos_pedido()),
        }
        for nombre, (url, datos) in casos.items():
            with self.subTest(caso=nombre):
                self.client.post(url, datos)
                self.assertEqual(Pedido.objects.count(), cantidad)

    def test_el_campo_trampa_lleno_parece_exito_y_no_guarda_nada(self):
        cantidad = Pedido.objects.count()
        respuesta = self.client.post(self.url_pedir(), {**self.datos_pedido(), "sitio_web": "http://spam.example"})
        self.assertRedirects(respuesta, reverse("reservas:portada"))
        self.assertEqual(Pedido.objects.count(), cantidad)

    def test_limite_por_telefono_el_2_pasa_y_el_3_no(self):
        for _ in range(2):
            self.pedido(telefono="2944999000")
        with self.assertRaises(ValidationError):
            self.pedido(telefono="2944999000")
        self.pedido(telefono="2944999001")

    def test_los_pedidos_de_fecha_pasada_o_ya_respondidos_no_cuentan_para_el_limite(self):
        for _ in range(2):  # sin responder, pero de una fecha que ya pasó
            Pedido.objects.create(nombre="Viejo", telefono="+5492944777000", habitacion=self.habitacion,
                                  ingreso=self.hoy - timedelta(days=5), egreso=self.hoy - timedelta(days=3))
        self.pedido(telefono="2944777000")
        servicios.rechazar_pedido(Pedido.objects.get(telefono="+5492944777000", ingreso__gte=self.hoy))
        self.pedido(telefono="2944777000")
        self.pedido(telefono="2944777000")
        with self.assertRaises(ValidationError):
            self.pedido(telefono="2944777000")

    def test_el_pedido_guarda_el_precio_que_vio_y_no_cambia_con_la_forma_de_pago(self):
        self.assertEqual(self.pedido(forma_pago=Reserva.TRANSFERENCIA).total_visto, Decimal("3000"))
        self.assertEqual(self.pedido(forma_pago=Reserva.EFECTIVO).total_visto, Decimal("3000"))

    def test_estado_del_pedido_con_codigo_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse("reservas:estado_pedido", args=["no-existe"])).status_code, 404)

    def test_estado_del_pedido_es_privado_y_no_muestra_telefono_ni_documento(self):
        huesped = crear_huesped(documento="ZZ998877", nombre="Marco Rossi", telefono="+5492944123456")
        pedido = self.pedido(telefono="2944123456")
        servicios.aceptar_pedido(pedido, self.habitacion, 24)
        respuesta = self.client.get(pedido.get_absolute_url())
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta["Cache-Control"], "private")
        for secreto in ("2944123456", "ZZ998877"):
            with self.subTest(secreto=secreto):
                self.assertNotContains(respuesta, secreto)


class PedidoModeloTest(TestCase):
    """Pedido.clean: nombre, teléfono, fechas, y "aceptado" va junto con "tiene reserva"."""

    def setUp(self):
        self.habitacion = crear_habitacion()
        self.hoy = timezone.localdate()

    def pedido(self, **cambios):
        datos = {"nombre": "Marco Rossi", "telefono": "2944123456", "habitacion": self.habitacion,
                 "ingreso": self.hoy + timedelta(days=5), "egreso": self.hoy + timedelta(days=7)}
        datos.update(cambios)
        return Pedido(**datos)

    def test_un_pedido_valido_pasa_full_clean_y_normaliza_el_telefono(self):
        pedido = self.pedido()
        pedido.full_clean()
        self.assertEqual(pedido.telefono, "+5492944123456")
        self.assertEqual(pedido.noches, 2)

    def test_los_pedidos_invalidos_dicen_en_que_campo(self):
        casos = {
            "nombre": self.pedido(nombre="   "),
            "telefono": self.pedido(telefono="abc"),
            "egreso": self.pedido(egreso=self.hoy + timedelta(days=5)),
            "ingreso": self.pedido(ingreso=self.hoy - timedelta(days=1), egreso=self.hoy + timedelta(days=1)),
            "reserva": self.pedido(estado=Pedido.ACEPTADO),
        }
        for campo, pedido in casos.items():
            with self.subTest(campo=campo):
                with self.assertRaises(ValidationError) as error:
                    pedido.full_clean()
                self.assertIn(campo, error.exception.message_dict)


class ResponderPedidoTest(CircuitoBase):
    """Solo el personal acepta; el lugar se guarda con plazo y se confirma recién al registrar el pago."""

    def setUp(self):
        super().setUp()
        self.pedido_nuevo = self.pedido(telefono="2944123456")

    def test_aceptar_con_lugar_crea_una_reserva_pendiente_con_plazo_y_sin_pagos(self):
        reserva = servicios.aceptar_pedido(self.pedido_nuevo, self.habitacion, 24)
        self.pedido_nuevo.refresh_from_db()
        self.assertEqual((reserva.estado, self.pedido_nuevo.estado), (Reserva.PENDIENTE, Pedido.ACEPTADO))
        self.assertEqual(self.pedido_nuevo.reserva, reserva)
        self.assertIsNotNone(reserva.vence_en)
        self.assertIsNotNone(self.pedido_nuevo.respondido)
        self.assertEqual(Pago.objects.count(), 0)
        self.assertEqual((reserva.ingreso, reserva.egreso, reserva.personas), (self.ingreso, self.egreso, 2))
        self.assertEqual(reserva.huesped.telefono, "+5492944123456")

    def test_aceptar_con_un_huesped_conocido_no_crea_otro(self):
        conocido = crear_huesped(documento="CD987654", nombre="Marco Rossi", telefono="+5492944123456")
        cantidad = Huesped.objects.count()
        reserva = servicios.aceptar_pedido(self.pedido_nuevo, self.habitacion, 2)
        self.assertEqual(reserva.huesped, conocido)
        self.assertEqual(Huesped.objects.count(), cantidad)

    def test_aceptar_con_un_huesped_nuevo_lo_crea_y_anota_las_alergias(self):
        pedido = self.pedido(telefono="2944555000", nombre="Nora Díaz", alergias="Celiaquía")
        reserva = servicios.aceptar_pedido(pedido, self.habitacion, 24)
        self.assertEqual(reserva.huesped.nombre, "Nora Díaz")
        self.assertTrue(reserva.huesped.tiene_alergias)
        self.assertEqual(reserva.huesped.alergias, "Celiaquía")

    def test_aceptar_sin_lugar_falla_y_no_deja_ni_huesped_ni_reserva(self):
        crear_reserva_directa(self.huesped, self.habitacion, self.ingreso, self.egreso)  # alguien la tomó
        huespedes, reservas = Huesped.objects.count(), Reserva.objects.count()
        with self.assertRaises(ValidationError):
            servicios.aceptar_pedido(self.pedido_nuevo, self.habitacion, 24)
        self.pedido_nuevo.refresh_from_db()
        self.assertEqual((self.pedido_nuevo.estado, self.pedido_nuevo.reserva), (Pedido.NUEVO, None))
        self.assertEqual((Huesped.objects.count(), Reserva.objects.count()), (huespedes, reservas))

    def test_aceptar_dos_veces_falla_y_queda_una_sola_reserva(self):
        servicios.aceptar_pedido(self.pedido_nuevo, self.habitacion, 24)
        with self.assertRaises(ValidationError):
            servicios.aceptar_pedido(self.pedido_nuevo, self.habitacion, 24)  # el objeto viejo dice "nuevo": se relee
        self.assertEqual(Reserva.objects.count(), 1)

    def test_rechazar_deja_sin_lugar_y_no_se_puede_responder_otra_vez(self):
        servicios.rechazar_pedido(self.pedido_nuevo)
        self.pedido_nuevo.refresh_from_db()
        self.assertEqual(self.pedido_nuevo.estado, Pedido.RECHAZADO)
        for accion in (lambda: servicios.rechazar_pedido(self.pedido_nuevo),
                       lambda: servicios.aceptar_pedido(self.pedido_nuevo, self.habitacion, 24)):
            with self.assertRaises(ValidationError):
                accion()
        self.assertEqual(Reserva.objects.count(), 0)

    def test_el_personal_acepta_por_la_pagina_y_va_a_la_ficha_con_la_reserva_pendiente(self):
        self.entrar()
        respuesta = self.client.post(reverse("reservas:responder_pedido", args=[self.pedido_nuevo.pk]),
                                     {"habitacion": self.habitacion.pk, "horas": 24})
        reserva = Reserva.objects.get()
        self.assertRedirects(respuesta, reserva.get_absolute_url())
        self.assertEqual((reserva.estado, Pago.objects.count()), (Reserva.PENDIENTE, 0))

    def test_aceptar_por_la_pagina_con_una_habitacion_ocupada_no_la_ofrece_y_no_crea_nada(self):
        otra = crear_habitacion(numero=4)
        crear_reserva_directa(self.huesped, otra, self.ingreso, self.egreso)
        self.entrar()
        respuesta = self.client.post(reverse("reservas:responder_pedido", args=[self.pedido_nuevo.pk]),
                                     {"habitacion": otra.pk, "horas": 24})
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("habitacion", respuesta.context["form"].errors)
        self.assertEqual(Reserva.objects.count(), 1)

    def test_el_anonimo_no_puede_aceptar_ni_rechazar(self):
        for nombre in ("responder_pedido", "rechazar_pedido"):
            with self.subTest(url=nombre):
                respuesta = self.client.post(reverse(f"reservas:{nombre}", args=[self.pedido_nuevo.pk]),
                                             {"habitacion": self.habitacion.pk, "horas": 24})
                self.assertEqual(respuesta.status_code, 302)
                self.assertTrue(respuesta["Location"].startswith(reverse(settings.LOGIN_URL)))
        self.pedido_nuevo.refresh_from_db()
        self.assertEqual((self.pedido_nuevo.estado, Reserva.objects.count()), (Pedido.NUEVO, 0))

    def test_rechazar_por_la_pagina_pregunta_con_get_y_ejecuta_con_post(self):
        self.entrar()
        url = reverse("reservas:rechazar_pedido", args=[self.pedido_nuevo.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.pedido_nuevo.refresh_from_db()
        self.assertEqual(self.pedido_nuevo.estado, Pedido.NUEVO)
        self.assertRedirects(self.client.post(url), reverse("reservas:panel"))
        self.pedido_nuevo.refresh_from_db()
        self.assertEqual(self.pedido_nuevo.estado, Pedido.RECHAZADO)


class ConfirmarSoloConPagoTest(CircuitoBase):
    """La reserva aceptada sigue pendiente hasta el primer pago; con transferencia hace falta `verificado` (D-92)."""

    def setUp(self):
        super().setUp()
        self.entrar()
        self.reserva_pendiente = servicios.aceptar_pedido(
            self.pedido(forma_pago=Reserva.TRANSFERENCIA), self.habitacion, 24)
        self.url_pago = reverse("reservas:registrar_pago", args=[self.reserva_pendiente.pk])

    def recargar(self):
        return Reserva.objects.get(pk=self.reserva_pendiente.pk)

    def test_aceptar_no_confirma_y_la_reserva_sigue_pendiente_sin_pagos(self):
        self.assertEqual(self.recargar().estado, Reserva.PENDIENTE)
        self.assertEqual(Pago.objects.count(), 0)

    def test_una_transferencia_sin_verificar_no_confirma_ni_guarda_el_pago(self):
        respuesta = self.client.post(self.url_pago, {"monto": "1000", "medio": Reserva.TRANSFERENCIA})
        self.assertIn("verificado", respuesta.context["form"].errors)
        self.assertEqual((self.recargar().estado, Pago.objects.count()), (Reserva.PENDIENTE, 0))

    def test_una_transferencia_verificada_confirma_la_reserva(self):
        self.client.post(self.url_pago, {"monto": "1000", "medio": Reserva.TRANSFERENCIA, "verificado": "on"})
        self.assertEqual((self.recargar().estado, Pago.objects.count()), (Reserva.CONFIRMADA, 1))

    def test_el_efectivo_no_pide_verificar_y_confirma(self):
        self.client.post(self.url_pago, {"monto": "1000", "medio": Reserva.EFECTIVO})
        self.assertEqual((self.recargar().estado, Pago.objects.count()), (Reserva.CONFIRMADA, 1))

    def test_el_alta_en_mostrador_con_transferencia_sin_verificar_no_crea_la_reserva(self):
        url = reverse("reservas:crear_reserva") + "?" + urlencode({
            "habitacion": self.habitacion.pk, "ingreso": (self.ingreso + timedelta(days=20)).isoformat(),
            "egreso": (self.egreso + timedelta(days=20)).isoformat(), "personas": 2})
        datos = {"primera_vez": "si", "nombre": "Marco Rossi", "telefono": "2944123456",
                 "forma_pago": Reserva.TRANSFERENCIA, "pago": "ahora"}
        sin_tildar = self.client.post(url, datos)
        self.assertIn("verificado", sin_tildar.context["form"].errors)
        self.assertEqual(Reserva.objects.count(), 1)  # solo la pendiente de siempre
        self.client.post(url, {**datos, "verificado": "on"})
        self.assertEqual(Reserva.objects.filter(estado=Reserva.CONFIRMADA).count(), 1)


class LlegadaTest(CircuitoBase):
    """D-93: registrar la llegada exige reserva confirmada, estar en fecha y los datos del huésped."""

    def estadia(self, huesped=None, ingreso=None, egreso=None, estado=Reserva.CONFIRMADA, habitacion=None):
        return crear_reserva_directa(huesped or self.huesped, habitacion or self.habitacion,
                                     ingreso or self.hoy, egreso or self.hoy + timedelta(days=3), personas=2, estado=estado)

    def test_la_llegada_de_hoy_se_registra_y_la_reserva_queda_en_curso(self):
        reserva = servicios.registrar_llegada(self.estadia())
        self.assertIsNotNone(reserva.llegada)
        self.assertEqual(reserva.etapa, "En curso")
        self.assertTrue(reserva.puede_salir)
        self.assertFalse(reserva.puede_cancelarse)

    def test_la_llegada_falla_sin_documento_o_pais_del_huesped(self):
        sin_datos = Huesped.por_telefono("Sin Datos", "2944000111")
        reserva = self.estadia(huesped=sin_datos)
        with self.assertRaises(ValidationError):
            servicios.registrar_llegada(reserva)
        reserva.refresh_from_db()
        self.assertIsNone(reserva.llegada)

    def test_la_llegada_falla_antes_de_la_fecha_y_con_reserva_pendiente_o_cancelada(self):
        casos = {"antes de la fecha": self.estadia(ingreso=self.hoy + timedelta(days=1), egreso=self.hoy + timedelta(days=3)),
                 "ya terminó": self.estadia(ingreso=self.hoy - timedelta(days=4), egreso=self.hoy - timedelta(days=1), habitacion=crear_habitacion(numero=4)),
                 "pendiente": self.estadia(estado=Reserva.PENDIENTE, habitacion=crear_habitacion(numero=5)),
                 "cancelada": self.estadia(estado=Reserva.CANCELADA, habitacion=crear_habitacion(numero=6))}
        for nombre, reserva in casos.items():
            with self.subTest(caso=nombre):
                with self.assertRaises(ValidationError):
                    servicios.registrar_llegada(reserva)

    def test_la_vista_de_llegada_solo_acepta_post_y_pide_login(self):
        reserva = self.estadia()
        url = reverse("reservas:registrar_llegada", args=[reserva.pk])
        self.assertEqual(self.client.post(url).status_code, 302)
        self.entrar()
        self.assertEqual(self.client.get(url).status_code, 405)
        reserva.refresh_from_db()
        self.assertIsNone(reserva.llegada)
        respuesta = self.client.post(url)
        self.assertRedirects(respuesta, reserva.get_absolute_url())
        reserva.refresh_from_db()
        self.assertIsNotNone(reserva.llegada)

    def test_sin_documento_la_vista_manda_a_editar_al_huesped_con_next_a_la_ficha(self):
        self.entrar()
        sin_datos = Huesped.por_telefono("Sin Datos", "2944000111")
        reserva = self.estadia(huesped=sin_datos)
        respuesta = self.client.post(reverse("reservas:registrar_llegada", args=[reserva.pk]))
        editar = reverse("huespedes:editar_huesped", args=[sin_datos.pk])
        self.assertRedirects(respuesta, f"{editar}?{urlencode({'next': reserva.get_absolute_url()})}",
                             fetch_redirect_response=False)
        reserva.refresh_from_db()
        self.assertIsNone(reserva.llegada)

    def test_si_la_habitacion_figura_en_limpieza_la_llegada_se_permite_y_la_vista_avisa(self):
        self.habitacion.marcar_sucia()
        reserva = self.estadia()
        self.entrar()
        with mock.patch("reservas.servicios.timezone.now", return_value=en_el_dia(self.hoy, 11)):  # antes de las 14
            respuesta = self.client.post(reverse("reservas:registrar_llegada", args=[reserva.pk]), follow=True)
        reserva.refresh_from_db()
        self.assertIsNotNone(reserva.llegada)
        self.assertIn(niveles.WARNING, self.niveles(respuesta))


class SalidaTest(CircuitoBase):
    """D-93: la salida exige llegada; si se va antes libera las noches pero el total no cambia."""

    def en_curso(self, ingreso_dias=-2, egreso_dias=3, habitacion=None):
        reserva = crear_reserva_directa(self.huesped, habitacion or self.habitacion,
                                        self.hoy + timedelta(days=ingreso_dias), self.hoy + timedelta(days=egreso_dias), personas=2)
        Reserva.objects.filter(pk=reserva.pk).update(llegada=en_el_dia(self.hoy + timedelta(days=ingreso_dias), 15))
        reserva.refresh_from_db()
        return reserva

    def test_irse_antes_libera_las_noches_que_quedaban_y_no_cambia_el_total(self):
        reserva = self.en_curso()  # 5 noches a 1.000
        with self.assertRaises(ValidationError):  # mientras estaba, el lugar no estaba libre
            servicios.validar_disponibilidad(self.habitacion, self.hoy + timedelta(days=1), self.hoy + timedelta(days=3))
        reserva = servicios.registrar_salida(reserva)
        self.assertEqual(reserva.egreso, self.hoy)
        self.assertEqual(reserva.total, Decimal("5000"))
        self.assertIsNotNone(reserva.salida)
        self.assertEqual(reserva.etapa, "Finalizada")
        servicios.validar_disponibilidad(self.habitacion, self.hoy + timedelta(days=1), self.hoy + timedelta(days=3))

    def test_la_salida_falla_sin_llegada_y_si_ya_se_registro(self):
        sin_llegada = crear_reserva_directa(self.huesped, self.habitacion, self.hoy, self.hoy + timedelta(days=2))
        with self.assertRaises(ValidationError):
            servicios.registrar_salida(sin_llegada)
        reserva = self.en_curso(habitacion=crear_habitacion(numero=4))
        servicios.registrar_salida(reserva)
        with self.assertRaises(ValidationError):
            servicios.registrar_salida(reserva)

    def test_con_saldo_la_salida_se_permite_y_la_vista_avisa_cuanto_falta(self):
        reserva = self.en_curso()
        self.assertEqual(reserva.saldo, Decimal("5000"))
        self.entrar()
        url = reverse("reservas:registrar_salida", args=[reserva.pk])
        self.assertEqual(self.client.get(url).status_code, 200)  # pide confirmación sin cambiar nada
        reserva.refresh_from_db()
        self.assertIsNone(reserva.salida)
        respuesta = self.client.post(url, follow=True)
        reserva.refresh_from_db()
        self.assertIsNotNone(reserva.salida)
        self.assertIn(niveles.WARNING, self.niveles(respuesta))

    def test_salir_despues_de_las_14_deja_la_habitacion_para_limpiar_y_antes_no(self):
        casos = {"15:00": (15, True), "9:00": (9, False)}
        for nombre, (hora, queda_sucia) in casos.items():
            with self.subTest(salida=nombre):
                habitacion = crear_habitacion(numero=10 + hora)
                reserva = self.en_curso(habitacion=habitacion)
                with mock.patch("reservas.servicios.timezone.now", return_value=en_el_dia(self.hoy, hora)):
                    servicios.registrar_salida(reserva)
                habitacion.refresh_from_db()
                self.assertEqual(habitacion.excepcion == Habitacion.SUCIA, queda_sucia)


class MoverReservaTest(CircuitoBase):
    """D-94: cambiar fechas, personas o habitación controla lugar y capacidad y recalcula el total."""

    def setUp(self):
        super().setUp()
        self.mia = self.reserva()  # 3 noches a 1.000, confirmada

    def mover(self, reserva=None, habitacion=None, ingreso=None, egreso=None, personas=2):
        return servicios.mover_reserva(reserva or self.mia, habitacion or self.habitacion,
                                       ingreso or self.ingreso, egreso or self.egreso, personas)

    def test_alargar_la_estadia_recalcula_el_total_y_no_choca_consigo_misma(self):
        reserva = self.mover(egreso=self.egreso + timedelta(days=2))  # se cruza con sus propias noches
        self.assertEqual((reserva.total, reserva.total_lista), (Decimal("5000"), Decimal("5000")))

    def test_acortar_con_plata_cobrada_de_mas_deja_saldo_a_favor(self):
        servicios.registrar_pago(self.mia, Decimal("3000"), Reserva.EFECTIVO)
        reserva = self.mover(egreso=self.egreso - timedelta(days=1))
        self.assertEqual(reserva.total, Decimal("2000"))
        self.assertEqual(reserva.a_favor, Decimal("1000"))
        self.assertEqual(reserva.saldo, 0)

    def test_al_cambiar_las_fechas_se_mantiene_el_descuento(self):
        servicios.hacer_descuento(self.mia, Decimal("500"))
        reserva = self.mover(egreso=self.egreso + timedelta(days=1))
        self.assertEqual((reserva.total, reserva.total_lista), (Decimal("3500"), Decimal("4000")))

    def test_mover_a_una_habitacion_ocupada_o_con_mas_personas_que_camas_falla_sin_cambiar_nada(self):
        otra = crear_habitacion(numero=4, camas=1)
        ocupada = crear_habitacion(numero=5)
        crear_reserva_directa(self.huesped, ocupada, self.ingreso, self.egreso)
        casos = {"ocupada": dict(habitacion=ocupada), "sin camas": dict(habitacion=otra)}
        for nombre, cambios in casos.items():
            with self.subTest(caso=nombre):
                with self.assertRaises(ValidationError):
                    self.mover(**cambios)
        self.mia.refresh_from_db()
        self.assertEqual((self.mia.habitacion, self.mia.total), (self.habitacion, Decimal("3000")))

    def test_mover_a_una_habitacion_libre_la_cambia(self):
        libre = crear_habitacion(numero=4, precio="2000")
        reserva = self.mover(habitacion=libre)
        self.assertEqual((reserva.habitacion, reserva.total), (libre, Decimal("6000")))

    def test_si_el_huesped_ya_llego_el_ingreso_no_cambia_pero_el_egreso_si(self):
        reserva = crear_reserva_directa(self.huesped, crear_habitacion(numero=4), self.hoy - timedelta(days=1),
                                        self.hoy + timedelta(days=2), personas=2)
        Reserva.objects.filter(pk=reserva.pk).update(llegada=en_el_dia(self.hoy - timedelta(days=1), 15))
        reserva.refresh_from_db()
        with self.assertRaises(ValidationError):
            servicios.mover_reserva(reserva, reserva.habitacion, reserva.ingreso + timedelta(days=1), reserva.egreso, 2)
        movida = servicios.mover_reserva(reserva, reserva.habitacion, reserva.ingreso, reserva.egreso + timedelta(days=1), 2)
        self.assertEqual(movida.total, Decimal("4000"))

    def test_la_vista_cambia_la_reserva_y_avisa_si_quedo_saldo_a_favor(self):
        servicios.registrar_pago(self.mia, Decimal("3000"), Reserva.EFECTIVO)
        self.entrar()
        url = reverse("reservas:mover_reserva", args=[self.mia.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        respuesta = self.client.post(url, {"ingreso": self.ingreso.isoformat(), "egreso": (self.egreso - timedelta(days=1)).isoformat(),
                                           "personas": 2, "habitacion": self.habitacion.pk}, follow=True)
        self.mia.refresh_from_db()
        self.assertEqual(self.mia.total, Decimal("2000"))
        self.assertIn(niveles.WARNING, self.niveles(respuesta))


class EstadoConMarcasTest(CircuitoBase):
    """D-93: las marcas de llegada y salida solo adelantan lo que ya se calcula por horario."""

    def estado(self, ahora):
        return servicios.estado_de_habitacion(self.habitacion, ahora)[0]

    def test_con_llegada_registrada_esta_ocupada_desde_ese_momento(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.hoy, self.hoy + timedelta(days=2))
        Reserva.objects.filter(pk=reserva.pk).update(llegada=en_el_dia(self.hoy, 11))
        self.assertEqual(self.estado(en_el_dia(self.hoy, 10)), "disponible")
        self.assertEqual(self.estado(en_el_dia(self.hoy, 12)), "ocupada")

    def test_con_salida_registrada_esta_en_limpieza_hasta_las_14_del_dia_de_la_salida(self):
        reserva = crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=2), self.hoy + timedelta(days=2))
        Reserva.objects.filter(pk=reserva.pk).update(salida=en_el_dia(self.hoy, 8))
        self.assertEqual(self.estado(en_el_dia(self.hoy, 7)), "ocupada")
        self.assertEqual(self.estado(en_el_dia(self.hoy, 9)), "limpieza")
        self.assertEqual(self.estado(en_el_dia(self.hoy, 14)), "disponible")


class DesayunosYHoyTest(CircuitoBase):
    """D-93: desayunos de mañana (quienes duermen esta noche), llegadas y salidas que faltan marcar."""

    def estadia(self, documento, ingreso_dias, egreso_dias, habitacion, personas=1, estado=Reserva.CONFIRMADA, **huesped):
        quien = crear_huesped(documento=documento, nombre=f"Huésped {documento}", **huesped)
        return crear_reserva_directa(quien, habitacion, self.hoy + timedelta(days=ingreso_dias),
                                     self.hoy + timedelta(days=egreso_dias), personas=personas, estado=estado)

    def test_los_desayunos_cuentan_a_quienes_duermen_esta_noche_con_sus_alergias(self):
        h = [crear_habitacion(numero=n) for n in range(11, 18)]
        duerme = self.estadia("AA111111", -1, 1, h[0], personas=2, tiene_alergias=True, alergias="Celiaquía")
        self.estadia("AA222222", 0, 2, h[1], personas=1)
        self.estadia("AA333333", -2, 0, h[2], personas=3, tiene_alergias=True, alergias="Maní")  # se va hoy
        self.estadia("AA444444", 1, 3, h[3], personas=4)                                         # llega mañana
        self.estadia("AA555555", -1, 2, h[4], personas=5, estado=Reserva.CANCELADA)
        self.estadia("AA666666", -1, 2, h[5], personas=6, estado=Reserva.PENDIENTE)
        se_fue = self.estadia("AA777777", -1, 2, h[6], personas=7)
        Reserva.objects.filter(pk=se_fue.pk).update(salida=timezone.now())
        desayunos = servicios.resumen_de_hoy()["desayunos"]
        self.assertEqual(desayunos["personas"], 3)
        self.assertEqual([(a["huesped"], a["habitacion"], a["alergias"]) for a in desayunos["alergias"]],
                         [(duerme.huesped, h[0], "Celiaquía")])

    def test_las_llegadas_y_salidas_de_hoy_dejan_de_figurar_cuando_se_marcan(self):
        llega = self.estadia("BB111111", 0, 2, crear_habitacion(numero=11))
        sale = self.estadia("BB222222", -2, 0, crear_habitacion(numero=12))
        Reserva.objects.filter(pk=sale.pk).update(llegada=en_el_dia(self.hoy - timedelta(days=2), 15))
        sale.refresh_from_db()
        resumen = servicios.resumen_de_hoy()
        self.assertEqual((list(resumen["llegadas"]), list(resumen["salidas"])), ([llega], [sale]))
        servicios.registrar_llegada(llega)
        servicios.registrar_salida(sale)
        resumen = servicios.resumen_de_hoy()
        self.assertEqual((list(resumen["llegadas"]), list(resumen["salidas"])), ([], []))

    def test_el_panel_muestra_los_pedidos_sin_responder_y_el_contador_del_menu(self):
        self.pedido()
        self.pedido()
        self.entrar()
        respuesta = self.client.get(reverse("reservas:panel"))
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["pedidos_nuevos"], 2)


# =====================================================================================
# Fase 4 (D-95 a D-99): grupos, otras fechas, opiniones verificadas y precio.
# ARQUITECTURA.md sección 17. Responsable: Kevin.
# (Las pruebas de acá no importan `oficina`: RT-01 lo prohíbe en todo el código de reservas.)
# =====================================================================================

def sacar_token(url):
    """'/opinar/<token>/' -> '<token>'."""
    return url.strip("/").split("/")[-1]


class LugarBase(TestCase):
    """Un hostel chico de habitaciones armadas a mano, para hacer las cuentas con lápiz y papel."""

    def setUp(self):
        self.hoy = timezone.localdate()
        self.ingreso = self.hoy + timedelta(days=20)
        self.egreso = self.ingreso + timedelta(days=1)  # una noche: el total es el precio de lista
        self.huesped = crear_huesped()

    def armar(self, *plazas_y_precios):
        """Crea una habitación por cada (plazas, precio) y las devuelve en orden (números 1, 2, 3...)."""
        return [crear_habitacion(numero=n, camas=plazas, precio=str(precio))
                for n, (plazas, precio) in enumerate(plazas_y_precios, start=1)]

    def ocupar(self, habitacion, ingreso=None, egreso=None):
        return crear_reserva_directa(self.huesped, habitacion, ingreso or self.ingreso, egreso or self.egreso)

    def verificar(self, combinacion, personas):
        """Lo que siempre tiene que cumplirse: al menos 1 por fila, nunca más que la capacidad, suma exacta."""
        self.assertIsNotNone(combinacion)
        self.assertEqual(combinacion["personas"], personas)
        self.assertEqual(sum(f["personas"] for f in combinacion["filas"]), personas)
        for fila in combinacion["filas"]:
            self.assertGreaterEqual(fila["personas"], 1)
            self.assertLessEqual(fila["personas"], fila["habitacion"].capacidad)
        habitaciones = [f["habitacion"].pk for f in combinacion["filas"]]
        self.assertEqual(len(habitaciones), len(set(habitaciones)))  # ninguna repetida
        self.assertEqual(combinacion["total"], sum(f["total"] for f in combinacion["filas"]))


class CombinarHabitacionesTest(LugarBase):
    """D-95: la combinación libre más barata donde entran todos."""

    def setUp(self):
        super().setUp()
        # 6 + 4 + 2 + 2 + 6 = 20 plazas
        self.habitaciones = self.armar((6, 6000), (4, 4000), (2, 2000), (2, 2000), (6, 6000))

    def test_entran_7_personas(self):
        self.verificar(servicios.combinar_habitaciones(self.ingreso, self.egreso, 7), 7)

    def test_entran_todas_las_plazas_y_se_usan_todas_las_habitaciones(self):
        combinacion = servicios.combinar_habitaciones(self.ingreso, self.egreso, 20)
        self.verificar(combinacion, 20)
        self.assertEqual(len(combinacion["filas"]), 5)

    def test_una_persona_mas_que_las_plazas_no_tiene_combinacion(self):
        self.assertIsNone(servicios.combinar_habitaciones(self.ingreso, self.egreso, 21))

    def test_las_ocupadas_no_entran_y_sin_ellas_ya_no_alcanza(self):
        self.ocupar(self.habitaciones[0])  # se va una de 6: quedan 14 plazas
        combinacion = servicios.combinar_habitaciones(self.ingreso, self.egreso, 14)
        self.verificar(combinacion, 14)
        self.assertNotIn(self.habitaciones[0], [f["habitacion"] for f in combinacion["filas"]])
        self.assertIsNone(servicios.combinar_habitaciones(self.ingreso, self.egreso, 15))

    def test_el_total_es_la_suma_de_las_filas(self):
        combinacion = servicios.combinar_habitaciones(self.ingreso, self.egreso, 20)
        self.assertEqual(combinacion["total"], Decimal("20000"))
        self.assertEqual(combinacion["noches"], 1)


class CombinacionMasBarataTest(LugarBase):
    """La cuenta hecha a mano, incluso cuando llenar las habitaciones en orden NO es lo más barato."""

    def test_lo_mas_barato_no_es_llenar_en_orden_ni_empezar_por_la_mas_grande(self):
        # A: 6 plazas a 6.000 · B: 2 a 1.000 · C: 2 a 1.000 · D: 4 a 1.500. Para 6 personas:
        #   A sola = 6.000 · B+C+D = 3.500 · D+B (o D+C) = 2.500  <- la mejor
        a, b, c, d = self.armar((6, 6000), (2, 1000), (2, 1000), (4, 1500))
        combinacion = servicios.combinar_habitaciones(self.ingreso, self.egreso, 6)
        self.verificar(combinacion, 6)
        usadas = {f["habitacion"] for f in combinacion["filas"]}
        self.assertEqual(combinacion["total"], Decimal("2500"))
        self.assertIn(d, usadas)
        self.assertNotIn(a, usadas)
        self.assertEqual(len(usadas), 2)

    def test_coincide_con_probar_todas_las_combinaciones_a_mano(self):
        habitaciones = self.armar((6, 9000), (2, 1000), (3, 1800), (4, 5000), (2, 1200), (5, 2500))
        for personas in range(1, 23):
            posibles = [
                sum(h.precio_noche for h in grupo)
                for tamano in range(1, len(habitaciones) + 1)
                for grupo in combinations(habitaciones, tamano)
                if sum(h.capacidad for h in grupo) >= personas
            ]
            combinacion = servicios.combinar_habitaciones(self.ingreso, self.egreso, personas)
            with self.subTest(personas=personas):
                if not posibles:
                    self.assertIsNone(combinacion)
                else:
                    self.verificar(combinacion, personas)
                    self.assertEqual(combinacion["total"], min(posibles))


class OtrasFechasConLugarTest(LugarBase):
    """D-99: si no hay lugar, fechas cercanas con las mismas noches."""

    def setUp(self):
        super().setUp()
        (self.habitacion,) = self.armar((4, 1000))

    def test_el_dia_siguiente_libre_se_ofrece_con_su_precio(self):
        self.ocupar(self.habitacion)
        opciones = servicios.otras_fechas_con_lugar(self.ingreso, self.egreso, 2)
        siguiente = [o for o in opciones if o["ingreso"] == self.ingreso + timedelta(days=1)]
        self.assertEqual(len(siguiente), 1)
        self.assertEqual(siguiente[0]["egreso"], self.egreso + timedelta(days=1))
        self.assertEqual(siguiente[0]["total"], Decimal("1000"))
        self.assertEqual(siguiente[0]["noches"], 1)

    def test_nunca_ofrece_fechas_en_el_pasado(self):
        ingreso = self.hoy + timedelta(days=1)
        crear_reserva_directa(self.huesped, self.habitacion, self.hoy, self.hoy + timedelta(days=10))
        opciones = servicios.otras_fechas_con_lugar(ingreso, ingreso + timedelta(days=1), 2)
        self.assertTrue(opciones)
        for opcion in opciones:
            self.assertGreaterEqual(opcion["ingreso"], self.hoy)

    def test_devuelve_como_maximo_3_ordenadas_por_fecha(self):
        opciones = servicios.otras_fechas_con_lugar(self.ingreso, self.egreso, 2)
        self.assertEqual(len(opciones), 3)
        fechas = [o["ingreso"] for o in opciones]
        self.assertEqual(fechas, sorted(fechas))
        self.assertEqual(len(servicios.otras_fechas_con_lugar(self.ingreso, self.egreso, 2, cantidad=1)), 1)

    def test_sin_lugar_en_ninguna_fecha_devuelve_lista_vacia(self):
        self.assertEqual(servicios.otras_fechas_con_lugar(self.ingreso, self.egreso, 30), [])


class DisponibilidadFase4Test(LugarBase):
    """La vista: combinación solo si ninguna sola alcanza; otras fechas solo si no hay ni una ni otra."""

    def buscar(self, personas, ingreso=None, egreso=None):
        return self.client.get(reverse("reservas:disponibilidad"), {
            "ingreso": (ingreso or self.ingreso).isoformat(), "egreso": (egreso or self.egreso).isoformat(),
            "personas": personas})

    def test_si_una_habitacion_sola_alcanza_no_hay_combinacion_ni_otras_fechas(self):
        self.armar((4, 1000), (2, 500))
        respuesta = self.buscar(3)
        self.assertEqual(respuesta.status_code, 200)
        self.assertTrue(respuesta.context["resultados"])
        self.assertIsNone(respuesta.context["combinacion"])
        self.assertEqual(respuesta.context["otras_fechas"], [])

    def test_si_ninguna_sola_alcanza_pero_juntas_si_hay_combinacion_y_no_otras_fechas(self):
        self.armar((4, 1000), (2, 500))
        respuesta = self.buscar(6)
        self.assertEqual(respuesta.context["resultados"], [])
        self.verificar(respuesta.context["combinacion"], 6)
        self.assertEqual(respuesta.context["otras_fechas"], [])

    def test_sin_lugar_ni_combinacion_ofrece_otras_fechas(self):
        (habitacion,) = self.armar((4, 1000))
        self.ocupar(habitacion)
        respuesta = self.buscar(2)
        self.assertEqual(respuesta.context["resultados"], [])
        self.assertIsNone(respuesta.context["combinacion"])
        self.assertTrue(respuesta.context["otras_fechas"])
        self.assertLessEqual(len(respuesta.context["otras_fechas"]), 3)

    def test_69_personas_se_rechaza_con_un_error(self):
        self.armar((4, 1000))
        respuesta = self.buscar(69)
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn("personas", respuesta.context["form"].errors)
        self.assertIsNone(respuesta.context["resultados"])
        self.assertIsNone(respuesta.context["combinacion"])


class PortadaQueVendeTest(LugarBase):
    """D-123: los números que muestra la portada salen de las habitaciones cargadas."""

    def test_el_precio_desde_es_el_mas_barato_donde_entran(self):
        self.armar((1, 1000), (4, 3000), (6, 2500))
        self.assertEqual(servicios.precio_desde(1), Decimal("1000"))
        self.assertEqual(servicios.precio_desde(4), Decimal("2500"))

    def test_sin_habitacion_para_tantas_no_hay_precio(self):
        self.armar((2, 1000))
        self.assertIsNone(servicios.precio_desde(6))
        respuesta = self.client.get(reverse("reservas:portada"))
        self.assertEqual(respuesta.context["lugares"], 2)
        self.assertNotContains(respuesta, "Somos 10")  # no se ofrece un grupo que no entra

    def test_los_lugares_suman_solo_las_habitaciones_activas(self):
        self.assertEqual(servicios.lugares_en_total(), 0)
        habitaciones = self.armar((2, 1000), (6, 2000))
        self.assertEqual(servicios.lugares_en_total(), 8)
        habitaciones[0].activo = False
        habitaciones[0].save()
        self.assertEqual(servicios.lugares_en_total(), 6)

    def test_la_combinacion_dice_cuanto_sale_por_persona_y_por_noche(self):
        self.armar((4, 1000), (2, 500))
        combinacion = servicios.combinar_habitaciones(self.ingreso, self.ingreso + timedelta(days=2), 6)
        self.assertEqual((combinacion["total"], combinacion["por_persona"]), (Decimal("3000"), Decimal("250")))


class PrecioDeFichaYCotizacionTest(LugarBase):
    """D-108: el precio que muestra la ficha es el que se cobra por 1 noche sin temporada."""

    def test_la_reserva_se_cobra_lo_mismo_que_dice_la_ficha(self):
        habitacion = crear_habitacion(numero=1, camas=2, precio="48000")
        reserva = servicios.crear_reserva(self.huesped, habitacion, self.ingreso, self.egreso, 2)
        self.assertEqual(reserva.total, habitacion.precio_noche)
        self.assertContains(self.client.get(reverse("habitaciones:detalle_habitacion", args=[habitacion.pk])), "$ 48.000")


# ------------------------------------------------------------------ opiniones verificadas (D-96)


class OpinionBase(CircuitoBase):
    """Circuito con un huésped con teléfono y estadías de todos los tipos (entrar() usa al usuario de recepción)."""

    def setUp(self):
        super().setUp()
        self.huesped = crear_huesped(documento="XY998877", nombre="Lucía Pérez", telefono="2944765432")
        self.n = 0

    def terminada(self, **extra):
        """Una estadía confirmada con egreso vencido."""
        self.n += 1
        dia = self.hoy - timedelta(days=30 + self.n)
        return crear_reserva_directa(self.huesped, self.habitacion, dia, dia + timedelta(days=2), **extra)

    def sin_terminar(self):
        return crear_reserva_directa(self.huesped, self.habitacion, self.hoy + timedelta(days=2),
                                     self.hoy + timedelta(days=4))

    def cancelada(self):
        return crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=20),
                                     self.hoy - timedelta(days=18), estado=Reserva.CANCELADA)

    def en_curso_con_salida(self):
        estadia = crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=1),
                                        self.hoy + timedelta(days=2))
        Reserva.objects.filter(pk=estadia.pk).update(llegada=timezone.now() - timedelta(days=1),
                                                     salida=timezone.now())
        estadia.refresh_from_db()
        return estadia

    def datos(self, **cambios):
        datos = {"puntaje": 5, "nombre": "Lucía", "texto": "Todo muy bien, volvemos."}
        datos.update(cambios)
        return datos

    def opinion(self, estadia=None, estado=Resena.PUBLICADA, puntaje=5, texto="Muy buena estadía."):
        estadia = estadia or self.terminada()
        resena = servicios.crear_resena(estadia, {"nombre": "Lucía", "puntaje": puntaje, "texto": texto})
        if estado != Resena.NUEVA:
            servicios.revisar_opinion(resena, estado)
        return Resena.objects.get(pk=resena.pk)


class EstadiaTerminadaTest(OpinionBase):
    """Reserva.termino: solo opina quien ya se fue."""

    def test_una_estadia_que_no_termino_no_cuenta(self):
        self.assertFalse(self.sin_terminar().termino)

    def test_una_cancelada_no_termino_aunque_la_fecha_haya_pasado(self):
        self.assertFalse(self.cancelada().termino)

    def test_en_curso_sin_salida_no_termino(self):
        estadia = crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=1),
                                        self.hoy + timedelta(days=2))
        self.assertFalse(estadia.termino)

    def test_el_dia_del_egreso_todavia_no_termino(self):
        estadia = crear_reserva_directa(self.huesped, self.habitacion, self.hoy - timedelta(days=2), self.hoy)
        self.assertFalse(estadia.termino)


class ResenaModeloTest(OpinionBase):
    """Validaciones del modelo, con un caso válido y uno inválido cada una."""

    def armar(self, estadia=None, **cambios):
        datos = dict(reserva=estadia or self.terminada(), nombre="Lucía", puntaje=4, texto="Muy lindo.")
        datos.update(cambios)
        return Resena(**datos)

    def test_una_opinion_valida_pasa_full_clean(self):
        self.armar().full_clean()

    def test_los_puntajes_de_1_a_5_son_validos(self):
        for puntaje in (1, 5):
            with self.subTest(puntaje=puntaje):
                self.armar(puntaje=puntaje).full_clean()

    def test_los_puntajes_0_y_6_son_invalidos(self):
        for puntaje in (0, 6):
            with self.subTest(puntaje=puntaje):
                with self.assertRaises(ValidationError) as error:
                    self.armar(puntaje=puntaje).full_clean()
                self.assertIn("puntaje", error.exception.message_dict)

    def test_el_texto_vacio_o_en_blanco_es_invalido(self):
        for texto in ("", "   "):
            with self.subTest(texto=texto):
                with self.assertRaises(ValidationError) as error:
                    self.armar(texto=texto).full_clean()
                self.assertIn("texto", error.exception.message_dict)

    def test_un_texto_de_601_letras_es_invalido_y_de_600_es_valido(self):
        self.armar(texto="a" * 600).full_clean()
        with self.assertRaises(ValidationError):
            self.armar(texto="a" * 601).full_clean()

    def test_no_se_puede_opinar_de_una_estadia_sin_terminar(self):
        with self.assertRaises(ValidationError) as error:
            self.armar(estadia=self.sin_terminar()).full_clean()
        self.assertIn("reserva", error.exception.message_dict)

    def test_nace_sin_revisar(self):
        resena = servicios.crear_resena(self.terminada(), {"nombre": "Lucía", "puntaje": 5, "texto": "Bien"})
        self.assertEqual(resena.estado, Resena.NUEVA)


class EnlaceDeOpinionTest(OpinionBase):
    """El enlace firmado: falso, alterado, de otro salt o de una reserva que no existe = 404."""

    def setUp(self):
        super().setUp()
        self.estadia = self.terminada()
        self.url = servicios.enlace_para_opinar(self.estadia)
        self.token = sacar_token(self.url)

    def url_de(self, token):
        return reverse("reservas:opinar", args=[token])

    def test_el_enlace_bueno_lleva_a_la_reserva(self):
        self.assertEqual(servicios.reserva_del_enlace(self.token), self.estadia)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_el_enlace_es_distinto_para_cada_reserva_y_no_muestra_el_numero(self):
        otra = self.terminada()
        self.assertNotEqual(servicios.enlace_para_opinar(otra), self.url)
        self.assertNotEqual(self.token, str(self.estadia.pk))

    def test_un_token_alterado_da_404(self):
        ultima = "A" if self.token[-1] != "A" else "B"
        for alterado in (self.token[:-1] + ultima, "x" + self.token[1:], self.token + "x"):
            with self.subTest(token=alterado):
                self.assertIsNone(servicios.reserva_del_enlace(alterado))
                self.assertEqual(self.client.get(self.url_de(alterado)).status_code, 404)

    def test_con_enlace_malo_el_post_tampoco_guarda_nada(self):
        respuesta = self.client.post(self.url_de("abc"), self.datos())
        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(Resena.objects.count(), 0)

    def test_la_pagina_no_se_guarda_en_cache_compartida_ni_filtra_el_enlace(self):
        respuesta = self.client.get(self.url)
        self.assertIn("private", respuesta["Cache-Control"])
        self.assertEqual(respuesta["Referrer-Policy"], "same-origin")  # no filtra el enlace a otros sitios


class OpinarVistaTest(OpinionBase):
    """El formulario público: una opinión por estadía, con puntaje de 1 a 5."""

    def setUp(self):
        super().setUp()
        self.estadia = self.terminada()
        self.url = servicios.enlace_para_opinar(self.estadia)

    def test_la_pagina_ofrece_el_formulario_con_el_nombre_de_pila(self):
        respuesta = self.client.get(self.url)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.context["form"].initial["nombre"], "Lucía")
        self.assertFalse(respuesta.context["ya_opino"])
        self.assertEqual(respuesta.context["reserva"], self.estadia)

    def test_un_envio_correcto_guarda_una_opinion_sin_revisar_y_vuelve_a_la_pagina(self):
        respuesta = self.client.post(self.url, self.datos())
        self.assertRedirects(respuesta, self.url)
        resena = Resena.objects.get()
        self.assertEqual((resena.reserva, resena.estado, resena.puntaje), (self.estadia, Resena.NUEVA, 5))

    def test_no_se_puede_opinar_dos_veces(self):
        self.client.post(self.url, self.datos())
        self.client.post(self.url, self.datos(puntaje=1, texto="Otra vez"))
        self.assertEqual(Resena.objects.count(), 1)
        self.assertEqual(Resena.objects.get().puntaje, 5)

    def test_una_estadia_sin_terminar_no_acepta_opiniones_por_post(self):
        self.client.post(servicios.enlace_para_opinar(self.sin_terminar()), self.datos())
        self.assertEqual(Resena.objects.count(), 0)

    def test_opinar_no_cambia_la_reserva_ni_los_pagos(self):
        servicios.registrar_pago(self.estadia, Decimal("500"), Reserva.EFECTIVO)
        antes = foto_del_dinero()
        self.client.post(self.url, self.datos())
        self.assertEqual(foto_del_dinero(), antes)


class OpinionesPublicasTest(OpinionBase):
    """La página pública y la portada solo muestran lo publicado, sin datos personales."""

    def test_una_sin_revisar_no_aparece_ni_en_opiniones_ni_en_la_portada(self):
        self.opinion(estado=Resena.NUEVA, texto="TEXTO-SIN-REVISAR")
        for nombre in ("opiniones", "portada"):
            with self.subTest(pagina=nombre):
                self.assertNotContains(self.client.get(reverse(f"reservas:{nombre}")), "TEXTO-SIN-REVISAR")

    def test_una_oculta_no_aparece_ni_en_opiniones_ni_en_la_portada(self):
        self.opinion(estado=Resena.OCULTA, texto="TEXTO-OCULTO")
        for nombre in ("opiniones", "portada"):
            with self.subTest(pagina=nombre):
                self.assertNotContains(self.client.get(reverse(f"reservas:{nombre}")), "TEXTO-OCULTO")

    def test_una_publicada_aparece_en_las_dos_paginas(self):
        self.opinion(texto="TEXTO-PUBLICADO")
        for nombre in ("opiniones", "portada"):
            with self.subTest(pagina=nombre):
                self.assertContains(self.client.get(reverse(f"reservas:{nombre}")), "TEXTO-PUBLICADO")

    def test_la_pagina_publica_no_muestra_apellido_telefono_ni_documento(self):
        self.opinion(texto="Lindo lugar")
        for nombre in ("opiniones", "portada"):
            with self.subTest(pagina=nombre):
                respuesta = self.client.get(reverse(f"reservas:{nombre}"))
                self.assertContains(respuesta, "Lindo lugar")
                for dato in ("Pérez", "Perez", "2944765432", "944765432", "XY998877"):
                    self.assertNotContains(respuesta, dato)

    def test_el_promedio_es_el_de_las_publicadas_con_un_decimal(self):
        for puntaje in (5, 4, 4):
            self.opinion(puntaje=puntaje)
        self.opinion(puntaje=1, estado=Resena.OCULTA)        # no cuenta
        self.opinion(puntaje=1, estado=Resena.NUEVA)         # no cuenta
        resumen = servicios.resumen_de_opiniones()
        self.assertEqual(resumen["cantidad"], 3)
        self.assertEqual(resumen["promedio"], Decimal("4.3"))  # (5 + 4 + 4) / 3 = 4,33...
        self.assertEqual(self.client.get(reverse("reservas:opiniones")).context["resumen"], resumen)

    def test_sin_opiniones_el_promedio_es_none_y_las_paginas_andan(self):
        self.assertEqual(servicios.resumen_de_opiniones(), {"cantidad": 0, "promedio": None})
        self.assertEqual(self.client.get(reverse("reservas:opiniones")).status_code, 200)
        self.assertEqual(self.client.get(reverse("reservas:portada")).status_code, 200)


class RevisarOpinionTest(OpinionBase):
    """El Dueño publica u oculta; el puntaje y el texto no se tocan."""

    def setUp(self):
        super().setUp()
        self.resena = self.opinion(estado=Resena.NUEVA, puntaje=2, texto="Original")
        self.url_responder = reverse("reservas:revisar_opinion", args=[self.resena.pk])
        User.objects.get(username="recepcion").groups.add(Group.objects.get(name="Recepción"))
        User.objects.create_user("duenio", password=CLAVE).groups.add(Group.objects.get(name="Dueño"))

    def entrar(self):
        """Revisar y responder son del Dueño (decisión del dueño del proyecto)."""
        self.client.login(username="duenio", password=CLAVE)

    def test_recepcion_no_puede_revisar_y_no_cambia_nada(self):
        self.client.login(username="recepcion", password=CLAVE)
        for url in (reverse("reservas:revisar_opiniones"), self.url_responder):
            for metodo in ("get", "post"):
                with self.subTest(url=url, metodo=metodo):
                    respuesta = getattr(self.client, metodo)(url, {"estado": Resena.PUBLICADA} if metodo == "post" else {})
                    self.assertEqual(respuesta.status_code, 403)
        self.resena.refresh_from_db()
        self.assertEqual(self.resena.estado, Resena.NUEVA)

    def test_sin_login_revisar_y_responder_mandan_al_login(self):
        for url in (reverse("reservas:revisar_opiniones"), self.url_responder):
            for metodo in ("get", "post"):
                with self.subTest(url=url, metodo=metodo):
                    respuesta = getattr(self.client, metodo)(url)
                    self.assertEqual(respuesta.status_code, 302)
                    self.assertTrue(respuesta["Location"].startswith(reverse(settings.LOGIN_URL)))

    def test_publicar_no_cambia_puntaje_ni_texto(self):
        self.entrar()
        respuesta = self.client.post(self.url_responder, {"estado": Resena.PUBLICADA, "puntaje": 5, "texto": "Cambiado"})
        self.assertRedirects(respuesta, reverse("reservas:revisar_opiniones"))
        self.resena.refresh_from_db()
        self.assertEqual(self.resena.estado, Resena.PUBLICADA)
        self.assertEqual((self.resena.puntaje, self.resena.texto), (2, "Original"))

    def test_ocultar_la_saca_de_la_pagina_publica(self):
        self.entrar()
        self.client.post(self.url_responder, {"estado": Resena.PUBLICADA})
        self.assertContains(self.client.get(reverse("reservas:opiniones")), "Original")
        self.client.post(self.url_responder, {"estado": Resena.OCULTA})
        self.assertNotContains(self.client.get(reverse("reservas:opiniones")), "Original")

    def test_el_estado_nueva_no_se_puede_elegir_a_mano(self):
        self.entrar()
        self.client.post(self.url_responder, {"estado": Resena.NUEVA})
        self.resena.refresh_from_db()
        self.assertEqual(self.resena.estado, Resena.NUEVA)
        with self.assertRaises(ValidationError):
            servicios.revisar_opinion(self.resena, Resena.NUEVA)


class EnlaceDeOpinionEnLasFichasTest(OpinionBase):
    """detalle_reserva y estado_pedido ofrecen el enlace solo cuando corresponde."""

    def setUp(self):
        super().setUp()
        self.entrar()

    def enlace_en_la_ficha(self, estadia):
        return self.client.get(reverse("reservas:detalle_reserva", args=[estadia.pk])).context["enlace_opinion"]

    def enlace_en_el_pedido(self, estadia):
        pedido = self.pedido()
        Pedido.objects.filter(pk=pedido.pk).update(estado=Pedido.ACEPTADO, reserva=estadia)
        return Client().get(Pedido.objects.get(pk=pedido.pk).get_absolute_url()).context["enlace_opinion"]

    def test_la_ficha_de_una_estadia_terminada_trae_el_enlace_completo(self):
        estadia = self.terminada()
        enlace = self.enlace_en_la_ficha(estadia)
        self.assertTrue(enlace.startswith("http://testserver/opinar/"))
        self.assertEqual(servicios.reserva_del_enlace(sacar_token(enlace)), estadia)

    def test_la_ficha_sin_terminar_no_trae_enlace(self):
        self.assertIsNone(self.enlace_en_la_ficha(self.sin_terminar()))

    def test_la_ficha_que_ya_opino_no_trae_enlace_y_muestra_la_opinion(self):
        estadia = self.terminada()
        resena = self.opinion(estadia=estadia)
        respuesta = self.client.get(reverse("reservas:detalle_reserva", args=[estadia.pk]))
        self.assertIsNone(respuesta.context["enlace_opinion"])
        self.assertEqual(respuesta.context["resena"], resena)

    def test_el_pedido_de_una_estadia_terminada_trae_el_enlace(self):
        self.assertIn("/opinar/", self.enlace_en_el_pedido(self.terminada()))


class CancelarReservaTest(Escenario):
    """Cancelar libera las fechas y conserva la reserva con sus pagos."""

    def test_cancelar_libera_las_fechas_y_conserva_los_pagos(self):
        reserva = self.reserva()
        servicios.registrar_pago(reserva, Decimal("500"), Reserva.EFECTIVO)
        servicios.cancelar_reserva(reserva)
        reserva.refresh_from_db()
        self.assertEqual((reserva.estado, reserva.pagado), (Reserva.CANCELADA, Decimal("500")))
        servicios.validar_disponibilidad(self.habitacion, self.ingreso, self.egreso)  # no lanza error

    def test_cancelar_dos_veces_es_error(self):
        reserva = servicios.cancelar_reserva(self.reserva())
        with self.assertRaises(ValidationError):
            servicios.cancelar_reserva(reserva)


class PantallaDePlataTest(CircuitoBase):
    """Cobrar, devolver y cambiar la forma de pago están en una sola pantalla."""

    def setUp(self):
        super().setUp()
        self.entrar()
        self.una = self.reserva(forma_pago=Reserva.TRANSFERENCIA)
        self.url = reverse("reservas:registrar_pago", args=[self.una.pk])

    def test_sin_pagos_se_puede_cobrar_pero_no_devolver(self):
        contexto = self.client.get(self.url).context
        self.assertEqual(contexto["form"]["monto"].value(), int(self.una.saldo))
        self.assertIsNone(contexto["form_devolver"])

    def test_con_todo_pago_solo_queda_devolver(self):
        servicios.registrar_pago(self.una, self.una.total, Reserva.TRANSFERENCIA)
        contexto = self.client.get(self.url).context
        self.assertIsNone(contexto["form"])
        self.assertIsNotNone(contexto["form_devolver"])

    def test_devolver_es_solo_por_post(self):
        self.assertEqual(self.client.get(reverse("reservas:registrar_devolucion", args=[self.una.pk])).status_code, 405)


# ---------------------------------------------------------------- eventos (D-116)

class OpcionesParaEventoTest(LugarBase):
    """Qué habitaciones se ofrecen: de la más barata a la más cara y distintas de verdad."""

    def setUp(self):
        super().setUp()
        # 6 + 6 + 4 + 4 + 2 + 2 = 24 plazas. Las chicas son las más baratas por persona
        self.habitaciones = self.armar((6, 9000), (6, 9000), (4, 4400), (4, 4400), (2, 2000), (2, 2000))

    def opciones(self, personas):
        return eventos.opciones_para_evento(self.ingreso, self.egreso, personas)

    def test_la_primera_es_la_mas_barata_y_van_subiendo_de_precio(self):
        opciones = self.opciones(12)
        totales = [o["total"] for o in opciones]
        self.assertGreater(len(opciones), 1)
        self.assertEqual(totales, sorted(totales))
        self.assertEqual(totales[0], Decimal("12800"))  # 4400 + 4400 + 2000 + 2000
        self.assertEqual(opciones[0]["etiqueta"], "La más barata")

    def test_en_cada_opcion_entran_todos(self):
        for opcion in self.opciones(12):
            with self.subTest(opcion=opcion["resumen"]):
                self.verificar(opcion, 12)

    def test_las_opciones_no_se_repiten_ni_tienen_una_habitacion_de_mas(self):
        opciones = self.opciones(12)
        resumenes = [o["resumen"] for o in opciones]
        self.assertEqual(len(resumenes), len(set(resumenes)))
        for opcion in opciones:
            with self.subTest(opcion=opcion["resumen"]):
                self.assertLess(opcion["sobran"], min(f["habitacion"].capacidad for f in opcion["filas"]))

    def test_tambien_ofrece_la_que_usa_menos_habitaciones(self):
        juntos = [o for o in self.opciones(12) if o["etiqueta"] == "Menos habitaciones"]
        self.assertEqual(len(juntos), 1)
        self.assertEqual(juntos[0]["resumen"], "2 para 6")

    def test_si_no_entran_no_hay_opciones_y_dice_cuantos_lugares_quedan(self):
        self.assertEqual(self.opciones(25), [])
        self.ocupar(self.habitaciones[0])
        self.assertEqual(eventos.lugares_libres(self.ingreso, self.egreso), 18)
        self.assertEqual(self.opciones(19), [])

    def test_no_se_puede_elegir_una_opcion_con_una_habitacion_que_se_ocupo(self):
        elegidas = [self.habitaciones[0].pk, self.habitaciones[1].pk]
        self.assertEqual(eventos.armar_opcion(self.ingreso, self.egreso, 12, elegidas)["total"], Decimal("18000"))
        self.ocupar(self.habitaciones[0])
        with self.assertRaises(ValidationError):
            eventos.armar_opcion(self.ingreso, self.egreso, 12, elegidas)

    def test_no_se_puede_elegir_una_opcion_donde_no_entran_todos(self):
        with self.assertRaises(ValidationError):
            eventos.armar_opcion(self.ingreso, self.egreso, 12, [self.habitaciones[0].pk])


class EventoBase(LugarBase):
    """Un cumpleaños de 8 personas en dos habitaciones de 4 ($ 4.000 y $ 2.000 la noche)."""

    def setUp(self):
        super().setUp()
        usar_carpetas_temporales(self)
        User.objects.create_user("recepcion", password=CLAVE)
        self.habitaciones = self.armar((4, 4000), (4, 2000), (4, 5000))

    def datos(self, **cambios):
        datos = {"huesped": None, "nombre": "Marcela Ríos", "telefono": "2944123456", "documento": "", "pais": "",
                 "tiene_alergias": False, "alergias": "", "forma_pago": Reserva.TRANSFERENCIA,
                 "pago": "24", "monto": None, "comprobante": None, "acompanantes": []}
        datos.update(cambios)
        return datos

    def evento(self, ingreso=None, egreso=None, personas=8, **cambios):
        return eventos.crear_evento(
            self.datos(**cambios), "Cumpleaños de 50 de Marcela", ingreso or self.ingreso, egreso or self.egreso,
            personas, [h.pk for h in self.habitaciones[:2]],
        )

    def vencer(self, evento):
        evento.reservas.update(vence_en=timezone.now() - timedelta(minutes=1))
        return Evento.objects.get(pk=evento.pk)


class EventoModeloTest(TestCase):
    """Validaciones del modelo Evento."""

    def armar(self, **cambios):
        hoy = timezone.localdate()
        datos = dict(nombre="Cumpleaños de Ana", titular=crear_huesped(), ingreso=hoy + timedelta(days=5),
                     egreso=hoy + timedelta(days=7), personas=26)
        datos.update(cambios)
        return Evento(**datos)

    def test_evento_valido_pasa_full_clean(self):
        self.armar().full_clean()

    def test_sin_nombre_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(nombre="   ").full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_para_una_sola_persona_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            self.armar(personas=1).full_clean()
        self.assertIn("personas", ctx.exception.message_dict)

    def test_cumple_las_mismas_reglas_de_fechas_que_una_reserva(self):
        hoy = timezone.localdate()
        with self.assertRaises(ValidationError) as ctx:
            self.armar(egreso=hoy + timedelta(days=5)).full_clean()
        self.assertIn("egreso", ctx.exception.message_dict)


class CrearEventoTest(EventoBase):
    """El alta: un titular, una reserva por habitación y el pago repartido. Todo o nada."""

    def test_crea_una_reserva_por_habitacion_a_nombre_del_titular(self):
        evento = self.evento()
        self.assertEqual(len(evento.activas), 2)
        self.assertEqual(sum(r.personas for r in evento.activas), 8)
        self.assertEqual({r.huesped for r in evento.activas}, {evento.titular})
        self.assertEqual(evento.total, Decimal("6000"))
        self.assertEqual(evento.estado, "pendiente")

    def test_ya_pago_todo_queda_confirmado_y_sin_saldo(self):
        evento = self.evento(pago="ahora")
        self.assertEqual((evento.estado, evento.saldo), ("confirmada", 0))

    def test_si_un_nombre_no_entra_no_se_guarda_nada(self):
        personas = [{"nombre": f"Persona Número{'x' * n}", "documento": ""} for n in range(1, 9)]  # 8 + el titular
        with self.assertRaises(ValidationError):
            self.evento(acompanantes=personas)
        self.assertEqual((Evento.objects.count(), Reserva.objects.count(), Acompanante.objects.count()), (0, 0, 0))
        self.assertFalse(Huesped.objects.filter(nombre="Marcela Ríos").exists())

    def test_si_una_habitacion_se_ocupo_no_se_guarda_nada(self):
        self.ocupar(self.habitaciones[0])
        with self.assertRaises(ValidationError):
            self.evento()
        self.assertEqual(Evento.objects.count(), 0)
        self.assertEqual(Reserva.objects.count(), 1)

    def test_el_evento_ocupa_sus_habitaciones(self):
        self.evento()
        with self.assertRaises(ValidationError):
            servicios.crear_reserva(self.huesped, self.habitaciones[0], self.ingreso, self.egreso, 2)


class PlataDelEventoTest(EventoBase):
    """Una sola seña confirma todas las habitaciones."""

    def test_una_seña_se_reparte_en_proporcion_y_confirma_todo(self):
        evento = eventos.registrar_pago(self.evento(), Decimal("3000"), Reserva.EFECTIVO)
        self.assertEqual([r.pagado for r in evento.activas], [Decimal("2000"), Decimal("1000")])
        self.assertEqual((evento.estado, evento.saldo), ("confirmada", Decimal("3000")))

    def test_un_monto_que_no_da_justo_se_reparte_sin_perder_un_peso(self):
        evento = eventos.registrar_pago(self.evento(), Decimal("1000.50"), Reserva.EFECTIVO)
        self.assertEqual(evento.pagado, Decimal("1000.50"))
        evento = eventos.registrar_pago(evento, evento.saldo, Reserva.TRANSFERENCIA)
        self.assertEqual(evento.saldo, 0)

    def test_no_se_puede_cobrar_mas_que_el_saldo_ni_cero(self):
        evento = self.evento()
        for monto in (Decimal("6001"), Decimal("0"), None):
            with self.subTest(monto=monto), self.assertRaises(ValidationError):
                eventos.registrar_pago(evento, monto, Reserva.EFECTIVO)
        self.assertEqual(Pago.objects.count(), 0)

    def test_el_comprobante_queda_una_sola_vez(self):
        evento = eventos.registrar_pago(self.evento(), Decimal("3000"), Reserva.TRANSFERENCIA, archivo_de("PNG", "c.png"))
        con_archivo = [p for p in Pago.objects.filter(reserva__evento=evento) if p.comprobante]
        self.assertEqual(len(con_archivo), 1)

    def test_se_devuelve_hasta_lo_cobrado(self):
        evento = eventos.registrar_pago(self.evento(), Decimal("3000"), Reserva.EFECTIVO)
        with self.assertRaises(ValidationError):
            eventos.registrar_devolucion(evento, Decimal("3001"), Reserva.EFECTIVO)
        evento = eventos.registrar_devolucion(evento, Decimal("2500"), Reserva.EFECTIVO)
        self.assertEqual(evento.pagado, Decimal("500"))


class CircuitoDelEventoTest(EventoBase):
    """Cancelar, recuperar, llegada y salida de todas las habitaciones juntas."""

    def test_cancelar_libera_las_habitaciones_y_da_de_baja_al_titular(self):
        evento = eventos.cancelar_evento(self.evento())
        self.assertEqual(evento.estado, "cancelada")
        self.assertFalse(Huesped.objects.get(pk=evento.titular_id).activo)
        self.assertEqual(eventos.lugares_libres(self.ingreso, self.egreso), 12)

    def test_un_evento_cancelado_no_se_cancela_de_nuevo(self):
        evento = eventos.cancelar_evento(self.evento())
        with self.assertRaises(ValidationError):
            eventos.cancelar_evento(evento)

    def test_vencido_se_recupera_si_las_habitaciones_siguen_libres(self):
        evento = self.vencer(self.evento())
        self.assertEqual(evento.estado, "vencida")
        self.assertEqual(eventos.recuperar_evento(evento, 24).estado, "pendiente")

    def test_vencido_no_se_recupera_si_una_habitacion_se_ocupo(self):
        evento = self.vencer(self.evento())
        self.ocupar(self.habitaciones[1])
        with self.assertRaises(ValidationError):
            eventos.recuperar_evento(evento, 24)
        self.assertEqual(Evento.objects.get(pk=evento.pk).estado, "vencida")

    def test_el_que_no_vencio_no_se_recupera(self):
        with self.assertRaises(ValidationError):
            eventos.recuperar_evento(self.evento(), 24)

    def test_la_llegada_y_la_salida_se_marcan_todas_juntas(self):
        evento = self.evento(ingreso=self.hoy, egreso=self.hoy + timedelta(days=2), pago="ahora",
                             documento="30123456", pais="Argentina")
        self.assertEqual(eventos.registrar_llegada(evento), 2)
        self.assertEqual(eventos.registrar_salida(evento), 2)
        for funcion in (eventos.registrar_llegada, eventos.registrar_salida):  # ya no queda nada para marcar
            with self.subTest(funcion=funcion.__name__), self.assertRaises(ValidationError):
                funcion(evento)


# ---------------------------------------------------------------- nombres de quienes se alojan (D-117)

class AcompananteTest(EventoBase):
    """Nombre y apellido, y nunca más nombres que personas."""

    def setUp(self):
        super().setUp()
        self.reserva = servicios.crear_reserva(self.huesped, self.habitaciones[0], self.ingreso, self.egreso, 2)

    def test_con_nombre_y_apellido_es_valido_y_el_documento_puede_faltar(self):
        Acompanante(reserva=self.reserva, nombre="Luis Paz").full_clean()

    def test_el_documento_se_guarda_sin_puntos(self):
        acompanante = Acompanante(reserva=self.reserva, nombre="Luis Paz", documento="32.111.222")
        acompanante.full_clean()
        self.assertEqual(acompanante.documento, "32111222")

    def test_sin_apellido_es_invalido(self):
        with self.assertRaises(ValidationError) as ctx:
            Acompanante(reserva=self.reserva, nombre="Luis").full_clean()
        self.assertIn("nombre", ctx.exception.message_dict)

    def test_no_entran_mas_nombres_que_personas(self):
        Acompanante.objects.create(reserva=self.reserva, nombre="Luis Paz")  # son 2: el titular y Luis
        with self.assertRaises(ValidationError):
            Acompanante(reserva=self.reserva, nombre="Eva Sosa").full_clean()

    def test_no_se_achica_la_reserva_por_debajo_de_los_nombres_cargados(self):
        Acompanante.objects.create(reserva=self.reserva, nombre="Luis Paz")
        with self.assertRaises(ValidationError):
            servicios.mover_reserva(self.reserva, self.habitaciones[0], self.ingreso, self.egreso, 1)
        servicios.mover_reserva(self.reserva, self.habitaciones[0], self.ingreso, self.egreso, 3)


class CargarRespuestaTest(EventoBase):
    """Pegar la respuesta del huésped completa al titular y ubica al resto."""

    def setUp(self):
        super().setUp()
        self.ev = self.evento()

    def pegar(self, texto):
        self.ev = Evento.objects.get(pk=self.ev.pk)
        return eventos.cargar_respuesta(self.ev.activas, leer_respuesta(texto))

    def test_completa_al_titular_y_reparte_a_los_demas_por_habitacion(self):
        resultado = self.pegar(
            "Nombre: Marcela Ríos\nDNI: 20.333.444\nPaís: Argentina\nAcompañantes:\n"
            "Ana Ruiz 30111222\nLuis Paz\nEva Sosa\nJuan Gil"
        )
        self.assertEqual((resultado["cargadas"], resultado["titular"]), (4, True))
        titular = Huesped.objects.get(pk=self.ev.titular_id)
        self.assertEqual((titular.documento, titular.pais), ("20333444", "Argentina"))
        # En la primera duerme el titular: entran 3 más y el cuarto pasa a la segunda
        self.assertEqual([r.acompanantes.count() for r in self.ev.reservas.order_by("pk")], [3, 1])

    def test_pegar_dos_veces_no_repite_y_suma_el_documento_que_faltaba(self):
        self.pegar("Ana Ruiz\nLuis Paz")
        self.assertEqual(self.pegar("Ana Ruiz 30111222\nLuis Paz")["cargadas"], 1)
        self.assertEqual(Acompanante.objects.count(), 2)
        self.assertEqual(Acompanante.objects.get(nombre="Ana Ruiz").documento, "30111222")

    def test_los_que_no_entran_se_avisan_y_los_demas_quedan(self):
        nombres = ["Ana", "Luis", "Eva", "Juan", "Rosa", "Pablo", "Nora", "Hugo"]
        resultado = self.pegar("\n".join(f"{n} Gómez" for n in nombres))
        self.assertEqual(resultado["cargadas"], 7)
        self.assertEqual(resultado["no_entran"], ["Hugo Gómez"])

    def test_el_titular_no_cuenta_como_acompanante(self):
        self.pegar("Marcela Ríos 20333444\nAna Ruiz")
        self.assertEqual([a.nombre for a in Acompanante.objects.all()], ["Ana Ruiz"])
        self.assertEqual(Huesped.objects.get(pk=self.ev.titular_id).documento, "20333444")

    def test_si_contesta_otra_persona_no_pisa_al_titular(self):
        self.pegar("Nombre: Pedro Luna\nDNI: 28999000")
        self.assertIsNone(Huesped.objects.get(pk=self.ev.titular_id).documento)
        self.assertEqual(Acompanante.objects.get().documento, "28999000")


# ---------------------------------------------------------------- huéspedes que no pagaron (D-118)

class BajaAutomaticaTest(Escenario):
    """Si la reserva se cae y era la única, el huésped queda de baja; si vuelve a valer, se reactiva."""

    def activo(self):
        return Huesped.objects.get(pk=self.huesped.pk).activo

    def test_cancelar_la_unica_reserva_lo_da_de_baja(self):
        servicios.cancelar_reserva(self.reserva())
        self.assertFalse(self.activo())

    def test_con_otra_reserva_confirmada_sigue_activo(self):
        self.reserva(habitacion=crear_habitacion(numero=9))
        servicios.cancelar_reserva(self.reserva())
        self.assertTrue(self.activo())

    def test_si_vence_el_plazo_queda_de_baja(self):
        self.vencer(self.reserva(horas=2))
        servicios.dar_de_baja_a_quienes_no_pagaron()
        self.assertFalse(self.activo())

    def test_si_el_plazo_no_vencio_sigue_activo(self):
        self.reserva(horas=2)
        servicios.dar_de_baja_a_quienes_no_pagaron()
        self.assertTrue(self.activo())

    def test_un_vencimiento_se_revisa_una_sola_vez(self):
        self.vencer(self.reserva(horas=2))
        servicios.dar_de_baja_a_quienes_no_pagaron()
        Huesped.objects.get(pk=self.huesped.pk).reactivar()  # en recepción lo reactivan a mano
        servicios.dar_de_baja_a_quienes_no_pagaron()
        self.assertTrue(self.activo())

    def test_recuperar_la_reserva_o_cobrarla_tarde_lo_reactiva(self):
        reserva = self.vencer(self.reserva(horas=2))
        servicios.dar_de_baja_a_quienes_no_pagaron()
        servicios.recuperar_reserva(reserva, 2)
        self.assertTrue(self.activo())
        self.vencer(reserva)
        servicios.dar_de_baja_a_quienes_no_pagaron()
        self.assertFalse(self.activo())
        servicios.registrar_pago(reserva, Decimal("500"), Reserva.EFECTIVO)
        self.assertTrue(self.activo())

    def test_se_revisa_solo_al_abrir_hoy(self):
        User.objects.create_user("recepcion", password=CLAVE)
        self.client.login(username="recepcion", password=CLAVE)
        self.vencer(self.reserva(horas=2))
        self.client.get(reverse("reservas:panel"))
        self.assertFalse(self.activo())


# ---------------------------------------------------------------- pantallas de eventos y de nombres

class EventosVistasTest(EventoBase):
    """El recorrido completo, como lo hace quien atiende."""

    def setUp(self):
        super().setUp()
        self.client.login(username="recepcion", password=CLAVE)

    def url_nuevo(self, habitaciones=None, **cambios):
        datos = {"nombre": "Egresados", "ingreso": self.ingreso.isoformat(), "egreso": self.egreso.isoformat(),
                 "personas": 8}
        datos.update(cambios)
        if habitaciones:
            datos["habitaciones"] = "-".join(str(h.pk) for h in habitaciones)
        return reverse("reservas:crear_evento") + "?" + urlencode(datos)

    def formulario(self, **cambios):
        datos = {"primera_vez": "si", "nombre": "Marcela Ríos", "telefono": "2944123456",
                 "forma_pago": Reserva.TRANSFERENCIA, "pago": "24"}
        datos.update(cambios)
        return datos

    def test_todas_las_pantallas_piden_login(self):
        evento = self.evento()
        self.client.logout()
        rutas = [("listar_eventos", []), ("crear_evento", [])] + [(n, [evento.pk]) for n in (
            "detalle_evento", "lista_del_evento", "cargar_invitados", "pagar_evento", "devolver_evento",
            "cancelar_evento", "recuperar_evento", "marcar_evento")]
        for nombre, argumentos in rutas:
            for metodo in ("get", "post"):
                with self.subTest(url=nombre, metodo=metodo):
                    respuesta = getattr(self.client, metodo)(reverse(f"reservas:{nombre}", args=argumentos))
                    self.assertEqual(respuesta.status_code, 302)
                    self.assertTrue(respuesta["Location"].startswith(reverse(settings.LOGIN_URL)))

    def test_el_paso_2_muestra_las_opciones(self):
        respuesta = self.client.get(self.url_nuevo())
        self.assertEqual(respuesta.context["paso"], 2)
        self.assertEqual(respuesta.context["opciones"][0]["total"], Decimal("6000"))
        self.assertContains(respuesta, "Elegir esta")

    def test_si_no_entran_ofrece_otras_fechas(self):
        self.ocupar(self.habitaciones[0])
        self.ocupar(self.habitaciones[1])
        respuesta = self.client.get(self.url_nuevo())
        self.assertEqual(respuesta.context["opciones"], [])
        self.assertEqual(respuesta.context["lugares"], 4)
        self.assertTrue(respuesta.context["otras_fechas"])

    def test_fechas_al_reves_dan_error_y_no_avanzan(self):
        respuesta = self.client.get(self.url_nuevo(egreso=self.ingreso.isoformat()))
        self.assertEqual(respuesta.context["paso"], 1)
        self.assertTrue(respuesta.context["busqueda"].errors)

    def test_el_paso_3_guarda_el_evento_con_sus_nombres(self):
        respuesta = self.client.post(
            self.url_nuevo(self.habitaciones[:2]), self.formulario(acompanantes="Ana Ruiz 30111222\nLuis Paz"))
        evento = Evento.objects.get()
        self.assertRedirects(respuesta, evento.get_absolute_url())
        self.assertEqual((evento.nombre, evento.nombres_cargados), ("Egresados", 3))

    def test_el_boton_leer_llena_el_formulario_y_no_guarda(self):
        respuesta = self.client.post(self.url_nuevo(self.habitaciones[:2]), {
            "leer": "1", "texto": "Nombre: Marcela Ríos\nDNI: 20333444\nAcompañantes:\nAna Ruiz 30111222"})
        self.assertEqual(respuesta.status_code, 200)
        self.assertContains(respuesta, 'value="20333444"')
        self.assertContains(respuesta, "Ana Ruiz 30111222")
        self.assertEqual(Evento.objects.count(), 0)

    def test_un_nombre_sin_apellido_no_se_guarda_y_dice_cual_es(self):
        respuesta = self.client.post(self.url_nuevo(self.habitaciones[:2]), self.formulario(acompanantes="Pedro"))
        self.assertContains(respuesta, "Pedro")
        self.assertIn("acompanantes", respuesta.context["form"].errors)
        self.assertEqual(Evento.objects.count(), 0)

    def test_la_ficha_la_lista_y_el_listado_muestran_el_evento(self):
        evento = self.evento(acompanantes=[{"nombre": "Ana Ruiz", "documento": "30111222"}])
        for url in (evento.get_absolute_url(), reverse("reservas:lista_del_evento", args=[evento.pk])):
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), "Ana Ruiz")
        self.assertContains(self.client.get(reverse("reservas:listar_eventos")), evento.nombre)

    def test_pegar_la_lista_en_la_ficha_carga_los_nombres(self):
        evento = self.evento()
        self.client.post(reverse("reservas:cargar_invitados", args=[evento.pk]), {"texto": "Ana Ruiz\nLuis Paz"})
        self.assertEqual(Acompanante.objects.filter(reserva__evento=evento).count(), 2)

    def test_pagar_devolver_y_cancelar_desde_la_pantalla(self):
        evento = self.evento()
        self.client.post(reverse("reservas:pagar_evento", args=[evento.pk]), {"monto": "3000", "medio": Reserva.EFECTIVO})
        self.assertEqual(Evento.objects.get().estado, "confirmada")
        self.client.post(reverse("reservas:devolver_evento", args=[evento.pk]), {"monto": "1000", "medio": Reserva.EFECTIVO})
        self.assertEqual(Evento.objects.get().pagado, Decimal("2000"))
        url = reverse("reservas:cancelar_evento", args=[evento.pk])
        self.client.get(url)  # confirmar por GET no cambia nada
        self.assertEqual(Evento.objects.get().estado, "confirmada")
        respuesta = self.client.post(url, follow=True)
        self.assertEqual(Evento.objects.get().estado, "cancelada")
        self.assertContains(respuesta, "quedó de baja")

    def test_la_llegada_pide_primero_los_datos_del_titular(self):
        evento = self.evento(ingreso=self.hoy, egreso=self.hoy + timedelta(days=1), pago="ahora")
        respuesta = self.client.post(reverse("reservas:marcar_evento", args=[evento.pk]), {"marca": "llegada"})
        self.assertIn(reverse("huespedes:editar_huesped", args=[evento.titular_id]), respuesta["Location"])
        self.assertFalse(Reserva.objects.filter(llegada__isnull=False).exists())


class NombresEnLaReservaTest(CircuitoBase):
    """Los nombres en una reserva común: al crearla, pegando la respuesta o de a uno."""

    def setUp(self):
        super().setUp()
        self.entrar()
        self.r = self.reserva(personas=3)

    def url_personas(self):
        return reverse("reservas:cargar_acompanantes", args=[self.r.pk])

    def test_pegar_la_respuesta_carga_los_nombres(self):
        self.client.post(self.url_personas(), {"texto": "Ana Ruiz 30111222\nLuis Paz"})
        self.assertEqual([a.nombre for a in self.r.acompanantes.all()], ["Ana Ruiz", "Luis Paz"])

    def test_cargar_editar_y_quitar_a_una_persona(self):
        self.client.post(self.url_personas(), {"nombre": "Ana Ruiz", "documento": ""})
        persona = Acompanante.objects.get()
        self.client.post(reverse("reservas:editar_acompanante", args=[persona.pk]),
                         {"nombre": "Ana Ruiz", "documento": "30.111.222"})
        persona.refresh_from_db()
        self.assertEqual(persona.documento, "30111222")
        url = reverse("reservas:quitar_acompanante", args=[persona.pk])
        self.client.get(url)
        self.assertEqual(Acompanante.objects.count(), 1)
        self.client.post(url)
        self.assertEqual(Acompanante.objects.count(), 0)

    def test_las_pantallas_de_personas_piden_login(self):
        persona = Acompanante.objects.create(reserva=self.r, nombre="Ana Ruiz")
        self.client.logout()
        for url in (self.url_personas(), reverse("reservas:editar_acompanante", args=[persona.pk]),
                    reverse("reservas:quitar_acompanante", args=[persona.pk])):
            with self.subTest(url=url):
                self.assertTrue(self.client.post(url)["Location"].startswith(reverse(settings.LOGIN_URL)))
        self.assertEqual(Acompanante.objects.count(), 1)

    def test_nueva_reserva_no_acepta_mas_nombres_que_personas(self):
        datos = {"primera_vez": "si", "nombre": "Marco Rossi", "telefono": "2944123456",
                 "forma_pago": Reserva.EFECTIVO, "pago": "24"}
        dos = {**datos, "acompanantes": "Ana Ruiz\nLuis Paz"}
        self.assertFalse(DatosReservaForm(dos, personas=2).is_valid())
        self.assertTrue(DatosReservaForm(dos, personas=3).is_valid())

    def test_la_ficha_para_firmar_trae_los_nombres_y_renglones_para_los_que_faltan(self):
        Acompanante.objects.create(reserva=self.r, nombre="Ana Ruiz")
        respuesta = self.client.get(reverse("reservas:ficha_para_firmar", args=[self.r.pk]))
        self.assertContains(respuesta, "Ana Ruiz")
        self.assertEqual(len(respuesta.context["renglones_vacios"]), 1)


class ProteccionCsrfTest(CircuitoBase):
    """Un formulario enviado desde otra página (sin el token) se rechaza y no cambia nada."""

    def test_cancelar_sin_token_da_403(self):
        reserva = self.reserva()
        cliente = Client(enforce_csrf_checks=True)
        cliente.login(username="recepcion", password=CLAVE)
        respuesta = cliente.post(reverse("reservas:cancelar_reserva", args=[reserva.pk]))
        self.assertEqual(respuesta.status_code, 403)
        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.CONFIRMADA)

    def test_el_pedido_publico_sin_token_da_403(self):
        respuesta = Client(enforce_csrf_checks=True).post(self.url_pedir(), self.datos_pedido())
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(Pedido.objects.count(), 0)
