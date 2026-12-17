"""
Con USE_THOUSAND_SEPARATOR, {{ anio }} se dibuja "2.027": en un campo oculto o en
un link ?anio= eso rompe el período. Estos tests NO arman el POST ni la URL a
mano: los sacan del HTML renderizado, como haría el navegador.
"""
from decimal import Decimal
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from propietarios.models import Propietario
from unidades.models import Unidad

from . import servicios
from .models import Expensa, Gasto


class LectorHTML(HTMLParser):
    """Junta los links (href) y los campos de cada <form method="post">."""

    def __init__(self):
        super().__init__()
        self.links = []
        self.forms_post = []
        self.form_actual = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == 'a' and attrs.get('href'):
            self.links.append(attrs['href'])
        elif tag == 'form' and attrs.get('method', '').lower() == 'post':
            self.form_actual = {}
            self.forms_post.append(self.form_actual)
        elif tag == 'input' and self.form_actual is not None and attrs.get('name'):
            self.form_actual[attrs['name']] = attrs.get('value', '')

    def handle_endtag(self, tag):
        if tag == 'form':
            self.form_actual = None


def leer(respuesta):
    lector = LectorHTML()
    lector.feed(respuesta.content.decode())
    return lector


def link_a(respuesta, ruta):
    """
    El primer link de la página a esa ruta QUE LLEVA PERÍODO (?mes=&anio=).
    (El del menú lateral va a la misma ruta sin período: ese no sirve.)
    """
    return next(
        href for href in leer(respuesta).links
        if urlsplit(href).path == ruta and 'anio' in parse_qs(urlsplit(href).query)
    )


def periodo_del_link(href):
    query = parse_qs(urlsplit(href).query)
    return query['mes'][0], query['anio'][0]


class PeriodosConAnioDeCuatroCifrasTests(TestCase):
    """Todo en 2027 (y 12/2026 para el paso de año): 2027 >= 1000 lleva separador de miles."""

    def setUp(self):
        self.client.force_login(User.objects.create(username='operador', is_staff=True))
        titular = Propietario.objects.create(nombre='Ana', dni='30111222', email='a@a.com')
        Unidad.objects.create(piso=0, depto='A', porcentaje=Decimal('100'), titular=titular)
        self.gasto = Gasto.objects.create(mes=1, anio=2027, categoria='agua', monto=Decimal('1500'))

    def test_confirmar_generar_con_los_valores_del_html(self):
        respuesta = self.client.get(reverse('expensas:generar'), {'mes': 1, 'anio': 2027})
        form = next(f for f in leer(respuesta).forms_post if 'anio' in f)
        self.assertEqual((form['mes'], form['anio']), ('1', '2027'))
        respuesta = self.client.post(reverse('expensas:generar'), form)
        self.assertRedirects(respuesta, reverse('expensas:lista'))
        self.assertEqual(Expensa.objects.get(mes=1, anio=2027).monto, Decimal('1500.00'))

    def seguir(self, href):
        """Abre el link tal como vino en el HTML y devuelve el período que quedó elegido."""
        respuesta = self.client.get(href)
        self.assertEqual(respuesta.status_code, 200)
        return respuesta

    def test_links_de_la_pantalla_de_gastos(self):
        respuesta = self.client.get(reverse('expensas:gastos'), {'mes': 1, 'anio': 2027})
        generar = link_a(respuesta, reverse('expensas:generar'))
        self.assertEqual(periodo_del_link(generar), ('1', '2027'))
        self.assertEqual(self.seguir(generar).context['periodo'], '01/2027')

        nuevo = link_a(respuesta, reverse('expensas:gasto_crear'))
        self.assertEqual(periodo_del_link(nuevo), ('1', '2027'))
        self.assertEqual(self.seguir(nuevo).context['form'].initial['anio'], 2027)

    def test_link_al_mes_siguiente_cruza_el_anio(self):
        Gasto.objects.create(mes=12, anio=2026, categoria='agua', monto=1)
        servicios.generar_expensas_del_mes(12, 2026)
        respuesta = self.client.get(reverse('expensas:gastos'), {'mes': 12, 'anio': 2026})
        siguiente = link_a(respuesta, reverse('expensas:gastos'))
        self.assertEqual(periodo_del_link(siguiente), ('1', '2027'))
        self.assertEqual(self.seguir(siguiente).context['periodo'], '01/2027')

    def test_link_ir_a_gastos_desde_generar(self):
        respuesta = self.client.get(reverse('expensas:generar'), {'mes': 1, 'anio': 2027})
        ir = link_a(respuesta, reverse('expensas:gastos'))
        self.assertEqual(self.seguir(ir).context['periodo'], '01/2027')

    def test_cancelar_en_la_baja_y_en_la_edicion_vuelve_al_periodo(self):
        for accion in ('gasto_eliminar', 'gasto_editar'):
            with self.subTest(accion=accion):
                respuesta = self.client.get(reverse(f'expensas:{accion}', args=[self.gasto.pk]))
                volver = link_a(respuesta, reverse('expensas:gastos'))
                self.assertEqual(self.seguir(volver).context['periodo'], '01/2027')

    def test_selector_de_periodo_sin_separador(self):
        for url in (reverse('expensas:gastos'), reverse('expensas:generar')):
            with self.subTest(url=url):
                respuesta = self.client.get(url, {'mes': 1, 'anio': 2027})
                self.assertContains(respuesta, 'value="2027"')
                self.assertNotContains(respuesta, '2.027')
