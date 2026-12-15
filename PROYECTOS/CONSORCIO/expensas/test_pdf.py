import re
from decimal import Decimal
from urllib.parse import urlsplit

from django.urls import reverse
from django.utils import timezone
from reportlab.platypus import Paragraph, Table

from portal.views import MiExpensaPdfView
from consorcio.permisos import SoloPortalMixin

from . import pdf, servicios
from .models import Expensa, Gasto, ItemExpensa
from .test_pantallas_gastos import HTML_PELIGROSO, RolesTestCase
from .test_periodos_en_html import leer

DESCRIPCION_LARGA = 'X' * 200                    # 200 caracteres sin un solo espacio


def texto_del_pdf(contenido):
    """
    El texto de un PDF generado SIN compresión: junta lo que ReportLab escribe con
    "(...) Tj". Los caracteres no ASCII vienen como octal (\\363 = ó, en cp1252).
    Con compresión no sirve: el texto está comprimido y no se ve en los bytes.
    """
    def decodificar(crudo):
        escapes = {b'n': b'\n', b'r': b'\r', b't': b'\t', b'(': b'(', b')': b')', b'\\': b'\\'}
        return re.sub(
            rb'\\([0-7]{1,3}|.)',
            lambda m: bytes([int(m.group(1), 8)]) if m.group(1).isdigit() else escapes.get(m.group(1), m.group(1)),
            crudo,
        ).decode('cp1252')
    return ''.join(decodificar(m) for m in re.findall(rb'\(((?:\\.|[^\\)])*)\) Tj', contenido))


def paginas(contenido):
    return len(re.findall(rb'/Type /Page[\s/>]', contenido))


def sin_comprimir(expensa):
    return pdf.pdf_de_expensa(expensa, servicios.detalle_de_expensa(expensa), comprimir=False)


def renglones_desbordados(parrafo, ancho):
    """Renglones de un Paragraph que no entran en `ancho` (espacio sobrante negativo)."""
    parrafo.wrap(ancho, 10 ** 6)
    sobrantes = [getattr(r, 'extraSpace', None) if hasattr(r, 'extraSpace') else r[0]
                 for r in parrafo.blPara.lines]
    return [s for s in sobrantes if s < -0.01]


class FormatoTests(RolesTestCase):
    def test_numeros_con_formato_argentino(self):
        self.assertEqual(pdf.numero(Decimal('1234567.8')), '1.234.567,80')
        self.assertEqual(pdf.numero(Decimal('0')), '0,00')
        self.assertEqual(pdf.pesos(Decimal('999.5')), '$ 999,50')

    def test_nombre_de_archivo_lo_arma_el_servidor(self):
        self.assertEqual(pdf.nombre_de_archivo(self.con_detalle), 'expensa-2026-03-1-a.pdf')


class ContenidoPdfTests(RolesTestCase):
    """Todos con el PDF sin comprimir: primero se ve que SÍ está lo esperado."""

    def test_la_compresion_esconde_el_texto(self):
        # Por qué los tests de contenido usan comprimir=False.
        comprimido = pdf.pdf_de_expensa(self.con_detalle, servicios.detalle_de_expensa(self.con_detalle))
        self.assertTrue(comprimido.startswith(b'%PDF'))
        # ("Consorcio Sur" no sirve de control: está en los metadatos, que no se comprimen.)
        self.assertNotIn(b'Concepto', comprimido)
        self.assertIn(b'(Concepto) Tj', sin_comprimir(self.con_detalle))

    def test_con_detalle_impaga(self):
        texto = texto_del_pdf(sin_comprimir(self.con_detalle))
        for esperado in ('Consorcio Sur', 'Período: 03/2026', 'Unidad: 1° A', 'Porcentaje aplicado: 33,33%',
                         'Concepto', 'Total del edificio', 'Paga la unidad', 'Agua', '$ 1.000,01',
                         f'$ {pdf.numero(self.con_detalle.monto)}', 'Estado: Impaga'):
            with self.subTest(esperado=esperado):
                self.assertIn(esperado, texto)
        self.assertNotIn('Fecha de pago', texto)

    def test_la_descripcion_con_etiquetas_sale_como_texto(self):
        texto = texto_del_pdf(sin_comprimir(self.con_detalle))
        self.assertIn(f'Otros — {HTML_PELIGROSO}', texto)        # tal cual, sin interpretarla

    def test_no_incluye_datos_personales_ni_de_otras_unidades(self):
        contenido = sin_comprimir(self.con_detalle)
        texto = texto_del_pdf(contenido)
        crudo = contenido.decode('latin-1')                        # todo el archivo, metadatos incluidos
        self.assertIn('1° A', texto)                              # el control: sí lee el texto...
        self.assertIn('Expensa 03/2026', crudo)                   # ...y los metadatos
        for prohibido in ('30111222', 'ana@mail.com', 'Ana Garc',     # titular
                          '33444555', 'gaston@mail.com', '221 555-0101', 'Gast',  # inquilino
                          '28333444', 'beto@mail.com', 'Beto', '7° Z', '777,00'):  # otra unidad
            with self.subTest(prohibido=prohibido):
                self.assertNotIn(prohibido, texto)
                self.assertNotIn(prohibido, crudo)

    def test_pagada_muestra_estado_y_fecha(self):
        servicios.registrar_pago(self.con_detalle)
        texto = texto_del_pdf(sin_comprimir(self.con_detalle))
        self.assertIn('Estado: Pagada', texto)
        self.assertIn(f"Fecha de pago: {timezone.localdate().strftime('%d/%m/%Y')}", texto)

    def test_estado_arriba_y_con_color(self):
        # Rojo oscuro #8b1a1a = (.545098, .101961, .101961); verde oscuro #1b5e20.
        rojo, verde = b'.545098 .101961 .101961 rg', b'.105882 .368627 .12549 rg'
        impaga = sin_comprimir(self.con_detalle)
        texto = texto_del_pdf(impaga)
        self.assertLess(texto.index('Estado: Impaga'), texto.index('Concepto'))   # antes de la tabla
        self.assertLess(texto.index('Unidad: 1° A'), texto.index('Estado: Impaga'))
        self.assertIn(rojo, impaga)
        self.assertNotIn(verde, impaga)

        servicios.registrar_pago(self.con_detalle)
        pagada = sin_comprimir(self.con_detalle)
        texto = texto_del_pdf(pagada)
        self.assertLess(texto.index('Fecha de pago'), texto.index('Concepto'))
        self.assertIn(verde, pagada)
        self.assertNotIn(rojo, pagada)

    def test_sin_detalle_solo_texto_total_y_estado(self):
        texto = texto_del_pdf(sin_comprimir(self.manual))
        self.assertIn('Esta expensa no tiene detalle de gastos', texto)
        self.assertIn('Total: $ 777,00', texto)
        self.assertIn('Estado: Impaga', texto)
        self.assertNotIn('Porcentaje', texto)
        self.assertNotIn('Concepto', texto)

    def test_anio_sin_separador_de_miles(self):
        expensa = Expensa.objects.create(unidad=self.u_ana, mes=1, anio=2027, monto=Decimal('1234.56'))
        texto = texto_del_pdf(sin_comprimir(expensa))
        self.assertIn('Período: 01/2027', texto)
        self.assertIn('Expensa 01/2027', texto)                    # pie de página
        self.assertNotIn('2.027', texto)
        self.assertIn('$ 1.234,56', texto)
        self.assertEqual(pdf.nombre_de_archivo(expensa), 'expensa-2027-01-1-a.pdf')


class MuchosGastosTests(RolesTestCase):
    """60 gastos (varias páginas), uno de 200 caracteres sin espacios y uno con tildes, ñ y °."""

    def setUp(self):
        super().setUp()
        Gasto.objects.create(mes=5, anio=2026, categoria='otros', monto=Decimal('99999999.99'),
                             descripcion=DESCRIPCION_LARGA)
        Gasto.objects.create(mes=5, anio=2026, categoria='otros', monto=Decimal('1234.56'),
                             descripcion='Señalización del 1° piso: cañería, portón y ascensor')
        for numero in range(58):
            Gasto.objects.create(mes=5, anio=2026, categoria='mantenimiento', monto=Decimal('100.01') + numero,
                                 descripcion=f'Trabajo número {numero} en el edificio, con una descripción algo larga')
        servicios.generar_expensas_del_mes(5, 2026)
        self.expensa = self.u_ana.expensas.get(mes=5)

    def test_varias_paginas_con_el_encabezado_repetido(self):
        contenido = sin_comprimir(self.expensa)
        texto = texto_del_pdf(contenido)
        cantidad = paginas(contenido)
        self.assertGreaterEqual(cantidad, 2)
        self.assertEqual(texto.count('Total del edificio'), cantidad)   # una vez por hoja
        self.assertIn(f'Página {cantidad}', texto)
        self.assertEqual(texto.count('Trabajo número'), 58)              # no se perdió ninguna fila

    def test_tildes_enie_y_grado(self):
        self.assertIn('Otros — Señalización del 1° piso: cañería, portón y ascensor',
                      texto_del_pdf(sin_comprimir(self.expensa)))

    def test_nada_se_sale_de_la_tabla(self):
        contenido = pdf.armar_contenido(self.expensa, servicios.detalle_de_expensa(self.expensa))
        tabla = next(bloque for bloque in contenido if isinstance(bloque, Table))
        self.assertLessEqual(tabla.wrap(pdf.ANCHO_UTIL, 10 ** 6)[0], pdf.ANCHO_UTIL + 0.01)
        relleno = 12                                                   # 6 pt de cada lado (por defecto)
        revisadas = 0
        for fila in tabla._cellvalues:
            for celda, ancho in zip(fila, pdf.ANCHOS_COLUMNAS):
                # ReportLab guarda cada celda como una tupla de bloques: acá, un Paragraph.
                (parrafo,) = celda
                with self.subTest(celda=parrafo.text[:30]):
                    self.assertEqual(renglones_desbordados(parrafo, ancho - relleno), [])
                revisadas += 1
        self.assertEqual(revisadas, 62 * 3)                            # encabezado + 60 + total
        for bloque in contenido:
            if isinstance(bloque, Paragraph):
                self.assertEqual(renglones_desbordados(bloque, pdf.ANCHO_UTIL), [])

    def test_la_descripcion_larga_esta_completa(self):
        texto = texto_del_pdf(sin_comprimir(self.expensa))
        self.assertEqual(texto.count('X'), 200)                       # partida en renglones, pero entera


class PermisosPdfTests(RolesTestCase):
    def url_portal(self, expensa=None):
        return reverse('portal:mi_expensa_pdf', args=[(expensa or self.con_detalle).pk])

    def url_admin(self, expensa=None):
        return reverse('expensas:pdf', args=[(expensa or self.con_detalle).pk])

    def como(self, usuario, url):
        self.client.logout()
        if usuario is not None:
            self.client.force_login(usuario)
        return self.client.get(url)

    def test_portal_con_los_seis_roles(self):
        url = self.url_portal()                                   # expensa del 1° A (de Ana)
        login = f"{reverse('login')}?next={url}"
        self.assertRedirects(self.como(None, url), login)                       # anónimo
        self.assertEqual(self.como(self.user_ana, url).status_code, 200)        # titular
        self.assertEqual(self.como(self.user_beto, url).status_code, 404)       # otro propietario
        self.assertEqual(self.como(self.user_gaston, url).status_code, 200)     # inquilino activo
        self.assertRedirects(self.como(self.user_hugo, url), login)             # inquilino dado de baja
        self.assertEqual(self.como(self.staff, url).status_code, 403)           # staff: no es del portal

    def test_portal_propia_sin_detalle(self):
        self.assertEqual(self.como(self.user_beto, self.url_portal(self.manual)).status_code, 200)
        self.assertEqual(self.como(self.user_gaston, self.url_portal(self.manual)).status_code, 404)

    def test_inquilino_desactivado_sin_desactivar_el_usuario(self):
        self.user_gaston.inquilinos.update(activo=False)         # el usuario sigue activo
        self.assertEqual(self.como(self.user_gaston, self.url_portal()).status_code, 403)

    def test_administracion_con_los_seis_roles(self):
        url = self.url_admin()
        login = f"{reverse('login')}?next={url}"
        self.assertRedirects(self.como(None, url), login)
        for vecino in (self.user_ana, self.user_beto, self.user_gaston):
            with self.subTest(usuario=vecino.username):
                self.assertEqual(self.como(vecino, url).status_code, 403)
        self.assertRedirects(self.como(self.user_hugo, url), login)
        self.assertEqual(self.como(self.staff, url).status_code, 200)

    def test_el_del_portal_usa_solo_portal_mixin(self):
        self.assertTrue(issubclass(MiExpensaPdfView, SoloPortalMixin))

    def test_solo_get(self):
        self.assertEqual(self.como(self.user_ana, self.url_portal()).status_code, 200)
        self.assertEqual(self.client.post(self.url_portal()).status_code, 405)


class RespuestaPdfTests(RolesTestCase):
    def comprobar(self, respuesta, archivo):
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'application/pdf')
        self.assertEqual(respuesta['Content-Disposition'], f'attachment; filename="{archivo}"')
        self.assertEqual(respuesta['Cache-Control'], 'private, no-store')
        self.assertTrue(respuesta.content.startswith(b'%PDF'))

    def test_headers_en_las_dos_rutas(self):
        self.client.force_login(self.user_ana)
        self.comprobar(self.client.get(reverse('portal:mi_expensa_pdf', args=[self.con_detalle.pk])),
                       'expensa-2026-03-1-a.pdf')
        self.client.force_login(self.staff)
        self.comprobar(self.client.get(reverse('expensas:pdf', args=[self.con_detalle.pk])),
                       'expensa-2026-03-1-a.pdf')

    def test_sin_detalle_tambien_descarga(self):
        self.client.force_login(self.staff)
        self.comprobar(self.client.get(reverse('expensas:pdf', args=[self.manual.pk])), 'expensa-2026-03-7-z.pdf')


class BotonDescargarPdfTests(RolesTestCase):
    """
    El link se saca del HTML renderizado y se sigue, como el navegador. La expensa es
    de 01/2027 y tiene id 1234: ni el año ni el id pueden salir como "2.027" o "1.234".
    """

    def setUp(self):
        super().setUp()
        self.expensa_2027 = Expensa.objects.create(pk=1234, unidad=self.u_ana, mes=1, anio=2027,
                                                   monto=Decimal('500.00'))
        ItemExpensa.objects.create(expensa=self.expensa_2027, categoria='agua', monto_gasto=Decimal('1500.15'),
                                   porcentaje=Decimal('33.33'), monto=Decimal('500.00'))

    def link_pdf(self, respuesta):
        enlaces = [href for href in leer(respuesta).links if urlsplit(href).path.endswith('/pdf/')]
        self.assertEqual(len(enlaces), 1)
        self.assertContains(respuesta, 'Descargar PDF')
        return enlaces[0]

    def descargar_desde(self, url_detalle):
        enlace = self.link_pdf(self.client.get(url_detalle))
        return enlace, self.client.get(enlace)

    def test_portal(self):
        self.client.force_login(self.user_gaston)
        enlace, respuesta = self.descargar_desde(reverse('portal:mi_expensa', args=[1234]))
        self.assertEqual(enlace, '/mi-cuenta/expensas/1234/pdf/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Disposition'], 'attachment; filename="expensa-2027-01-1-a.pdf"')

    def test_administracion(self):
        self.client.force_login(self.staff)
        enlace, respuesta = self.descargar_desde(reverse('expensas:detalle', args=[1234]))
        self.assertEqual(enlace, '/expensas/1234/pdf/')
        self.assertEqual(respuesta['Content-Disposition'], 'attachment; filename="expensa-2027-01-1-a.pdf"')

    def test_tambien_en_una_expensa_sin_detalle(self):
        self.client.force_login(self.staff)
        _, respuesta = self.descargar_desde(reverse('expensas:detalle', args=[self.manual.pk]))
        self.assertEqual(respuesta.status_code, 200)
        self.client.force_login(self.user_beto)
        _, respuesta = self.descargar_desde(reverse('portal:mi_expensa', args=[self.manual.pk]))
        self.assertEqual(respuesta.status_code, 200)
