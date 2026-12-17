"""Pruebas de autenticación, grupos y permisos por rol (etapas 6 y 7).

Se ejecutan con:   python manage.py test usuarios
Django crea una base de datos TEMPORAL, aplica todas las migraciones (incluida
usuarios/migrations/0001_crear_grupos.py) y la borra al terminar: db.sqlite3
no se toca.
"""
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import Group, Permission, User
from django.http import HttpResponse
from django.test import TestCase, override_settings
from django.urls import get_resolver, include, path, reverse
from django.utils import timezone

from productos.models import (
    STOCK_BAJO_LIMITE, Categoria, MovimientoStock, Producto, VarianteProducto,
)
from ventas.models import DetalleVenta, Venta

from . import indicadores, permisos
from .permisos import (
    ADMINISTRADOR, APPS_CONTROLADAS, EMPLEADO, PERMISOS_POR_GRUPO, PERMISOS_POR_VISTA,
)

CLAVE = 'clave-de-prueba-123'


def nombres_de_rutas_controladas():
    """Nombres de las rutas que controla el middleware de permisos.

    Usa los mismos dos criterios que usuarios.middleware.es_vista_controlada:
    la vista está escrita en productos/ventas, o la ruta empieza con
    'productos/' o 'ventas/'. Una ruta sin nombre aparece como None.
    """
    nombres = set()

    def recorrer(patrones, prefijo=''):
        for patron in patrones:
            ruta = prefijo + str(patron.pattern)
            if hasattr(patron, 'url_patterns'):  # un include(): tiene rutas adentro
                recorrer(patron.url_patterns, ruta)
                continue
            modulo = patron.callback.__module__.split('.')[0]
            primer_segmento = ruta.lstrip('^').split('/', 1)[0]
            if modulo in APPS_CONTROLADAS or primer_segmento in APPS_CONTROLADAS:
                nombres.add(patron.name)

    recorrer(get_resolver().url_patterns)
    return nombres


class DatosMixin:
    """Crea datos de ejemplo y un usuario de cada rol."""

    @classmethod
    def setUpTestData(cls):
        cls.categoria = Categoria.objects.create(nombre='Remeras')
        cls.producto = Producto.objects.create(
            nombre='Remera lisa', categoria=cls.categoria,
            precio_compra=Decimal('100'), precio_venta=Decimal('200'),
        )
        cls.variante = VarianteProducto.objects.create(
            producto=cls.producto, codigo='RL-M-N', talle='M', color='Negro', stock=10,
        )
        # Variante sin stock: se puede "eliminar" (archivar).
        cls.variante_vacia = VarianteProducto.objects.create(
            producto=cls.producto, codigo='RL-S-B', talle='S', color='Blanco', stock=0,
        )
        # Categoría sin productos: se puede eliminar.
        cls.categoria_vacia = Categoria.objects.create(nombre='Accesorios')
        cls.venta = Venta.objects.create(medio_pago='efectivo')

        cls.admin = User.objects.create_user('admin1', password=CLAVE)
        cls.admin.groups.add(Group.objects.get(name=ADMINISTRADOR))
        cls.empleado = User.objects.create_user('empleado1', password=CLAVE)
        cls.empleado.groups.add(Group.objects.get(name=EMPLEADO))
        cls.superusuario = User.objects.create_superuser('root', password=CLAVE)
        cls.sin_grupo = User.objects.create_user('nadie', password=CLAVE)

    def entrar(self, usuario):
        self.client.force_login(usuario)


# ---------------------------------------------------------------------------
# 1. Migración y configuración
# ---------------------------------------------------------------------------

class GruposTests(TestCase):

    def test_la_migracion_crea_los_dos_grupos(self):
        self.assertEqual(
            set(Group.objects.values_list('name', flat=True)), {ADMINISTRADOR, EMPLEADO}
        )

    def test_grupos_coinciden_con_permisos_py(self):
        """La migración y usuarios/permisos.py tienen que dar los mismos permisos."""
        for nombre, esperados in PERMISOS_POR_GRUPO.items():
            grupo = Group.objects.get(name=nombre)
            reales = {
                f'{p.content_type.app_label}.{p.codename}' for p in grupo.permissions.all()
            }
            self.assertEqual(reales, set(esperados), nombre)

    def test_ningun_grupo_puede_gestionar_usuarios(self):
        """Sin permisos de la app auth nadie puede crear usuarios ni darse privilegios."""
        self.assertFalse(
            Permission.objects.filter(
                group__name__in=[ADMINISTRADOR, EMPLEADO], content_type__app_label='auth'
            ).exists()
        )

    def test_ningun_grupo_modifica_ni_borra_ventas_o_movimientos(self):
        prohibidos = {
            'ventas.change_venta', 'ventas.delete_venta',
            'ventas.change_detalleventa', 'ventas.delete_detalleventa',
            'productos.change_movimientostock', 'productos.delete_movimientostock',
        }
        for nombre, lista in PERMISOS_POR_GRUPO.items():
            self.assertFalse(prohibidos & set(lista), nombre)

    def test_todas_las_rutas_de_productos_y_ventas_tienen_permiso(self):
        """Si alguien agrega una vista y no la registra, este test falla."""
        rutas = nombres_de_rutas_controladas()
        self.assertEqual(len(rutas), 19)
        self.assertEqual(rutas - set(PERMISOS_POR_VISTA), set())
        self.assertEqual(set(PERMISOS_POR_VISTA) - rutas, set())

    def test_todos_los_permisos_usados_existen(self):
        usados = {p for lista in PERMISOS_POR_VISTA.values() for p in lista}
        for lista in PERMISOS_POR_GRUPO.values():
            usados.update(lista)
        for permiso in usados:
            app_label, codename = permiso.split('.')
            self.assertTrue(
                Permission.objects.filter(
                    content_type__app_label=app_label, codename=codename
                ).exists(),
                permiso,
            )


# ---------------------------------------------------------------------------
# 2. Matriz de acceso (GET): quién puede abrir cada pantalla
# ---------------------------------------------------------------------------

class MatrizDeAccesoTests(DatosMixin, TestCase):

    def pantallas(self):
        """(url, ¿Administrador?, ¿Empleado?) según la matriz aprobada."""
        p, v, c = self.producto.id, self.variante.id, self.categoria.id
        return [
            ('/productos/', True, True),
            ('/productos/nuevo/', True, False),
            (f'/productos/editar/{p}/', True, False),
            (f'/productos/eliminar/{p}/', True, False),
            ('/productos/variantes/nueva/', True, False),
            (f'/productos/variantes/editar/{v}/', True, False),
            (f'/productos/variantes/eliminar/{v}/', True, False),
            ('/productos/categorias/', True, True),
            ('/productos/categorias/nueva/', True, False),
            (f'/productos/categorias/editar/{c}/', True, False),
            (f'/productos/categorias/eliminar/{c}/', True, False),
            ('/productos/stock-bajo/', True, True),
            ('/productos/inventario/ingreso/', True, False),
            ('/productos/inventario/ajuste/', True, False),
            ('/productos/inventario/movimientos/', True, False),
            ('/ventas/', True, True),
            ('/ventas/nueva/', True, True),
            (f'/ventas/{self.venta.id}/', True, True),
        ]

    def test_administrador(self):
        self.entrar(self.admin)
        for url, permitido, _ in self.pantallas():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200 if permitido else 403)

    def test_empleado(self):
        self.entrar(self.empleado)
        for url, _, permitido in self.pantallas():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200 if permitido else 403)

    def test_superusuario_entra_a_todo(self):
        self.entrar(self.superusuario)
        for url, _, _ in self.pantallas():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_usuario_sin_grupo_no_entra_a_nada(self):
        self.entrar(self.sin_grupo)
        for url, _, _ in self.pantallas():
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 403)

    def test_sin_sesion_redirige_al_login(self):
        """LoginRequiredMiddleware sigue actuando antes que el de permisos."""
        for url, _, _ in self.pantallas():
            with self.subTest(url=url):
                respuesta = self.client.get(url)
                self.assertEqual(respuesta.status_code, 302)
                self.assertTrue(respuesta.url.startswith('/login/?next='))

    def test_pagina_403(self):
        self.entrar(self.empleado)
        respuesta = self.client.get('/productos/nuevo/')
        self.assertEqual(respuesta.status_code, 403)
        self.assertTemplateUsed(respuesta, '403.html')
        self.assertTemplateUsed(respuesta, 'base.html')
        self.assertContains(respuesta, 'No tenés permiso', status_code=403)

    def test_vista_sin_permiso_configurado_queda_bloqueada(self):
        """Si una vista no está en PERMISOS_POR_VISTA, solo entra el superusuario."""
        sin_stock_bajo = {k: v for k, v in PERMISOS_POR_VISTA.items() if k != 'stock_bajo'}
        with mock.patch.dict(permisos.PERMISOS_POR_VISTA, clear=True, values=sin_stock_bajo):
            self.entrar(self.admin)
            self.assertEqual(self.client.get('/productos/stock-bajo/').status_code, 403)
            self.entrar(self.superusuario)
            self.assertEqual(self.client.get('/productos/stock-bajo/').status_code, 200)


# ---------------------------------------------------------------------------
# 2b. Refuerzo: rutas bajo /productos/ o /ventas/ con vistas de otro módulo
# ---------------------------------------------------------------------------

def vista_de_otro_modulo(request):
    """Vista escrita FUERA de productos y ventas (su módulo es usuarios.tests).

    Simula una vista futura, por ejemplo una vista genérica de Django, que
    alguien cuelgue bajo /productos/ o /ventas/.
    """
    return HttpResponse('contenido de la vista')


class UrlsDePrueba:
    """Rutas usadas SOLO en estos tests (no cambia config/urls.py).

    Tiene las mismas rutas reales del proyecto (para que base.html y la
    página 403 funcionen) y agrega rutas nuevas con vista_de_otro_modulo.
    """
    urlpatterns = [
        path('productos/externa/', vista_de_otro_modulo, name='externa_productos'),
        path('ventas/externa/', vista_de_otro_modulo, name='externa_ventas'),
        path('productos/sin-nombre/', vista_de_otro_modulo),
        path('otra-seccion/', vista_de_otro_modulo, name='otra_seccion'),
        path('productos/', include('productos.urls')),
        path('ventas/', include('ventas.urls')),
        path('', include('usuarios.urls')),
    ]


@override_settings(ROOT_URLCONF=UrlsDePrueba)
class RefuerzoMiddlewareTests(DatosMixin, TestCase):

    rutas_externas = ('/productos/externa/', '/ventas/externa/', '/productos/sin-nombre/')

    def test_rutas_externas_bloqueadas_para_administrador_y_empleado(self):
        """No están en PERMISOS_POR_VISTA: se bloquean aunque la vista sea de otro módulo."""
        for usuario in (self.admin, self.empleado, self.sin_grupo):
            self.entrar(usuario)
            for url in self.rutas_externas:
                with self.subTest(usuario=usuario.username, url=url):
                    self.assertEqual(self.client.get(url).status_code, 403)
                    self.assertEqual(self.client.post(url).status_code, 403)

    def test_superusuario_entra_a_las_rutas_externas(self):
        self.entrar(self.superusuario)
        for url in self.rutas_externas:
            with self.subTest(url=url):
                self.assertContains(self.client.get(url), 'contenido de la vista')

    def test_ruta_externa_con_permiso_configurado_respeta_la_matriz(self):
        """Si se la registra en PERMISOS_POR_VISTA, se aplican los permisos normales."""
        with mock.patch.dict(permisos.PERMISOS_POR_VISTA,
                             {'externa_productos': ['productos.add_producto']}):
            self.entrar(self.admin)       # tiene add_producto
            self.assertEqual(self.client.get('/productos/externa/').status_code, 200)
            self.entrar(self.empleado)    # no lo tiene
            self.assertEqual(self.client.get('/productos/externa/').status_code, 403)

    def test_rutas_fuera_de_productos_y_ventas_no_se_controlan(self):
        """La misma vista en otra dirección no la toca el middleware de permisos."""
        self.entrar(self.sin_grupo)
        self.assertContains(self.client.get('/otra-seccion/'), 'contenido de la vista')

    def test_sin_sesion_sigue_redirigiendo_al_login(self):
        for url in self.rutas_externas:
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 302)
                self.assertTrue(r.url.startswith('/login/?next='))

    def test_login_y_logout_siguen_funcionando(self):
        self.assertEqual(self.client.get('/login/').status_code, 200)
        r = self.client.post('/login/', {'username': 'empleado1', 'password': CLAVE})
        self.assertEqual(r.status_code, 302)
        r = self.client.post('/logout/')
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.url, '/login/')

    def test_las_vistas_reales_siguen_igual(self):
        """Con las rutas de prueba, las vistas reales mantienen la matriz."""
        self.entrar(self.empleado)
        self.assertEqual(self.client.get('/productos/').status_code, 200)
        self.assertEqual(self.client.get('/productos/nuevo/').status_code, 403)
        self.assertEqual(self.client.get('/ventas/nueva/').status_code, 200)


# ---------------------------------------------------------------------------
# 3. El empleado NO puede ejecutar acciones prohibidas (POST directo)
# ---------------------------------------------------------------------------

class EmpleadoPostProhibidoTests(DatosMixin, TestCase):

    def setUp(self):
        self.entrar(self.empleado)

    def test_posts_prohibidos_no_cambian_nada(self):
        p, v, c = self.producto.id, self.variante.id, self.categoria_vacia.id
        intentos = [
            ('/productos/nuevo/', {'nombre': 'Pirata', 'categoria': self.categoria.id,
                                   'precio_compra': '1', 'precio_venta': '2', 'activo': 'on'}),
            (f'/productos/editar/{p}/', {'nombre': 'Cambiado', 'categoria': self.categoria.id,
                                         'precio_compra': '1', 'precio_venta': '2'}),
            (f'/productos/estado/{p}/', {}),
            (f'/productos/eliminar/{p}/', {}),
            ('/productos/variantes/nueva/', {'producto': p, 'codigo': 'X1', 'talle': 'L', 'color': 'Rojo'}),
            (f'/productos/variantes/editar/{v}/', {'producto': p, 'codigo': 'RL-M-N', 'talle': 'XL', 'color': 'Negro'}),
            (f'/productos/variantes/eliminar/{self.variante_vacia.id}/', {}),
            ('/productos/categorias/nueva/', {'nombre': 'Pirata'}),
            (f'/productos/categorias/editar/{c}/', {'nombre': 'Cambiada'}),
            (f'/productos/categorias/eliminar/{c}/', {}),
            ('/productos/inventario/ingreso/', {'variante': v, 'cantidad': 5, 'observacion': 'x'}),
            ('/productos/inventario/ajuste/', {'variante': v, 'stock_real': 0, 'motivo': 'x'}),
        ]
        for url, datos in intentos:
            with self.subTest(url=url):
                self.assertEqual(self.client.post(url, datos).status_code, 403)

        # Nada cambió en la base de datos.
        self.producto.refresh_from_db()
        self.variante.refresh_from_db()
        self.variante_vacia.refresh_from_db()
        self.assertEqual(self.producto.nombre, 'Remera lisa')
        self.assertTrue(self.producto.activo)
        self.assertEqual(self.variante.stock, 10)
        self.assertEqual(self.variante.talle, 'M')
        self.assertFalse(self.variante_vacia.archivada)
        self.assertEqual(Producto.objects.count(), 1)
        self.assertEqual(VarianteProducto.objects.count(), 2)
        self.assertEqual(Categoria.objects.count(), 2)
        self.assertTrue(Categoria.objects.filter(nombre='Accesorios').exists())
        self.assertEqual(MovimientoStock.objects.count(), 0)


# ---------------------------------------------------------------------------
# 4. Operaciones permitidas que realmente funcionan
# ---------------------------------------------------------------------------

def datos_venta(variante_id, cantidad):
    return {
        'medio_pago': 'efectivo',
        'detalles-TOTAL_FORMS': '1', 'detalles-INITIAL_FORMS': '0',
        'detalles-MIN_NUM_FORMS': '0', 'detalles-MAX_NUM_FORMS': '1000',
        'detalles-0-variante': variante_id, 'detalles-0-cantidad': cantidad,
    }


class OperacionesPermitidasTests(DatosMixin, TestCase):

    def test_administrador_gestiona_productos_categorias_e_inventario(self):
        self.entrar(self.admin)
        cat, p, v = self.categoria.id, self.producto.id, self.variante.id

        r = self.client.post('/productos/nuevo/', {'nombre': 'Buzo', 'categoria': cat,
                                                   'precio_compra': '300', 'precio_venta': '600',
                                                   'activo': 'on'})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Producto.objects.filter(nombre='Buzo').exists())

        self.assertEqual(self.client.post(f'/productos/estado/{p}/').status_code, 302)
        self.producto.refresh_from_db()
        self.assertFalse(self.producto.activo)
        self.client.post(f'/productos/estado/{p}/')  # se vuelve a activar

        r = self.client.post('/productos/variantes/nueva/', {'producto': p, 'codigo': 'RL-L-R',
                                                             'talle': 'L', 'color': 'Rojo'})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(VarianteProducto.objects.filter(codigo='RL-L-R').exists())

        r = self.client.post(f'/productos/variantes/eliminar/{self.variante_vacia.id}/')
        self.assertEqual(r.status_code, 302)
        self.variante_vacia.refresh_from_db()
        self.assertTrue(self.variante_vacia.archivada)

        r = self.client.post('/productos/categorias/nueva/', {'nombre': 'Pantalones'})
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Categoria.objects.filter(nombre='Pantalones').exists())

        r = self.client.post(f'/productos/categorias/eliminar/{self.categoria_vacia.id}/')
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Categoria.objects.filter(nombre='Accesorios').exists())

        r = self.client.post('/productos/inventario/ingreso/', {'variante': v, 'cantidad': 5,
                                                                'observacion': 'Compra'})
        self.assertEqual(r.status_code, 302)
        self.variante.refresh_from_db()
        self.assertEqual(self.variante.stock, 15)

        r = self.client.post('/productos/inventario/ajuste/', {'variante': v, 'stock_real': 12,
                                                               'motivo': 'Conteo'})
        self.assertEqual(r.status_code, 302)
        self.variante.refresh_from_db()
        self.assertEqual(self.variante.stock, 12)
        # Los dos movimientos quedaron registrados a nombre del administrador.
        self.assertEqual(MovimientoStock.objects.filter(usuario=self.admin).count(), 2)

        self.assertEqual(self.client.get('/productos/inventario/movimientos/').status_code, 200)

    def test_administrador_edita_producto(self):
        self.entrar(self.admin)
        otra_categoria = Categoria.objects.create(nombre='Buzos')
        r = self.client.post(f'/productos/editar/{self.producto.id}/', {
            'nombre': 'Remera estampada', 'descripcion': 'Algodón peinado',
            'categoria': otra_categoria.id, 'precio_compra': '150.00',
            'precio_venta': '320.50',
            # 'activo' no se envía: un checkbox sin marcar = False.
        })
        self.assertRedirects(r, '/productos/')
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.nombre, 'Remera estampada')
        self.assertEqual(self.producto.descripcion, 'Algodón peinado')
        self.assertEqual(self.producto.categoria, otra_categoria)
        self.assertEqual(self.producto.precio_compra, Decimal('150.00'))
        self.assertEqual(self.producto.precio_venta, Decimal('320.50'))
        self.assertFalse(self.producto.activo)
        # Editar no crea otro producto ni toca sus variantes.
        self.assertEqual(Producto.objects.count(), 1)
        self.assertEqual(self.producto.varianteproducto_set.count(), 2)

    def test_administrador_elimina_producto(self):
        self.entrar(self.admin)
        sin_variantes = Producto.objects.create(
            nombre='Gorra', categoria=self.categoria,
            precio_compra=Decimal('50'), precio_venta=Decimal('90'),
        )
        r = self.client.post(f'/productos/eliminar/{sin_variantes.id}/')
        self.assertRedirects(r, '/productos/')
        self.assertFalse(Producto.objects.filter(id=sin_variantes.id).exists())
        # El otro producto sigue estando.
        self.assertTrue(Producto.objects.filter(id=self.producto.id).exists())

    def test_administrador_no_elimina_producto_con_variantes(self):
        """La regla de negocio de la vista se mantiene: con variantes no se borra."""
        self.entrar(self.admin)
        r = self.client.post(f'/productos/eliminar/{self.producto.id}/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'No se puede eliminar este producto')
        self.assertTrue(Producto.objects.filter(id=self.producto.id).exists())

    def test_administrador_edita_variante(self):
        self.entrar(self.admin)
        r = self.client.post(f'/productos/variantes/editar/{self.variante.id}/', {
            'producto': self.producto.id, 'codigo': 'RL-L-A', 'talle': 'L', 'color': 'Azul',
        })
        self.assertRedirects(r, '/productos/')
        self.variante.refresh_from_db()
        self.assertEqual(self.variante.codigo, 'RL-L-A')
        self.assertEqual(self.variante.talle, 'L')
        self.assertEqual(self.variante.color, 'Azul')
        # El stock no está en el formulario: editar la variante no lo cambia.
        self.assertEqual(self.variante.stock, 10)
        self.assertFalse(self.variante.archivada)
        self.assertEqual(VarianteProducto.objects.count(), 2)

    def test_administrador_edita_categoria(self):
        self.entrar(self.admin)
        r = self.client.post(f'/productos/categorias/editar/{self.categoria.id}/', {
            'nombre': 'Remeras y musculosas', 'descripcion': 'Prendas de verano',
        })
        self.assertRedirects(r, '/productos/categorias/')
        self.categoria.refresh_from_db()
        self.assertEqual(self.categoria.nombre, 'Remeras y musculosas')
        self.assertEqual(self.categoria.descripcion, 'Prendas de verano')
        # El producto sigue en la misma categoría (ahora con el nombre nuevo).
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.categoria, self.categoria)
        self.assertEqual(Categoria.objects.count(), 2)

    def test_administrador_registra_venta(self):
        self.entrar(self.admin)
        r = self.client.post('/ventas/nueva/', datos_venta(self.variante.id, 2))
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Venta.objects.filter(usuario=self.admin).exists())

    def test_empleado_registra_venta_y_ve_todas(self):
        self.entrar(self.empleado)
        r = self.client.post('/ventas/nueva/', datos_venta(self.variante.id, 3))
        self.assertEqual(r.status_code, 302)
        venta = Venta.objects.get(usuario=self.empleado)
        self.variante.refresh_from_db()
        self.assertEqual(self.variante.stock, 7)
        # Historial completo: ve su venta y también la que no registró él.
        historial = self.client.get('/ventas/')
        self.assertEqual(set(historial.context['ventas']), {venta, self.venta})
        self.assertEqual(self.client.get(f'/ventas/{self.venta.id}/').status_code, 200)


# ---------------------------------------------------------------------------
# 5. Menú lateral y rol visible
# ---------------------------------------------------------------------------

class MenuTests(DatosMixin, TestCase):

    def test_menu_del_empleado(self):
        self.entrar(self.empleado)
        html = self.client.get('/productos/').content.decode()
        # Inventario del menú lleva a Stock bajo (no al historial de movimientos).
        self.assertIn('class="nav-link" href="/productos/stock-bajo/"', html)
        self.assertNotIn('class="nav-link" href="/productos/inventario/movimientos/"', html)
        self.assertIn('href="/ventas/"', html)
        self.assertIn('<small>Empleado</small>', html)

    def test_menu_del_administrador(self):
        self.entrar(self.admin)
        html = self.client.get('/productos/').content.decode()
        self.assertIn('class="nav-link" href="/productos/inventario/movimientos/"', html)
        self.assertIn('<small>Administrador</small>', html)

    def test_rol_del_superusuario(self):
        self.entrar(self.superusuario)
        self.assertContains(self.client.get('/productos/'), '<small>Superusuario</small>')


# ---------------------------------------------------------------------------
# 6. Login, logout y Django Admin siguen funcionando
# ---------------------------------------------------------------------------

class AutenticacionYAdminTests(DatosMixin, TestCase):

    def test_login_y_logout(self):
        self.assertEqual(self.client.get('/login/').status_code, 200)
        r = self.client.post('/login/', {'username': 'empleado1', 'password': CLAVE})
        self.assertRedirects(r, '/')  # el login lleva al dashboard
        self.assertEqual(self.client.get('/logout/').status_code, 405)
        self.assertRedirects(self.client.post('/logout/'), '/login/', fetch_redirect_response=False)
        self.assertEqual(self.client.get('/productos/').status_code, 302)

    def test_login_del_administrador_y_del_superusuario(self):
        for usuario in ('admin1', 'root'):
            with self.subTest(usuario=usuario):
                r = self.client.post('/login/', {'username': usuario, 'password': CLAVE})
                self.assertRedirects(r, '/')
                self.client.post('/logout/')

    def test_admin_de_django(self):
        # Sin sesión: el Admin manda a su propio login.
        r = self.client.get('/admin/')
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.url.startswith('/admin/login/'))
        self.assertEqual(self.client.get('/admin/login/').status_code, 200)
        # Empleado y administrador comunes no son staff: no entran al Admin.
        for usuario in (self.empleado, self.admin):
            self.entrar(usuario)
            self.assertTrue(self.client.get('/admin/').url.startswith('/admin/login/'))
        # El superusuario entra al Admin y a la gestión de usuarios.
        self.entrar(self.superusuario)
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        self.assertEqual(self.client.get('/admin/auth/user/').status_code, 200)
        self.assertEqual(self.client.get('/admin/auth/group/').status_code, 200)

    def test_administrador_staff_no_puede_gestionar_usuarios(self):
        """Aunque se le diera acceso al Admin (is_staff), no puede tocar usuarios."""
        self.admin.is_staff = True
        self.admin.save()
        self.entrar(self.admin)
        self.assertEqual(self.client.get('/admin/').status_code, 200)
        self.assertEqual(self.client.get('/admin/auth/user/').status_code, 403)
        self.assertEqual(self.client.get(f'/admin/auth/user/{self.admin.id}/change/').status_code, 403)
        self.assertEqual(self.client.get('/admin/auth/group/').status_code, 403)


# ---------------------------------------------------------------------------
# 7. Indicadores del dashboard (usuarios/indicadores.py)
# ---------------------------------------------------------------------------

def hora_local(anio, mes, dia, hora=0, minuto=0, segundo=0):
    """Fecha y hora en hora argentina (America/Argentina/Buenos_Aires)."""
    return timezone.make_aware(
        datetime(anio, mes, dia, hora, minuto, segundo), timezone.get_default_timezone()
    )


# Momento fijo para los tests: 18 de junio de 2025, 15:00 hora argentina.
# Así los resultados no dependen del día en que se ejecuten.
AHORA = hora_local(2025, 6, 18, 15)


class IndicadoresTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.categoria = Categoria.objects.create(nombre='Ropa')
        cls.remera = Producto.objects.create(
            nombre='Remera', categoria=cls.categoria,
            precio_compra=Decimal('50'), precio_venta=Decimal('100'),
        )
        cls.buzo = Producto.objects.create(
            nombre='Buzo', categoria=cls.categoria,
            precio_compra=Decimal('150'), precio_venta=Decimal('300'),
        )
        # Stock alto: estas variantes NO están en stock bajo.
        cls.remera_m = VarianteProducto.objects.create(
            producto=cls.remera, codigo='R-M', talle='M', color='Negro', stock=50,
        )
        cls.remera_l = VarianteProducto.objects.create(
            producto=cls.remera, codigo='R-L', talle='L', color='Negro', stock=50,
        )
        cls.buzo_m = VarianteProducto.objects.create(
            producto=cls.buzo, codigo='B-M', talle='M', color='Gris', stock=50,
        )
        cls.vendedor = User.objects.create_user('vendedor', password=CLAVE)

    # -- Ayudantes -----------------------------------------------------------

    def registrar_venta(self, fecha, lineas, total=None):
        """Crea una venta con sus detalles y le fija la fecha.

        `lineas` es una lista de (variante, cantidad). Venta.fecha usa
        auto_now_add, así que la fecha se corrige después con update().
        """
        if total is None:
            total = sum(
                (v.producto.precio_venta * cantidad for v, cantidad in lineas), Decimal('0.00')
            )
        venta = Venta.objects.create(medio_pago='efectivo', total=total, usuario=self.vendedor)
        for variante, cantidad in lineas:
            DetalleVenta.objects.create(
                venta=venta, variante=variante, cantidad=cantidad,
                precio_unitario=variante.producto.precio_venta,
            )
        Venta.objects.filter(pk=venta.pk).update(fecha=fecha)
        return venta

    def crear_producto(self, nombre, activo=True):
        return Producto.objects.create(
            nombre=nombre, categoria=self.categoria, activo=activo,
            precio_compra=Decimal('10'), precio_venta=Decimal('20'),
        )

    def crear_variante(self, producto, codigo, stock, archivada=False):
        return VarianteProducto.objects.create(
            producto=producto, codigo=codigo, talle='U', color='Único',
            stock=stock, archivada=archivada,
        )

    # -- Rangos de fecha -------------------------------------------------------

    def test_rangos_en_hora_argentina(self):
        self.assertEqual(
            indicadores.rango_de_hoy(AHORA), (hora_local(2025, 6, 18), hora_local(2025, 6, 19))
        )
        self.assertEqual(
            indicadores.rango_del_mes(AHORA), (hora_local(2025, 6, 1), hora_local(2025, 7, 1))
        )
        # Las 00:00 en Argentina (UTC-3) son las 03:00 en UTC.
        inicio, _ = indicadores.rango_de_hoy(AHORA)
        self.assertEqual(inicio, datetime(2025, 6, 18, 3, tzinfo=UTC))

    def test_hoy_se_calcula_en_hora_argentina_y_no_en_utc(self):
        """A la 01:30 UTC del 19 todavía es el 18 a las 22:30 en Argentina."""
        ahora = datetime(2025, 6, 19, 1, 30, tzinfo=UTC)
        self.assertEqual(
            indicadores.rango_de_hoy(ahora), (hora_local(2025, 6, 18), hora_local(2025, 6, 19))
        )

    def test_rango_del_mes_en_diciembre_pasa_al_anio_siguiente(self):
        self.assertEqual(
            indicadores.rango_del_mes(hora_local(2025, 12, 10, 12)),
            (hora_local(2025, 12, 1), hora_local(2026, 1, 1)),
        )

    # -- Sin datos -------------------------------------------------------------

    def test_sin_datos_todo_da_cero(self):
        hoy = indicadores.ventas_de_hoy(AHORA)
        self.assertEqual(hoy, {'importe': Decimal('0.00'), 'unidades': 0})
        self.assertIsInstance(hoy['importe'], Decimal)
        mes = indicadores.ventas_del_mes(AHORA)
        self.assertEqual(mes, {'importe': Decimal('0.00'), 'cantidad': 0})
        self.assertIsInstance(mes['importe'], Decimal)
        self.assertEqual(indicadores.productos_mas_vendidos(AHORA), [])
        self.assertEqual(indicadores.ultimas_ventas(), [])
        self.assertEqual(indicadores.stock_bajo(), {'cantidad': 0, 'variantes': []})

    # -- 1. Ventas de hoy --------------------------------------------------------

    def test_ventas_de_hoy_respeta_los_limites_del_dia(self):
        self.registrar_venta(hora_local(2025, 6, 17, 23, 59, 59), [(self.remera_m, 1)])  # ayer
        self.registrar_venta(hora_local(2025, 6, 18, 0, 0, 0), [(self.remera_m, 2)])     # hoy
        self.registrar_venta(hora_local(2025, 6, 18, 23, 59, 59), [(self.buzo_m, 3)])    # hoy
        self.registrar_venta(hora_local(2025, 6, 19, 0, 0, 0), [(self.buzo_m, 4)])       # mañana
        self.assertEqual(
            indicadores.ventas_de_hoy(AHORA),
            {'importe': Decimal('1100.00'), 'unidades': 5},  # 2×100 + 3×300
        )

    def test_ventas_de_hoy_usa_la_hora_argentina(self):
        # 22:00 del 18 en Argentina = 01:00 del 19 en UTC: es de HOY.
        self.registrar_venta(datetime(2025, 6, 19, 1, 0, tzinfo=UTC), [(self.remera_m, 1)])
        # 23:30 del 17 en Argentina = 02:30 del 18 en UTC: es de AYER.
        self.registrar_venta(datetime(2025, 6, 18, 2, 30, tzinfo=UTC), [(self.buzo_m, 1)])
        self.assertEqual(
            indicadores.ventas_de_hoy(AHORA), {'importe': Decimal('100.00'), 'unidades': 1}
        )

    def test_varias_lineas_no_duplican_el_importe(self):
        """Una venta de 3 líneas suma su total UNA vez y todas sus unidades."""
        self.registrar_venta(
            hora_local(2025, 6, 18, 10),
            [(self.remera_m, 2), (self.remera_l, 1), (self.buzo_m, 1)],  # total 600
        )
        self.assertEqual(
            indicadores.ventas_de_hoy(AHORA), {'importe': Decimal('600.00'), 'unidades': 4}
        )
        self.assertEqual(
            indicadores.ventas_del_mes(AHORA), {'importe': Decimal('600.00'), 'cantidad': 1}
        )

    def test_el_importe_sale_de_venta_total(self):
        """Decisión D3: se suma Venta.total, no los subtotales de los detalles."""
        self.registrar_venta(hora_local(2025, 6, 18, 10), [(self.remera_m, 1)],
                             total=Decimal('999.99'))
        self.assertEqual(indicadores.ventas_de_hoy(AHORA)['importe'], Decimal('999.99'))
        self.assertEqual(indicadores.ventas_del_mes(AHORA)['importe'], Decimal('999.99'))

    # -- 2. Ventas del mes ---------------------------------------------------------

    def test_ventas_del_mes_respeta_los_limites_del_mes(self):
        self.registrar_venta(hora_local(2025, 5, 31, 23, 59, 59), [(self.remera_m, 1)])  # mayo
        self.registrar_venta(hora_local(2025, 6, 1, 0, 0, 0), [(self.remera_m, 1)])      # junio
        self.registrar_venta(hora_local(2025, 6, 30, 23, 59, 59), [(self.buzo_m, 1)])    # junio
        self.registrar_venta(hora_local(2025, 7, 1, 0, 0, 0), [(self.buzo_m, 1)])        # julio
        self.assertEqual(
            indicadores.ventas_del_mes(AHORA), {'importe': Decimal('400.00'), 'cantidad': 2}
        )

    def test_ventas_del_mes_en_diciembre(self):
        ahora = hora_local(2025, 12, 10, 12)
        self.registrar_venta(hora_local(2025, 11, 30, 23, 59, 59), [(self.remera_m, 1)])
        self.registrar_venta(hora_local(2025, 12, 31, 23, 59, 59), [(self.buzo_m, 1)])
        self.registrar_venta(hora_local(2026, 1, 1, 0, 0, 0), [(self.remera_m, 1)])
        self.assertEqual(
            indicadores.ventas_del_mes(ahora), {'importe': Decimal('300.00'), 'cantidad': 1}
        )

    # -- 3. Productos más vendidos ---------------------------------------------------

    def test_top_suma_las_variantes_de_cada_producto(self):
        self.registrar_venta(hora_local(2025, 6, 5), [(self.remera_m, 2), (self.buzo_m, 4)])
        self.registrar_venta(hora_local(2025, 6, 10), [(self.remera_l, 3)])
        self.assertEqual(indicadores.productos_mas_vendidos(AHORA), [
            {'producto_id': self.remera.id, 'nombre': 'Remera', 'unidades': 5},
            {'producto_id': self.buzo.id, 'nombre': 'Buzo', 'unidades': 4},
        ])

    def test_top_desempata_por_nombre(self):
        self.registrar_venta(hora_local(2025, 6, 5), [(self.remera_m, 3), (self.buzo_m, 3)])
        nombres = [fila['nombre'] for fila in indicadores.productos_mas_vendidos(AHORA)]
        self.assertEqual(nombres, ['Buzo', 'Remera'])

    def test_top_devuelve_como_maximo_cinco(self):
        lineas = []
        for i in range(1, 7):  # 6 productos: P1 vende 1 unidad ... P6 vende 6
            producto = self.crear_producto(f'P{i}')
            lineas.append((self.crear_variante(producto, f'P{i}', stock=50), i))
        self.registrar_venta(hora_local(2025, 6, 5), lineas)
        top = indicadores.productos_mas_vendidos(AHORA)
        self.assertEqual([f['nombre'] for f in top], ['P6', 'P5', 'P4', 'P3', 'P2'])
        self.assertEqual([f['unidades'] for f in top], [6, 5, 4, 3, 2])

    def test_top_solo_cuenta_el_mes_actual(self):
        self.registrar_venta(hora_local(2025, 5, 31, 23, 59, 59), [(self.buzo_m, 10)])
        self.registrar_venta(hora_local(2025, 7, 1), [(self.buzo_m, 10)])
        self.registrar_venta(hora_local(2025, 6, 18), [(self.remera_m, 1)])
        self.assertEqual(indicadores.productos_mas_vendidos(AHORA), [
            {'producto_id': self.remera.id, 'nombre': 'Remera', 'unidades': 1},
        ])

    def test_top_incluye_productos_inactivos(self):
        """Decisión D4: si se vendió este mes, cuenta aunque hoy esté inactivo."""
        self.registrar_venta(hora_local(2025, 6, 5), [(self.buzo_m, 2)])
        Producto.objects.filter(pk=self.buzo.pk).update(activo=False)
        self.assertEqual(indicadores.productos_mas_vendidos(AHORA)[0]['nombre'], 'Buzo')

    # -- 4. Stock bajo -------------------------------------------------------------

    def test_stock_bajo_respeta_limite_estado_y_archivado(self):
        activo = self.crear_producto('Activo')
        inactivo = self.crear_producto('Inactivo', activo=False)
        en_limite = self.crear_variante(activo, 'LIM', stock=STOCK_BAJO_LIMITE)
        agotada = self.crear_variante(activo, 'CERO', stock=0)
        self.crear_variante(activo, 'ARRIBA', stock=STOCK_BAJO_LIMITE + 1)
        self.crear_variante(activo, 'ARCH', stock=1, archivada=True)
        self.crear_variante(inactivo, 'INACT', stock=1)
        # Primero la de menos stock (la agotada).
        self.assertEqual(list(indicadores.variantes_con_stock_bajo()), [agotada, en_limite])
        self.assertEqual(
            indicadores.stock_bajo(), {'cantidad': 2, 'variantes': [agotada, en_limite]}
        )

    def test_stock_bajo_cuenta_todas_y_lista_las_cinco_primeras(self):
        producto = self.crear_producto('Medias')
        for numero, stock in enumerate((5, 3, 0, 4, 1, 2, 2)):
            self.crear_variante(producto, f'M{numero}', stock=stock)
        resultado = indicadores.stock_bajo()
        self.assertEqual(resultado['cantidad'], 7)
        self.assertEqual([v.stock for v in resultado['variantes']], [0, 1, 2, 2, 3])

    def test_stock_bajo_coincide_con_la_pantalla_de_productos(self):
        """Decisión D5: el filtro se repite en usuarios; este test avisa si se separan."""
        activo = self.crear_producto('Activo')
        inactivo = self.crear_producto('Inactivo', activo=False)
        for numero, stock in enumerate((0, 1, STOCK_BAJO_LIMITE, STOCK_BAJO_LIMITE + 1, 30)):
            self.crear_variante(activo, f'A{numero}', stock=stock)
        self.crear_variante(activo, 'ARCH', stock=1, archivada=True)
        self.crear_variante(inactivo, 'INACT', stock=1)

        administrador = User.objects.create_user('admin_stock', password=CLAVE)
        administrador.groups.add(Group.objects.get(name=ADMINISTRADOR))
        self.client.force_login(administrador)
        pantalla = self.client.get('/productos/stock-bajo/').context['variantes']

        self.assertEqual(set(pantalla), set(indicadores.variantes_con_stock_bajo()))
        self.assertEqual(indicadores.stock_bajo()['cantidad'], 3)

    # -- 5. Últimas ventas -----------------------------------------------------------

    def test_ultimas_ventas_las_cinco_mas_recientes_por_fecha(self):
        # Se crean en desorden: el id NO coincide con el orden de las fechas.
        dias = (3, 9, 1, 7, 5, 8, 2)
        ventas = {dia: self.registrar_venta(hora_local(2025, 6, dia), [(self.remera_m, 1)])
                  for dia in dias}
        resultado = indicadores.ultimas_ventas()
        self.assertEqual(resultado, [ventas[d] for d in (9, 8, 7, 5, 3)])

    def test_ultimas_ventas_a_igual_fecha_primero_la_ultima_registrada(self):
        misma_fecha = hora_local(2025, 6, 18, 10)
        primera = self.registrar_venta(misma_fecha, [(self.remera_m, 1)])
        segunda = self.registrar_venta(misma_fecha, [(self.remera_m, 1)])
        self.assertEqual(indicadores.ultimas_ventas(), [segunda, primera])

    # -- Cantidad de consultas -------------------------------------------------------

    def test_cantidad_de_consultas_fija(self):
        """La cantidad de consultas no crece con la cantidad de ventas o variantes."""
        producto = self.crear_producto('Medias')
        for numero in range(8):
            variante = self.crear_variante(producto, f'Q{numero}', stock=numero)
            self.registrar_venta(hora_local(2025, 6, 18, 10), [(variante, 1), (self.remera_m, 1)])

        with self.assertNumQueries(2):
            indicadores.ventas_de_hoy(AHORA)
        with self.assertNumQueries(1):
            indicadores.ventas_del_mes(AHORA)
        with self.assertNumQueries(1):
            indicadores.productos_mas_vendidos(AHORA)
        with self.assertNumQueries(2):
            # Incluye leer el producto de cada variante (select_related).
            [v.producto.nombre for v in indicadores.stock_bajo()['variantes']]
        with self.assertNumQueries(1):
            # Incluye leer el usuario de cada venta (select_related).
            [venta.usuario for venta in indicadores.ultimas_ventas()]


# ---------------------------------------------------------------------------
# 8. Dashboard: vista, ruta "/" y permisos (usuarios/views.py)
# ---------------------------------------------------------------------------

PERMISOS_DASHBOARD = (
    'ventas.view_venta', 'ventas.view_detalleventa',
    'productos.view_producto', 'productos.view_varianteproducto',
)


def permiso(nombre_completo):
    """Permission a partir de 'app.codename', por ejemplo 'ventas.view_venta'."""
    app_label, codename = nombre_completo.split('.')
    return Permission.objects.get(content_type__app_label=app_label, codename=codename)


class DashboardTests(DatosMixin, TestCase):
    """Datos fijos con AHORA = 18/06/2025 15:00 (hora argentina)."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        # La venta de DatosMixin (sin detalles, total 0) pasa a mayo: es del mes anterior.
        Venta.objects.filter(pk=cls.venta.pk).update(fecha=hora_local(2025, 5, 10, 12))

        cls.buzo = Producto.objects.create(
            nombre='Buzo', categoria=cls.categoria,
            precio_compra=Decimal('250'), precio_venta=Decimal('500'),
        )
        cls.buzo_m = VarianteProducto.objects.create(
            producto=cls.buzo, codigo='BZ-M', talle='M', color='Gris', stock=20,
        )
        # 'Remera lisa' vale 200 (DatosMixin).
        cls.venta_mes = cls.crear_venta(hora_local(2025, 6, 5, 11), [(cls.buzo_m, 1)])
        cls.venta_hoy_1 = cls.crear_venta(hora_local(2025, 6, 18, 10), [(cls.variante, 2)])
        cls.venta_hoy_2 = cls.crear_venta(hora_local(2025, 6, 18, 12), [(cls.variante, 1)])

    @classmethod
    def crear_venta(cls, fecha, lineas):
        total = sum((v.producto.precio_venta * c for v, c in lineas), Decimal('0.00'))
        venta = Venta.objects.create(medio_pago='efectivo', total=total, usuario=cls.empleado)
        for variante, cantidad in lineas:
            DetalleVenta.objects.create(
                venta=venta, variante=variante, cantidad=cantidad,
                precio_unitario=variante.producto.precio_venta,
            )
        Venta.objects.filter(pk=venta.pk).update(fecha=fecha)
        return Venta.objects.get(pk=venta.pk)

    def abrir_dashboard(self, ahora=AHORA):
        """GET / con la hora fijada en `ahora` (por defecto AHORA), solo durante el pedido."""
        with mock.patch('django.utils.timezone.now', return_value=ahora):
            return self.client.get('/')

    # -- Acceso ------------------------------------------------------------------

    def test_la_ruta_raiz_es_el_dashboard(self):
        self.assertEqual(reverse('dashboard'), '/')
        self.entrar(self.admin)
        respuesta = self.abrir_dashboard()
        self.assertEqual(respuesta.status_code, 200)
        self.assertTemplateUsed(respuesta, 'usuarios/dashboard.html')
        self.assertTemplateUsed(respuesta, 'base.html')

    def test_entran_administrador_empleado_y_superusuario(self):
        for usuario in (self.admin, self.empleado, self.superusuario):
            with self.subTest(usuario=usuario.username):
                self.entrar(usuario)
                self.assertEqual(self.abrir_dashboard().status_code, 200)

    def test_usuario_sin_grupo_recibe_403(self):
        self.entrar(self.sin_grupo)
        respuesta = self.abrir_dashboard()
        self.assertEqual(respuesta.status_code, 403)
        self.assertTemplateUsed(respuesta, '403.html')

    def test_sin_grupo_y_sin_alguno_de_los_permisos_recibe_403(self):
        """Sin rol y con 3 de los 4 permisos asignados a mano: 403."""
        for faltante in PERMISOS_DASHBOARD:
            with self.subTest(falta=faltante):
                usuario = User.objects.create_user(f'sin-{faltante}', password=CLAVE)
                usuario.user_permissions.set(
                    [permiso(p) for p in PERMISOS_DASHBOARD if p != faltante]
                )
                self.entrar(usuario)
                self.assertEqual(self.abrir_dashboard().status_code, 403)

    def test_con_los_cuatro_permisos_pero_sin_grupo_autorizado_recibe_403(self):
        """Los permisos solos no alcanzan: hace falta ser Administrador o Empleado."""
        # Los cuatro permisos asignados a mano, sin ningún grupo.
        a_mano = User.objects.create_user('con-los-cuatro', password=CLAVE)
        a_mano.user_permissions.set([permiso(p) for p in PERMISOS_DASHBOARD])
        self.assertTrue(a_mano.has_perms(PERMISOS_DASHBOARD))
        self.entrar(a_mano)
        respuesta = self.abrir_dashboard()
        self.assertEqual(respuesta.status_code, 403)
        self.assertTemplateUsed(respuesta, '403.html')

        # Los cuatro permisos a través de OTRO grupo (no Administrador ni Empleado).
        otro_grupo = Group.objects.create(name='Visitantes')
        otro_grupo.permissions.set([permiso(p) for p in PERMISOS_DASHBOARD])
        visitante = User.objects.create_user('visitante', password=CLAVE)
        visitante.groups.add(otro_grupo)
        self.assertTrue(visitante.has_perms(PERMISOS_DASHBOARD))
        self.entrar(visitante)
        self.assertEqual(self.abrir_dashboard().status_code, 403)

    def test_grupo_autorizado_sin_alguno_de_los_permisos_recibe_403(self):
        """Ser Administrador o Empleado tampoco alcanza si falta un permiso.

        Se le quita un permiso al grupo SOLO dentro de este test: TestCase
        deshace el cambio al terminar, en la base temporal.
        """
        for nombre, usuario in ((ADMINISTRADOR, self.admin), (EMPLEADO, self.empleado)):
            grupo = Group.objects.get(name=nombre)
            for faltante in PERMISOS_DASHBOARD:
                with self.subTest(grupo=nombre, falta=faltante):
                    grupo.permissions.remove(permiso(faltante))
                    self.entrar(usuario)
                    self.assertEqual(self.abrir_dashboard().status_code, 403)
                    grupo.permissions.add(permiso(faltante))
            # Con los cuatro permisos de vuelta, entra.
            self.assertEqual(self.abrir_dashboard().status_code, 200)

    def test_el_superusuario_entra_sin_pertenecer_a_ningun_grupo(self):
        self.assertFalse(self.superusuario.groups.exists())
        self.entrar(self.superusuario)
        self.assertEqual(self.abrir_dashboard().status_code, 200)

    def test_los_grupos_tienen_los_permisos_del_dashboard(self):
        """El acceso sale de los permisos que YA tienen los grupos: no se agregó ninguno."""
        for nombre in (ADMINISTRADOR, EMPLEADO):
            with self.subTest(grupo=nombre):
                self.assertTrue(set(PERMISOS_DASHBOARD) <= set(PERMISOS_POR_GRUPO[nombre]))

    def test_sin_sesion_redirige_al_login(self):
        respuesta = self.abrir_dashboard()
        self.assertRedirects(respuesta, '/login/?next=/', fetch_redirect_response=False)

    # -- Contenido -----------------------------------------------------------------

    def test_el_contexto_tiene_los_cinco_indicadores_con_los_valores_correctos(self):
        self.entrar(self.empleado)
        contexto = self.abrir_dashboard().context

        # Hoy: 2×200 + 1×200 = 600 en 3 unidades.
        self.assertEqual(contexto['ventas_hoy'], {'importe': Decimal('600.00'), 'unidades': 3})
        # Mes: las dos de hoy + el buzo del 5/6 (500). La de mayo no cuenta.
        self.assertEqual(contexto['ventas_mes'], {'importe': Decimal('1100.00'), 'cantidad': 3})
        self.assertEqual(contexto['productos_mas_vendidos'], [
            {'producto_id': self.producto.id, 'nombre': 'Remera lisa', 'unidades': 3},
            {'producto_id': self.buzo.id, 'nombre': 'Buzo', 'unidades': 1},
        ])
        # Solo la variante con stock 0 de DatosMixin está en stock bajo.
        self.assertEqual(contexto['stock_bajo'], {'cantidad': 1, 'variantes': [self.variante_vacia]})
        # Las más recientes primero; la de mayo es la más vieja.
        self.assertEqual(contexto['ultimas_ventas'], [
            self.venta_hoy_2, self.venta_hoy_1, self.venta_mes, self.venta,
        ])

    def test_administrador_y_empleado_ven_los_mismos_indicadores(self):
        claves = ('ventas_hoy', 'ventas_mes', 'productos_mas_vendidos',
                  'stock_bajo', 'ultimas_ventas')
        self.entrar(self.admin)
        del_admin = self.abrir_dashboard().context
        self.entrar(self.empleado)
        del_empleado = self.abrir_dashboard().context
        for clave in claves:
            with self.subTest(indicador=clave):
                self.assertEqual(del_admin[clave], del_empleado[clave])

    def test_la_vista_usa_el_mismo_ahora_para_todos_los_indicadores(self):
        """La vista llama a timezone.now() UNA sola vez y pasa ese valor a todos.

        Se reemplaza el reloj SOLO dentro de usuarios.views (no el de todo
        Django, porque la sesión también consulta la hora en cada pedido).
        Cada llamada devuelve un instante DISTINTO: si la vista llamara a
        timezone.now() más de una vez, fallaría la cuenta de llamadas y además
        los indicadores recibirían valores diferentes.
        """
        instantes = iter([AHORA, AHORA + timedelta(hours=1), AHORA + timedelta(hours=2)])
        self.entrar(self.admin)
        with mock.patch('usuarios.views.timezone') as reloj, \
             mock.patch.object(indicadores, 'ventas_de_hoy',
                               wraps=indicadores.ventas_de_hoy) as hoy, \
             mock.patch.object(indicadores, 'ventas_del_mes',
                               wraps=indicadores.ventas_del_mes) as mes, \
             mock.patch.object(indicadores, 'productos_mas_vendidos',
                               wraps=indicadores.productos_mas_vendidos) as top:
            reloj.now.side_effect = lambda: next(instantes)
            respuesta = self.client.get('/')

        self.assertEqual(respuesta.status_code, 200)
        reloj.now.assert_called_once_with()
        for funcion in (hoy, mes, top):
            funcion.assert_called_once_with(AHORA)

    @staticmethod
    def fila_de_stock(variante, chip_clase, chip_texto):
        """HTML esperado de una fila del panel de stock bajo (se compara con html=True)."""
        return (
            '<li class="dash-stock__item">'
            '<div class="dash-stock__info">'
            f'<span class="dash-stock__name">{variante.producto.nombre}</span>'
            f'<span class="dash-stock__variant">Talle {variante.talle} · {variante.color}</span>'
            '</div>'
            f'<span class="dash-stock__qty">{variante.stock} u.</span>'
            f'<span class="dash-chip {chip_clase}">{chip_texto}</span>'
            '</li>'
        )

    def test_la_plantilla_muestra_los_datos(self):
        self.entrar(self.empleado)
        respuesta = self.abrir_dashboard()
        html = respuesta.content.decode()

        # A. Tarjetas: importes con dos decimales y formato local.
        self.assertContains(respuesta, '<p class="dash-kpi__value">$600,00</p>', html=True)
        self.assertContains(respuesta, '<p class="dash-kpi__value">$1100,00</p>', html=True)
        # Debajo de cada importe: unidades de hoy y cantidad de ventas del mes.
        self.assertContains(
            respuesta,
            '<p class="dash-kpi__detail"><strong>3</strong> unidades vendidas</p>',
            html=True,
        )
        self.assertContains(
            respuesta,
            '<p class="dash-kpi__detail"><strong>3</strong> ventas realizadas</p>',
            html=True,
        )

        # B. Ranking: el producto más vendido, con sus unidades.
        self.assertContains(
            respuesta, '<span class="dash-ranking__name">Remera lisa</span>', html=True
        )
        self.assertContains(respuesta, '<span class="dash-ranking__units">3 u.</span>', html=True)

        # C. Stock 0: chip "Agotado" en la fila de esa variante.
        self.assertContains(
            respuesta,
            self.fila_de_stock(self.variante_vacia, 'dash-chip--danger', 'Agotado'),
            html=True,
        )
        # En estos datos no hay variantes con stock entre 1 y el límite.
        self.assertNotContains(respuesta, 'dash-chip--warning')
        # Encabezado del panel: cantidad total de variantes con stock bajo.
        self.assertContains(
            respuesta, '<span class="dash-panel__meta">1 variante</span>', html=True
        )

        # D. Últimas ventas: las cuatro, de la más reciente a la más vieja,
        # cada una con su enlace al detalle.
        ventas = (self.venta_hoy_2, self.venta_hoy_1, self.venta_mes, self.venta)
        for venta in ventas:
            self.assertContains(respuesta, f'<td class="dash-strong">#{venta.pk}</td>', html=True)
            self.assertContains(respuesta, f'href="/ventas/{venta.pk}/"')
        posiciones = [html.index(f'<td class="dash-strong">#{venta.pk}</td>') for venta in ventas]
        self.assertEqual(posiciones, sorted(posiciones))

    def test_las_fechas_de_la_plantilla_salen_del_ahora_de_la_vista(self):
        """Subtítulo y enlaces a Ventas usan el MISMO `ahora` que los indicadores.

        Las fechas se muestran en hora argentina. Los casos incluyen el límite
        entre dos días: 23:59 del 30/06 en Argentina ya es 01/07 en UTC.
        """
        casos = [
            # (ahora, subtítulo, desde/hasta de "hoy", desde/hasta de "mes")
            (AHORA, '18/06/2025, 15:00',
             ('2025-06-18', '2025-06-18'), ('2025-06-01', '2025-06-18')),
            # 30/06 23:59 en Argentina = 01/07 02:59 en UTC: sigue siendo junio.
            (datetime(2025, 7, 1, 2, 59, tzinfo=UTC), '30/06/2025, 23:59',
             ('2025-06-30', '2025-06-30'), ('2025-06-01', '2025-06-30')),
            # 01/07 00:00 en Argentina = 01/07 03:00 en UTC: empieza julio.
            (datetime(2025, 7, 1, 3, 0, tzinfo=UTC), '01/07/2025, 00:00',
             ('2025-07-01', '2025-07-01'), ('2025-07-01', '2025-07-01')),
        ]
        self.entrar(self.empleado)
        for ahora, subtitulo, hoy, mes in casos:
            with self.subTest(ahora=ahora.isoformat()):
                respuesta = self.abrir_dashboard(ahora)
                self.assertEqual(respuesta.context['ahora'], ahora)
                self.assertContains(respuesta, f'Ventas y existencias al {subtitulo} h.')
                self.assertContains(
                    respuesta, f'href="/ventas/?desde={hoy[0]}&amp;hasta={hoy[1]}"'
                )
                self.assertContains(
                    respuesta, f'href="/ventas/?desde={mes[0]}&amp;hasta={mes[1]}"'
                )

    def test_el_stock_bajo_se_distingue_del_agotado(self):
        """Stock entre 1 y el límite: chip "Stock bajo". Stock 0: chip "Agotado"."""
        stock_uno = VarianteProducto.objects.create(
            producto=self.producto, codigo='RL-L-R', talle='L', color='Rojo', stock=1,
        )
        stock_en_limite = VarianteProducto.objects.create(
            producto=self.buzo, codigo='BZ-XL', talle='XL', color='Azul', stock=STOCK_BAJO_LIMITE,
        )
        self.entrar(self.empleado)
        respuesta = self.abrir_dashboard()

        for variante in (stock_uno, stock_en_limite):
            with self.subTest(stock=variante.stock):
                self.assertContains(
                    respuesta,
                    self.fila_de_stock(variante, 'dash-chip--warning', 'Stock bajo'),
                    html=True,
                )
        # La agotada conserva su chip rojo.
        self.assertContains(
            respuesta,
            self.fila_de_stock(self.variante_vacia, 'dash-chip--danger', 'Agotado'),
            html=True,
        )
        self.assertContains(respuesta, 'dash-chip--warning', count=2)
        self.assertContains(respuesta, 'dash-chip--danger', count=1)


# ---------------------------------------------------------------------------
# 9. Integración del dashboard en la navegación (templates/base.html)
# ---------------------------------------------------------------------------

class NavegacionDashboardTests(DatosMixin, TestCase):

    ENLACE_RESUMEN = 'class="nav-link" href="/"'
    RESUMEN_ACTIVO = 'class="nav-link is-active" href="/" aria-current="page"'

    def html(self, url):
        return self.client.get(url).content.decode()

    def test_resumen_y_logo_llevan_al_dashboard(self):
        self.entrar(self.empleado)
        html = self.html('/productos/')
        self.assertIn(self.ENLACE_RESUMEN, html)
        self.assertIn('<a class="brand" href="/">', html)
        # El ítem ya no está deshabilitado.
        self.assertNotIn('Próximamente', html)
        self.assertNotIn('is-disabled', html)

    def test_resumen_queda_activo_en_el_dashboard(self):
        for usuario in (self.admin, self.empleado, self.superusuario):
            with self.subTest(usuario=usuario.username):
                self.entrar(usuario)
                respuesta = self.client.get('/')
                self.assertEqual(respuesta.context['seccion_activa'], 'resumen')
                html = respuesta.content.decode()
                self.assertIn(self.RESUMEN_ACTIVO, html)
                # Solo una sección marcada como activa.
                self.assertEqual(html.count('aria-current="page"'), 1)

    def test_las_otras_secciones_siguen_igual(self):
        """Productos, Inventario y Ventas conservan su sección activa y sus enlaces."""
        casos = [
            (self.admin, '/productos/', 'productos', '/productos/'),
            (self.admin, '/productos/inventario/movimientos/', 'inventario',
             '/productos/inventario/movimientos/'),
            (self.empleado, '/productos/stock-bajo/', 'inventario', '/productos/stock-bajo/'),
            (self.empleado, '/ventas/', 'ventas', '/ventas/'),
        ]
        for usuario, url, seccion, enlace_activo in casos:
            with self.subTest(usuario=usuario.username, url=url):
                self.entrar(usuario)
                respuesta = self.client.get(url)
                self.assertEqual(respuesta.status_code, 200)
                self.assertEqual(respuesta.context['seccion_activa'], seccion)
                html = respuesta.content.decode()
                self.assertIn(
                    f'class="nav-link is-active" href="{enlace_activo}" aria-current="page"', html
                )
                # Resumen se ve, pero no está activo.
                self.assertIn(self.ENLACE_RESUMEN, html)
                self.assertNotIn(self.RESUMEN_ACTIVO, html)

    def test_resumen_no_aparece_para_quien_no_puede_ver_el_dashboard(self):
        """Misma regla que la vista: sin grupo autorizado no se muestra el enlace."""
        con_permisos_sin_grupo = User.objects.create_user('suelto', password=CLAVE)
        con_permisos_sin_grupo.user_permissions.set(
            [permiso(p) for p in PERMISOS_DASHBOARD] + [permiso('productos.view_producto')]
        )
        for usuario, url, estado in (
            (self.sin_grupo, '/productos/', 403),          # página 403 con el menú
            (con_permisos_sin_grupo, '/productos/', 200),  # ve Productos, pero no el resumen
        ):
            with self.subTest(usuario=usuario.username):
                self.entrar(usuario)
                respuesta = self.client.get(url)
                self.assertEqual(respuesta.status_code, estado)
                self.assertFalse(respuesta.context['puede_ver_resumen'])
                self.assertNotIn(self.ENLACE_RESUMEN, respuesta.content.decode())
                self.assertEqual(self.client.get('/').status_code, 403)

    def test_el_login_lleva_al_dashboard(self):
        for usuario in ('admin1', 'empleado1', 'root'):
            with self.subTest(usuario=usuario):
                r = self.client.post('/login/', {'username': usuario, 'password': CLAVE})
                self.assertRedirects(r, '/')
                self.client.post('/logout/')

    def test_el_login_respeta_next(self):
        """Si el usuario venía de otra página, vuelve ahí (no al dashboard)."""
        r = self.client.post('/login/?next=/ventas/', {'username': 'empleado1', 'password': CLAVE})
        self.assertRedirects(r, '/ventas/')

    def test_con_sesion_iniciada_el_login_lleva_al_dashboard(self):
        """redirect_authenticated_user=True: /login/ con sesión manda al inicio."""
        self.entrar(self.empleado)
        self.assertRedirects(self.client.get('/login/'), '/')
