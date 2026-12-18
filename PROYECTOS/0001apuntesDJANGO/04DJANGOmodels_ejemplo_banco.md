# Guía: Modelos y admin del proyecto BANCO

Proyecto: **BANCO**

En esta guía revisamos los modelos (`models.py`) y la configuración del admin (`admin.py`) de cada app. Cada `(n)` que aparece en un comentario del código remite a la nota `n` de su paso, donde se explica esa línea.

---

## Qué vamos a hacer

1. Revisar los modelos de la app `cuentas` (`models.py`).
2. Revisar la configuración del admin de `cuentas` (`admin.py`).
3. Revisar los modelos de la app `titulares` (`models.py`).
4. Revisar el admin de `titulares`, con el formulario de selects encadenados.
5. Revisar los modelos y el admin de `geografica`.
6. Revisar el estado de las migraciones.

---

## Conceptos clave

- **Modelo:** clase que representa una tabla de la base de datos. Cada atributo es una columna.
- **Campo:** atributo del modelo (`CharField`, `DecimalField`, `ForeignKey`, etc.) que define el tipo de dato.
- **Relación:** conexión entre modelos. `ForeignKey` (uno a muchos), `OneToOneField` (uno a uno) y `ManyToManyField` (muchos a muchos).
- **Tabla intermedia (`through`):** modelo propio que guarda una relación muchos a muchos con datos extra.
- **Admin:** panel de administración de Django. `ModelAdmin` configura cómo se ve y se edita cada modelo.
- **Inline:** tabla de un modelo relacionado incrustada en la pantalla del modelo principal.
- **Migración:** archivo que Django genera para aplicar en la base los cambios de los modelos.

---

## Paso 1: `cuentas/models.py`

```python
from django.db import models


class Cuenta(models.Model):  # (1)
    numero = models.CharField(max_length=14, unique=True)
    titular = models.ManyToManyField('titulares.Titular',
                                     through='Titularidad',  # (2)
                                     related_name="cuentas"  # (3)
                                     )
    saldo = models.DecimalField(max_digits=12,  # (4)
                                decimal_places=2,
                                default=0)
    activa = models.BooleanField(default=True)

    class Meta:  # (5)
        verbose_name = 'cuenta'
        verbose_name_plural = 'cuentas'
        ordering = ['numero']

    def __str__(self):  # (6)
        return f'Cuenta {self.numero}'


class CuentaAhorro(Cuenta):  # (7)
    tasa_interes_anual = models.DecimalField(max_digits=5,
                                             decimal_places=2,
                                             default=0)

    class Meta:  # (8)
        verbose_name = 'cuenta de ahorro'
        verbose_name_plural = 'cuentas de ahorro'
        ordering = ['numero']

    def __str__(self):
        return f'Caja de ahorro {self.numero}'


class CuentaCorriente(Cuenta):
    limite_descubierto = models.DecimalField(max_digits=12,
                                             decimal_places=2,
                                             default=0)

    class Meta:
        verbose_name = 'cuenta corriente'
        verbose_name_plural = 'cuentas corrientes'
        ordering = ['numero']

    def __str__(self):
        return f'Cuenta corriente {self.numero}'


class Movimiento(models.Model):
    cuenta = models.ForeignKey(Cuenta,  # (9)
                               on_delete=models.PROTECT,
                               related_name='movimientos')

    class Meta:
        verbose_name = 'movimiento'
        verbose_name_plural = 'movimientos'
        ordering = ['-id']

    def __str__(self):
        return f'Movimiento #{self.pk} - {self.cuenta}'


class Titularidad(models.Model):  # (10)
    """Tabla intermedia explicita entre Cuenta y Titular."""
    cuenta = models.ForeignKey(Cuenta,
                               on_delete=models.PROTECT,
                               related_name='titularidades')
    titular = models.ForeignKey('titulares.Titular',  # (11)
                                on_delete=models.PROTECT,
                                related_name='titularidades')
    fecha_alta = models.DateField(auto_now_add=True)  # (12)
    es_principal = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'titularidad'
        verbose_name_plural = 'titularidades'
        constraints = [
            models.UniqueConstraint(fields=['cuenta', 'titular'],  # (13)
                                    name='uniq_cuenta_titular'),
        ]

    def __str__(self):
        return f'{self.titular} - {self.cuenta}'
```

**Qué hay que notar:**

- **(1) `Cuenta`:** cada clase que hereda de `models.Model` es una tabla. `Cuenta` es la tabla padre: `CuentaAhorro` y `CuentaCorriente` la extienden. `unique=True` en `numero` impide dos cuentas con el mismo número.
- **(2) `through='Titularidad'`:** un `ManyToManyField` común crea solo una tabla intermedia sin campos propios. Con `through` usamos nuestro modelo, lo que permite agregar campos a la relación (`fecha_alta`, `es_principal`), elegir el `on_delete` y agregar restricciones. Se escribe como texto porque `Titularidad` se define más abajo. Con un `through` propio, el campo deja de aparecer en el formulario del admin: la relación se edita con el inline (paso 2, nota 14).
- **(3) `related_name="cuentas"`:** permite llegar a la relación desde el otro lado: `titular.cuentas.all()`. Sin `related_name` sería `titular.cuenta_set.all()`.
- **(4) `DecimalField`:** para dinero se usa `DecimalField`, nunca `FloatField`, porque float acumula errores de redondeo. `max_digits=12` y `decimal_places=2` dan un máximo de 9.999.999.999,99. `default=0` evita cuentas sin saldo.
- **(5) `class Meta`:** configuración del modelo, no un dato.
  - `verbose_name` y `verbose_name_plural`: nombres legibles en el admin. Sin ellos, "Titular" se mostraría como "Titulars".
  - `ordering`: orden por defecto. `['numero']` ordena por número. `'-id'` ordena de forma descendente (lo más nuevo primero).
  - `constraints`: restricciones a nivel de base de datos (ver nota 13).
  - Otras opciones frecuentes: `db_table`, `indexes`, `abstract = True`.
- **(6) `__str__`:** texto que representa al objeto. Django lo usa en el admin, en el shell y en las plantillas (`{{ cuenta }}`). Sin `__str__` se vería "Cuenta object (1)".
- **(7) Herencia multitabla:** al heredar de un modelo concreto, Django crea una tabla para el padre y otra para el hijo, unidas por una OneToOne automática. El admin **no** hereda la configuración del padre: cada hijo se registra por separado (paso 2, nota 21).
- **(8) `Meta` repetida:** la `Meta` del padre no se hereda en la herencia multitabla, por eso `ordering` y `verbose_name` se repiten en cada hijo.
- **(9) `Movimiento` con `on_delete=PROTECT`:** cada movimiento pertenece a una cuenta. `PROTECT` impide borrar una cuenta que tenga movimientos (Django lanza `ProtectedError`). En un banco el historial no debe perderse por un borrado accidental. `related_name='movimientos'` permite `cuenta.movimientos.all()`.
  - `CASCADE`: borra también los objetos relacionados.
  - `PROTECT`: impide el borrado si hay objetos relacionados.
  - `SET_NULL`: pone la clave en NULL (requiere `null=True`).
  - `SET_DEFAULT`: pone el valor por defecto.
  - Desde Django 2.0, `on_delete` es obligatorio.
- **(10) `Titularidad`:** es el `through` de `Cuenta.titular`. Cada fila dice "este titular es titular de esta cuenta" y guarda datos propios del vínculo. Es la relación muchos a muchos entre cuentas y titulares.
- **(11) Las dos `ForeignKey` con `PROTECT`:** el `on_delete` se define en las `ForeignKey` de la intermedia, no en el `ManyToManyField`. No se puede borrar una cuenta ni un titular mientras tengan titularidades: primero hay que dar de baja la titularidad. Con `CASCADE` se borraría solo la fila intermedia, nunca el objeto del otro lado. `'titulares.Titular'` va como texto para no importar la otra app y evitar importaciones circulares.
- **(12) `auto_now_add=True`:** Django completa la fecha al crear el registro y no se puede editar a mano. Por eso en el inline aparece como solo lectura (paso 2, nota 17).
- **(13) `UniqueConstraint`:** no puede haber dos filas con el mismo par cuenta + titular. El `name` debe ser único en toda la base.

---

## Paso 2: `cuentas/admin.py`

```python
from django.contrib import admin

from .models import (Cuenta, CuentaAhorro, CuentaCorriente, Movimiento,
                     Titularidad)


class TitularidadInline(admin.TabularInline):  # (14)
    model = Titularidad
    extra = 1  # (15)
    autocomplete_fields = ['titular']   # buscador por nombre / DNI / CUIT  # (16)
    readonly_fields = ['fecha_alta']  # (17)


class CuentaAdmin(admin.ModelAdmin):  # (18)
    inlines = [TitularidadInline]  # (19)


admin.site.register(Cuenta, CuentaAdmin)  # (20)
admin.site.register(CuentaAhorro, CuentaAdmin)  # (21)
admin.site.register(CuentaCorriente, CuentaAdmin)
admin.site.register(Movimiento)  # (22)
admin.site.register(Titularidad)  # (23)
```

**Qué hay que notar:**

- **(14) Inline:** es una tabla de filas de un modelo relacionado, incrustada en la pantalla de edición del modelo principal. Al abrir una cuenta en el admin se ve así:

  ```
  Cuenta
    Número:  [ 12345678901234 ]
    Saldo:   [ 0.00 ]
    Activa:  [x]

  Titularidades                      <- el inline
    Titular        | Es principal | Eliminar
    [ Ana García ] | [x]          | [ ]
    [ Pérez S.A. ] | [ ]          | [ ]
    [ ---------- ] | [ ]          | [ ]      <- fila vacía (extra = 1)
  ```

  `TabularInline` muestra cada registro en una fila horizontal. `StackedInline` apila los campos de cada registro verticalmente.
- **(15) `extra = 1`:** cantidad de filas vacías listas para cargar un titular nuevo. Con `extra = 0` solo se ven las existentes.
- **(16) `autocomplete_fields`:** reemplaza el desplegable por un buscador. Para que funcione, `TitularAdmin` debe tener `search_fields` (paso 4, nota 31). Así se busca por DNI, CUIT o parte del nombre.
- **(17) `readonly_fields`:** muestra el campo sin permitir editarlo. Es necesario para `fecha_alta` porque tiene `auto_now_add=True`; si no se declara, no aparece en el formulario.
- **(18) `CuentaAdmin(admin.ModelAdmin)`:** `ModelAdmin` trae el comportamiento por defecto (listado, alta, edición y borrado). Se escribe solo lo que se quiere personalizar. El nombre sigue la convención modelo + "Admin".
- **(19) `inlines`:** en la pantalla de edición de una cuenta, muestra debajo la tabla de titularidades. Con un `through` personalizado es la única forma de editar los titulares desde la cuenta.
- **(20) `admin.site.register`:** pone el modelo en `/admin/`. Con dos argumentos usa la clase de configuración indicada. Forma equivalente con decorador:

  ```python
  @admin.register(Cuenta)
  class CuentaAdmin(admin.ModelAdmin):
      inlines = [TitularidadInline]
  ```

- **(21) Una sola clase para tres modelos:** `CuentaAhorro` y `CuentaCorriente` son modelos distintos y necesitan su propio `register`. Se reutiliza `CuentaAdmin` para que los tres muestren el inline.
- **(22) `Movimiento`:** se registra con la configuración por defecto.
- **(23) `Titularidad` registrada:** queda disponible como listado propio. Es opcional: la carga normal se hace desde el inline.

---

## Paso 3: `titulares/models.py`

```python
from django.core.exceptions import ObjectDoesNotExist
from django.db import models


class Titular(models.Model):  # (24)
    nombre = models.CharField(max_length=100)
    email = models.EmailField(blank=True)
    telefono = models.CharField(max_length=30, blank=True)

    class Meta:
        verbose_name = 'titular'
        verbose_name_plural = 'titulares'
        ordering = ['nombre']

    def __str__(self):
        # Si el titular es persona fisica o juridica, muestra el detalle con
        # DNI o CUIT (asi se ve en el buscador del admin y en los desplegables).
        for relacion in ('personafisica', 'personajuridica'):  # (25)
            try:
                return str(getattr(self, relacion))
            except ObjectDoesNotExist:
                continue
        return self.nombre


class PersonaFisica(Titular):  # (26)
    apellido = models.CharField(max_length=100)
    dni = models.CharField(max_length=8, unique=True)  # (27)
    edad = models.IntegerField()

    class Meta:
        verbose_name = 'persona física'
        verbose_name_plural = 'personas físicas'
        ordering = ['apellido', 'nombre']

    def __str__(self):
        return f'{self.apellido}, {self.nombre} (DNI {self.dni})'


class PersonaJuridica(Titular):
    cuit = models.CharField(max_length=11, unique=True)

    class Meta:
        verbose_name = 'persona jurídica'
        verbose_name_plural = 'personas jurídicas'
        ordering = ['nombre']

    def __str__(self):
        return f'{self.nombre} (CUIT {self.cuit})'


class Domicilio(models.Model):
    titular = models.OneToOneField('titulares.Titular',  # (28)
                                   on_delete=models.CASCADE,
                                   related_name="domicilio"
                                   )
    localidad = models.ForeignKey('geografica.Localidad',  # (29)
                                  on_delete=models.PROTECT,
                                  related_name='domicilios'
                                  )
    calle = models.CharField(max_length=150)
    altura = models.CharField(max_length=10)
    piso = models.CharField(max_length=10, blank=True)
    departamento = models.CharField(max_length=10, blank=True)

    class Meta:
        verbose_name = 'domicilio'
        verbose_name_plural = 'domicilios'

    def __str__(self):
        direccion = f'{self.calle} {self.altura}'
        if self.piso:
            direccion += f', piso {self.piso}'
        if self.departamento:
            direccion += f', depto. {self.departamento}'
        return f'{direccion} - {self.localidad}'
```

**Qué hay que notar:**

- **(24) `Titular`:** modelo base con lo común (nombre, email, teléfono). `PersonaFisica` y `PersonaJuridica` heredan de él y agregan sus campos. Así una cuenta o un domicilio se relaciona con "un Titular", sin importar de qué tipo sea.
- **(25) `__str__` de `Titular`:** prueba primero `personafisica` y después `personajuridica`. Si existe, devuelve el texto de esa subclase; si no, devuelve el nombre. `getattr` lanza `ObjectDoesNotExist` cuando el titular es del otro tipo, por eso el `try/except`. Gracias a esto el DNI o el CUIT se ven en el buscador y en los desplegables.
- **(26) `PersonaFisica(Titular)`:** en la base hay dos tablas unidas: `titulares_titular` y `titulares_personafisica`. Desde un titular se llega a su versión específica con `titular.personafisica`.
- **(27) `dni` como `CharField`:** se guarda como texto para tratarlo como identificador (no se suma) y conservar los ceros a la izquierda. `unique=True` impide cargar el mismo DNI dos veces.
- **(28) `Domicilio.titular`:** `OneToOneField` significa que cada titular tiene como máximo un domicilio. `CASCADE` borra el domicilio junto con su titular, porque no tiene sentido sin él.
- **(29) `Domicilio.localidad`:** muchos domicilios pueden estar en la misma localidad. `PROTECT` impide borrar una localidad que tenga domicilios cargados. Se usa el texto `'geografica.Localidad'` para no importar la otra app.

---

## Paso 4: `titulares/admin.py`

```python
from django import forms
from django.contrib import admin
from django.http import JsonResponse, HttpResponseForbidden
from django.urls import path, reverse

from geografica.models import Provincia, Departamento, Localidad

from .models import Titular, PersonaFisica, PersonaJuridica, Domicilio


@admin.register(Titular)  # (30)
class TitularAdmin(admin.ModelAdmin):
    # Necesario para que Domicilio pueda usar autocomplete_fields = ['titular'].
    # Permite buscar por nombre, por DNI (persona fisica) o por CUIT (persona juridica).
    search_fields = ['nombre', 'personafisica__dni', 'personajuridica__cuit']  # (31)

    def get_queryset(self, request):  # (32)
        # Evita una consulta por fila al armar el texto "Apellido, Nombre (DNI ...)".
        return super().get_queryset(request).select_related('personafisica', 'personajuridica')


@admin.register(PersonaFisica)
class PersonaFisicaAdmin(admin.ModelAdmin):
    search_fields = ['nombre', 'apellido', 'dni']


@admin.register(PersonaJuridica)
class PersonaJuridicaAdmin(admin.ModelAdmin):
    search_fields = ['nombre', 'cuit']


class DomicilioAdminForm(forms.ModelForm):  # (33)
    """Selects encadenados: Provincia -> Partido/Departamento -> Localidad.

    sel_provincia y sel_departamento no son campos del modelo: sirven solo para
    filtrar. Lo que se guarda es Domicilio.localidad.
    (No se llama "departamento" porque Domicilio ya tiene un campo
    "departamento" que es la unidad dentro del edificio.)
    """
    sel_provincia = forms.ModelChoiceField(  # (34)
        queryset=Provincia.objects.all(),
        label='Provincia',
    )
    sel_departamento = forms.ModelChoiceField(
        queryset=Departamento.objects.none(),
        label='Partido / departamento',
    )

    class Meta:
        model = Domicilio
        fields = '__all__'

    class Media:  # (35)
        js = ('titulares/js/geo_cascada.js',)

    def __init__(self, *args, **kwargs):  # (36)
        super().__init__(*args, **kwargs)

        provincia_id = departamento_id = None
        if self.is_bound:
            provincia_id = self.data.get(self.add_prefix('sel_provincia')) or None
            departamento_id = self.data.get(self.add_prefix('sel_departamento')) or None
        elif self.instance.pk and self.instance.localidad_id:
            depto = self.instance.localidad.localidad  # FK Localidad -> Departamento
            provincia_id, departamento_id = depto.provincia_id, depto.pk
            self.initial['sel_provincia'] = provincia_id
            self.initial['sel_departamento'] = departamento_id

        try:
            self.fields['sel_departamento'].queryset = (
                Departamento.objects.filter(provincia_id=int(provincia_id))
                if provincia_id else Departamento.objects.none())
            self.fields['localidad'].queryset = (
                Localidad.objects.filter(localidad_id=int(departamento_id))
                if departamento_id else Localidad.objects.none())
        except (TypeError, ValueError):
            self.fields['sel_departamento'].queryset = Departamento.objects.none()
            self.fields['localidad'].queryset = Localidad.objects.none()

        self.fields['localidad'].label = 'Localidad'
        self.fields['sel_provincia'].widget.attrs['data-url'] = reverse(  # (37)
            'admin:titulares_domicilio_departamentos')
        self.fields['sel_departamento'].widget.attrs['data-url'] = reverse(
            'admin:titulares_domicilio_localidades')


@admin.register(Domicilio)
class DomicilioAdmin(admin.ModelAdmin):  # (38)
    form = DomicilioAdminForm
    autocomplete_fields = ['titular']  # buscador por nombre / DNI / CUIT
    fields = ('titular', 'sel_provincia', 'sel_departamento', 'localidad',
              'calle', 'altura', 'piso', 'departamento')
    list_display = ('titular', 'calle', 'altura', 'localidad')

    def get_urls(self):  # (39)
        extra = [
            path('departamentos/',
                 self.admin_site.admin_view(self.departamentos_json),
                 name='titulares_domicilio_departamentos'),
            path('localidades/',
                 self.admin_site.admin_view(self.localidades_json),
                 name='titulares_domicilio_localidades'),
        ]
        return extra + super().get_urls()

    def _json(self, request, queryset):  # (40)
        if not self.has_view_or_change_permission(request):
            return HttpResponseForbidden()
        return JsonResponse({'items': [{'id': o.pk, 'nombre': o.nombre}
                                       for o in queryset.order_by('nombre')]})

    def departamentos_json(self, request):
        pid = request.GET.get('provincia', '')
        qs = Departamento.objects.filter(provincia_id=pid) if pid.isdigit() else Departamento.objects.none()
        return self._json(request, qs)

    def localidades_json(self, request):
        did = request.GET.get('departamento', '')
        qs = Localidad.objects.filter(localidad_id=did) if did.isdigit() else Localidad.objects.none()
        return self._json(request, qs)
```

**Qué hay que notar:**

- **(30) `@admin.register(Titular)`:** es lo mismo que `admin.site.register(Titular, TitularAdmin)`, escrito como decorador.
- **(31) `search_fields`:** define dónde busca la caja de búsqueda. `'personafisica__dni'` y `'personajuridica__cuit'` usan el doble guion bajo para entrar a la tabla hija. Sin `search_fields` no funciona el `autocomplete_fields` del paso 2.
- **(32) `get_queryset` con `select_related`:** el texto "Apellido, Nombre (DNI ...)" necesita leer la tabla hija. `select_related` trae esos datos con un JOIN en la misma consulta, en lugar de una consulta por fila.
- **(33) `DomicilioAdminForm`:** formulario propio que hereda de `ModelForm`. Permite elegir la localidad en cascada: Provincia → Partido → Localidad. Conserva los campos del modelo y agrega dos auxiliares.
- **(34) `sel_provincia` y `sel_departamento`:** no se guardan en la base; solo sirven para filtrar. `sel_departamento` arranca vacío (`.none()`) y se llena según la provincia elegida. No se llama "departamento" para no pisar el campo `departamento` del domicilio (piso y departamento del edificio).
- **(35) `class Media`:** indica qué JavaScript carga el admin con este formulario. `geo_cascada.js` escucha los cambios de provincia y de partido, pide la lista siguiente al servidor (nota 39) y rellena el select.
- **(36) `__init__` del formulario:** decide qué opciones tiene cada select según el caso:
  - Formulario enviado: toma provincia y partido de los datos recibidos.
  - Edición de un domicilio existente: deduce provincia y partido desde la localidad guardada, para que los tres selects aparezcan completos.
  - Alta nueva: partido y localidad quedan vacíos hasta elegir provincia.

  Al limitar `localidad` al partido elegido, Django rechaza una localidad de otro partido. El `try/except` evita errores con valores que no son números.
- **(37) `data-url`:** `reverse()` arma la dirección de cada endpoint a partir de su nombre (nota 39). El JavaScript la lee del atributo `data-url` para saber a dónde pedir los datos.
- **(38) `DomicilioAdmin`:** `form` usa el formulario propio; `autocomplete_fields` busca el titular por nombre, DNI o CUIT; `fields` define el orden de los campos e incluye los auxiliares; `list_display` define las columnas del listado.
- **(39) `get_urls`:** agrega dos direcciones al admin de domicilios, `departamentos/` y `localidades/`, que devuelven JSON para el JavaScript. `admin_view()` exige estar logueado en el admin. Las rutas propias van antes de `super().get_urls()` para que no las tape una genérica.
- **(40) Vistas JSON:** reciben el id elegido (`?provincia=...` o `?departamento=...`) y devuelven `{"items": [{"id": ..., "nombre": ...}]}` ordenado por nombre. `isdigit()` evita consultas con valores raros. `_json` verifica el permiso antes de responder.

---

## Paso 5: `geografica/models.py`

```python
from django.db import models


class Provincia(models.Model):  # (41)
    codigo_georef = models.CharField(max_length=2, unique=True)
    categoria = models.CharField(max_length=100, blank=True)
    nombre = models.CharField(max_length=100)

    class Meta:
        verbose_name = 'provincia'
        verbose_name_plural = 'provincias'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Departamento(models.Model):
    codigo_georef = models.CharField(max_length=20, unique=True)
    categoria = models.CharField(max_length=100, blank=True)
    nombre = models.CharField(max_length=100)
    provincia = models.ForeignKey(Provincia, on_delete=models.PROTECT)  # (42)

    class Meta:
        verbose_name = 'departamento'
        verbose_name_plural = 'departamentos'
        ordering = ['nombre']

    def __str__(self):
        return f'{self.nombre} ({self.provincia})'


class Localidad(models.Model):
    codigo_georef = models.CharField(max_length=20, unique=True)
    categoria = models.CharField(max_length=100, blank=True)
    nombre = models.CharField(max_length=100)
    localidad = models.ForeignKey(Departamento,  # (43)
                                  on_delete=models.PROTECT,
                                  related_name='localidades'
                                  )

    class Meta:
        verbose_name = 'localidad'
        verbose_name_plural = 'localidades'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre
```

**Qué hay que notar:**

- **(41) `Provincia`:** `codigo_georef` es el código oficial de Georef: 2 dígitos para provincia (06 = Buenos Aires), 5 para departamento (06441 = La Plata) y 7 u 8 para localidad (06441030 = La Plata). Se guarda como texto para conservar los ceros iniciales. La jerarquía es Provincia → Departamento (partido) → Localidad.
- **(42) `Departamento.provincia`:** cada departamento pertenece a una provincia. `PROTECT` impide borrar una provincia que todavía tenga departamentos.
- **(43) `Localidad.localidad`:** el campo se llama "localidad", pero apunta a `Departamento`, lo que resulta confuso. Sería más claro llamarlo `departamento`. Si se renombra, hay que generar una migración y ajustar los filtros del admin de titulares (`Localidad.objects.filter(localidad_id=...)`).

---

## Paso 6: `geografica/admin.py`

```python
from django.contrib import admin

from .models import Provincia, Departamento, Localidad

admin.site.register(Provincia)  # (44)
admin.site.register(Departamento)
admin.site.register(Localidad)
```

**Qué hay que notar:**

- **(44) Registro simple:** los tres modelos se registran con la configuración por defecto. Sirven para consultar y editar los datos geográficos desde el admin, y los selects encadenados de Domicilio se apoyan en estas tablas.

---

## Paso 7: estado de la base y de las migraciones

- Al cambiar `Cuenta.titular` a `through=Titularidad` hay que generar una migración y revisarla antes de aplicarla.
- Django no permite convertir un ManyToMany común en uno con `through` con un `AlterField` simple. El patrón es: crear el modelo intermedio, copiar los datos (`RunPython`), quitar el campo viejo y agregar el nuevo con `through`.
- Siguen pendientes migraciones de "Meta options" (`verbose_name` y `ordering`) en las tres apps. No modifican la base. Se generan con:

  ```bash
  python manage.py makemigrations
  ```


---

## Resumen

| Concepto | Dónde se usa | Para qué |
|---|---|---|
| `Modelo` / `Campo` | `models.py` | Definir tablas y columnas |
| `ForeignKey` / `OneToOneField` | `models.py` | Relaciones uno a muchos y uno a uno |
| `through` | `Cuenta.titular` | Tabla intermedia con datos propios |
| `on_delete` | Relaciones | Qué pasa al borrar un objeto relacionado |
| `ModelAdmin` / `register` | `admin.py` | Configurar y mostrar cada modelo en el admin |
| `Inline` | `cuentas/admin.py` | Editar titularidades dentro de la cuenta |
| `makemigrations` | Terminal | Generar migraciones tras cambiar modelos |

En la próxima clase vamos a ver cómo estas tablas se conectan con las vistas y los templates.
