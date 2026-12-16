# TUTORIAL PARA TU PROYECTO

Guía paso a paso: **BANCO desde cero** (formularios, validaciones, cuentas, login y portal del titular).

Proyecto: **BANCO**
Apps: `accesos`, `titulares`, `cuentas`, `geografica`, `portal`, y el proyecto `banco`.

Esta guía arranca de una carpeta vacía y termina con el proyecto en el estado actual. Cada paso explica **qué se hace, por qué, qué hace cada función y cada clase**, y cómo comprobar que quedó bien. El código que aparece es el que hay que copiar.

> **Qué cambió respecto de la versión anterior de esta guía:** el CUIL (persona física) y el CUIT (persona jurídica) ya no son dos campos. Una persona física tiene CUIT igual a su CUIL, así que hay **un solo campo, `cuit_cuil`**, en el modelo base `Titular`. Es **obligatorio** (no admite nulo ni vacío) y se valida igual para todos los titulares. Nunca se distingue si el número es "CUIT" o "CUIL".

> Todo se ejecuta desde la carpeta que contiene `manage.py`, con el Python del entorno virtual: `..\.venv\Scripts\python.exe`.

---

## Mapa final de carpetas

```
banco - practica/                ← carpeta raíz del trabajo (acá vive el entorno virtual)
├── .venv/                       ← entorno virtual (PASO 0)
└── banco/                       ← carpeta que contiene manage.py
    ├── manage.py
    ├── db.sqlite3               ← base de datos (se crea con migrate)
    ├── banco/                   ← configuración del proyecto
    │   ├── settings.py
    │   ├── urls.py
    │   ├── views.py             ← inicio y gestión
    │   ├── permisos.py          ← decorador solo_staff
    │   └── formularios.py       ← EstiloBootstrapMixin
    ├── accesos/                 ← login por DNI, PerfilSeguridad, bloqueo, clave vencida (paso 15)
    │   ├── models.py
    │   ├── forms.py
    │   ├── middleware.py
    │   ├── views.py
    │   ├── urls.py
    │   ├── admin.py
    │   └── tests/
    ├── portal/                  ← área del titular: "Mi banco" (paso 16)
    │   ├── views.py
    │   ├── urls.py
    │   └── tests/
    ├── geografica/              ← Provincia, Departamento, Localidad
    ├── titulares/               ← Titular, PersonaFisica, PersonaJuridica, Domicilio
    │   ├── models.py
    │   ├── validadores.py       ← validación de CUIT/CUIL
    │   ├── forms.py
    │   ├── views.py
    │   ├── urls.py
    │   ├── admin.py
    │   ├── migrations/
    │   └── tests/
    ├── cuentas/                 ← Cuenta, CuentaAhorro, CuentaCorriente, Movimiento, Titularidad
    │   ├── models.py
    │   ├── forms.py
    │   ├── views.py
    │   ├── urls.py
    │   ├── admin.py
    │   ├── datos_prueba.py
    │   ├── management/commands/crear_datos_prueba.py
    │   ├── static/cuentas/js/buscar_titulares.js
    │   └── tests/
    ├── templates/               ← plantillas HTML del proyecto
    │   ├── base.html
    │   ├── inicio.html
    │   ├── accesos/login.html, accesos/cambiar_clave.html
    │   ├── crud/formulario.html, crud/confirmar.html
    │   ├── portal/inicio.html, portal/cuenta.html
    │   ├── titulares/...
    │   └── cuentas/...
    └── static/                  ← archivos estáticos (CSS, JS propio, imágenes)
        └── js/main.js
```

---

## Conceptos clave

- **Proyecto y app:** el *proyecto* (`banco`) es la configuración general. Una *app* (`titulares`, `cuentas`) es un módulo con su propio modelo, formularios, vistas y pruebas. Una app se registra en `INSTALLED_APPS`.
- **Modelo (`models.py`):** clase Python que Django convierte en una tabla. Cada atributo `models.X` es una columna.
- **Migración:** archivo generado por Django que describe un cambio en las tablas. `makemigrations` lo crea; `migrate` lo aplica a la base.
- **Herencia multi-tabla:** `PersonaFisica` hereda de `Titular`. Cada hija tiene su tabla con sus campos y otra fila en la tabla del padre, unidas por la misma clave.
- **Formulario (`forms.py`):** valida los datos antes de guardar. `clean_<campo>()` valida un campo; `clean()` valida datos cruzados entre campos.
- **`ValidationError`:** excepción que lleva un mensaje de error al formulario o al admin.
- **Dígito verificador:** último dígito del CUIT/CUIL, calculado con pesos sobre los diez primeros. Detecta errores de tipeo sin consultar la base.
- **Borrado lógico:** el registro nunca se elimina. Se marca como suspendido con una fecha (`activo = False`, `fecha_suspension`).
- **Vista (`views.py`):** función que recibe un pedido (`request`) y devuelve una respuesta (página, redirección o JSON).
- **Decorador:** función que envuelve a otra para agregarle un comportamiento. `@solo_staff` lo usamos para restringir pantallas.
- **Formset:** conjunto de formularios de un inline del admin. Sirve para exigir, por ejemplo, al menos un titular por cuenta.
- **JSON para el buscador:** la vista responde datos en JSON y el JavaScript arma la pantalla sin recargarla.

---

## PASO 0: Iniciar el proyecto y configuraciones iniciales

**Objetivo:** dejar un proyecto Django que arranca, con entorno virtual, apps creadas y `settings.py` listo para las plantillas, los archivos estáticos y el idioma argentino.

**Trabajamos en:** la terminal (PowerShell) y `banco\banco\settings.py`.

### 0.1 Crear la carpeta de trabajo y el entorno virtual

```powershell
mkdir "C:\Users\cuale\Desktop\proyectos\banco - practica"
cd "C:\Users\cuale\Desktop\proyectos\banco - practica"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install "Django==6.1.2"
```

**Qué hace cada comando:**

- `python -m venv .venv` crea un **entorno virtual**: una copia aislada de Python donde se instalan las librerías de este proyecto. Así no se mezclan con otros proyectos.
- `.venv\Scripts\python.exe -m pip install ...` instala las librerías **usando el Python del entorno**. No hace falta activarlo: siempre se llama por la ruta completa.
- `Django==6.1.2` fija la versión. Es la que usa este proyecto; instalar otra puede cambiar comportamientos.

> Si preferís activarlo, `.\.venv\Scripts\Activate.ps1` (si PowerShell bloquea scripts, ejecutar una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`). Después de activarlo, `python` ya apunta al entorno.

### 0.2 Crear el proyecto y las apps

```powershell
..\.venv\Scripts\python.exe -m django --version
..\.venv\Scripts\python.exe -m django startproject banco
cd banco
..\.venv\Scripts\python.exe manage.py startapp geografica
..\.venv\Scripts\python.exe manage.py startapp titulares
..\.venv\Scripts\python.exe manage.py startapp cuentas
```

**Qué hace cada comando:**

- `django-admin startproject banco` crea la carpeta `banco\` (la del proyecto) con `manage.py`, y dentro otra carpeta `banco\banco\` con `settings.py`, `urls.py`, `wsgi.py` y `asgi.py`.
  - `manage.py` es la herramienta de comandos del proyecto: `runserver`, `migrate`, `makemigrations`, `test`.
  - `settings.py` es la configuración central.
  - `urls.py` es la tabla de rutas (qué URL atiende qué vista).
- `startapp <nombre>` crea una carpeta con los archivos de una app: `models.py`, `views.py`, `admin.py`, `apps.py`, `tests.py` y `migrations/`.

> En este proyecto `tests.py` se reemplaza por una carpeta `tests/` con varios archivos. Borrar `tests.py` de cada app y crear la carpeta `tests/` con un `__init__.py` vacío.

Después de `startapp`, la estructura queda así:

```
banco/
├── manage.py
├── banco/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── geografica/
├── titulares/
└── cuentas/
```

### 0.3 Carpetas de plantillas y estáticos

Crear, dentro de `banco\banco\` (la carpeta que contiene `manage.py`):

```powershell
mkdir templates
mkdir templates\crud
mkdir templates\titulares
mkdir templates\cuentas
mkdir static
mkdir static\css
mkdir static\js
mkdir static\img
```

- `templates/` guarda las plantillas HTML compartidas (`base.html`, `inicio.html`, `crud/formulario.html`). Las de cada app van en subcarpetas con su nombre.
- `static/` guarda CSS, JavaScript e imágenes propios. Los archivos de cada app van en `app/static/app/...` (por ejemplo, `cuentas/static/cuentas/js/buscar_titulares.js`).

Los archivos `base.html` y `crud/formulario.html` se construyen en los apuntes de plantillas (06 y 07). Acá solo los nombramos porque las vistas los usan.

### 0.4 Configurar `settings.py`

Abrir `banco\banco\settings.py` y dejar estas partes como se indica. El resto del archivo se deja como lo genera Django.

```python
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Clave secreta del proyecto. En producción va en una variable de entorno, nunca en el código.
SECRET_KEY = 'cambiar-por-una-clave-larga-y-aleatoria'

# En desarrollo: True. En producción: False.
DEBUG = True

ALLOWED_HOSTS = []

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'cuentas',
    'titulares',
    'geografica',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'banco.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

LANGUAGE_CODE = 'es-ar'
TIME_ZONE = 'America/Argentina/Buenos_Aires'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
```

**Qué hace cada bloque:**

| Configuración | Para qué sirve |
|---|---|
| `BASE_DIR` | Ruta absoluta a la carpeta `banco\banco\`. Todas las rutas del proyecto se arman desde acá, así el proyecto funciona en cualquier carpeta. |
| `SECRET_KEY` | Firma cookies y tokens. Si se filtra, alguien puede falsificar sesiones. |
| `DEBUG` | Muestra errores detallados. Nunca `True` en producción. |
| `INSTALLED_APPS` | Lista de apps que Django carga. Si una app no está acá, sus modelos y plantillas no existen para Django. |
| `MIDDLEWARE` | Capas que procesan cada pedido antes y después de la vista. Por ejemplo, `CsrfViewMiddleware` protege los formularios contra pedidos falsificados. |
| `ROOT_URLCONF` | Archivo de rutas principal: `banco/urls.py`. |
| `TEMPLATES['DIRS']` | Carpetas donde Django busca plantillas (`templates/`). `APP_DIRS: True` además busca dentro de cada app. |
| `DATABASES` | SQLite: la base es un archivo (`db.sqlite3`). Para MySQL se cambia `ENGINE` y los datos de conexión. |
| `LANGUAGE_CODE` / `TIME_ZONE` | Idioma de los mensajes de Django y zona horaria local. Con `USE_TZ = True`, las fechas se guardan en UTC y se muestran en la zona configurada. |
| `STATICFILES_DIRS` | Carpetas extra donde Django busca archivos estáticos (`static/`). |

> El login, el hash de claves y el bloqueo de intentos se agregan en el PASO 15 de esta guía.

### 0.5 Crear la base y probar el arranque

```powershell
..\.venv\Scripts\python.exe manage.py migrate
..\.venv\Scripts\python.exe manage.py createsuperuser
..\.venv\Scripts\python.exe manage.py runserver
```

**Qué hace cada comando:**

- `migrate` crea las tablas de las apps instaladas de Django (usuarios, sesiones, admin). Todavía no hay tablas de titulares ni de cuentas.
- `createsuperuser` crea el primer usuario administrador. Lo usamos para entrar al admin de Django.
- `runserver` levanta el servidor de desarrollo en `http://127.0.0.1:8000/`.

**Cómo comprobarlo:**

1. Abrir `http://127.0.0.1:8000/admin/`. Debe mostrar la pantalla de ingreso del admin.
2. Entrar con el superusuario. Debe verse el panel con "Grupos" y "Usuarios".
3. Cortar el servidor con `Ctrl + C`.

**Qué hay que notar:**

- Si `runserver` falla con `ModuleNotFoundError`, revisar que el nombre de la app en `INSTALLED_APPS` coincida con la carpeta.
- Si falla con `TemplateDoesNotExist`, revisar que `templates/` exista y esté en `TEMPLATES['DIRS']`.

---

## PASO 1: Helper de estilos de formularios

**Objetivo:** que todos los campos tengan clases de Bootstrap sin repetir código en cada formulario.

**Trabajamos en:** `banco\banco\formularios.py` (archivo nuevo).

1. Crear `banco/formularios.py` con:

   ```python
   from django import forms


   class EstiloBootstrapMixin:
       """Agrega las clases de Bootstrap a todos los campos del formulario.

       Así no repetimos class="form-control" en cada campo de cada formulario:
       si cambia el estilo, se cambia acá.
       """

       def __init__(self, *args, **kwargs):
           super().__init__(*args, **kwargs)
           for campo in self.fields.values():
               widget = campo.widget
               if isinstance(widget, forms.CheckboxInput):
                   clase = 'form-check-input'
               elif isinstance(widget, forms.Select):
                   clase = 'form-select'
               else:
                   clase = 'form-control'
               widget.attrs['class'] = clase
   ```

**Qué hace este paso y por qué:**

Cada campo de un formulario Django se dibuja con un **widget** (el HTML que se muestra). Bootstrap necesita que ese HTML lleve una clase CSS. Si cada formulario repitiera `attrs={'class': 'form-control'}`, habría que tocar muchos archivos para cambiar el estilo. Con un mixin, el estilo se define en un solo lugar.

**Cada parte del código:**

- `class EstiloBootstrapMixin:` es un **mixin**: una clase pensada para sumarse a otra por herencia. No sirve sola. Se usa así: `class PersonaFisicaForm(EstiloBootstrapMixin, forms.ModelForm)`.
- `__init__(self, *args, **kwargs)`: se ejecuta al crear el formulario. `*args` y `**kwargs` aceptan cualquier parámetro (datos POST, instancia a editar) y se los pasan a Django sin cambiarlos.
- `super().__init__(*args, **kwargs)`: **tiene que ir primero**. Es la línea que hace que Django arme la lista `self.fields`. Si recorriéramos los campos antes, estarían vacíos.
- `for campo in self.fields.values():` recorre todos los campos del formulario.
- `widget = campo.widget`: el widget es el HTML del campo (un `<input>`, un `<select>`, un checkbox).
- `isinstance(widget, forms.CheckboxInput)` pregunta si el widget es una casilla. Los tres `if` distinguen:
  - casillas → `form-check-input`
  - desplegables (`Select`) → `form-select`, que muestra la flecha
  - el resto (texto, número, fecha) → `form-control`
- `widget.attrs['class'] = clase` agrega la clase al HTML del campo.

**Cómo comprobarlo:** en el shell de Django, `from banco.formularios import EstiloBootstrapMixin` no debe dar error. Cuando existan los formularios del paso 5, los campos mostrarán el estilo de Bootstrap.

**Qué hay que notar:**

- El orden importa: `super().__init__()` primero, después el recorrido.
- Un mixin no reemplaza a `forms.Form`: se combina con él.

---

## PASO 2: App `geografica` (referencia rápida)

**Objetivo:** tener las tablas de provincias, departamentos (partidos) y localidades, que usa el domicilio de un titular.

**Trabajamos en:** `geografica/models.py`. El detalle de estos modelos y la carga de datos están en los apuntes 03 a 05. Acá solo necesitamos saber cómo se relacionan:

- `Departamento` tiene una clave foránea a `Provincia`. Su atributo es `provincia`, y el id se usa como `provincia_id`.
- `Localidad` tiene una clave foránea a `Departamento`. El campo se llama `localidad` (así lo nombró el proyecto), y el id es `localidad_id`.

Las consultas del formulario de domicilio usan esas relaciones:

```python
Departamento.objects.filter(provincia_id=provincia_id)   # departamentos de una provincia
Localidad.objects.filter(localidad_id=departamento_id)    # localidades de un departamento
```

**Qué hay que notar:**

- Los modelos de `geografica` no se tocan en esta guía. Solo se usan.
- Se crean con `makemigrations geografica` y `migrate` (paso 13), igual que las demás apps.

---

## PASO 3: Modelo de titulares (herencia)

**Objetivo:** un titular base con los datos comunes (incluido el CUIT/CUIL), y dos tipos: persona física y persona jurídica. Y un domicilio para cada titular.

**Trabajamos en:** `titulares/models.py`.

1. Reemplazar `titulares/models.py` por:

   ```python
   from django.core.exceptions import ObjectDoesNotExist
   from django.db import models
   from django.utils import timezone

   from .validadores import validar_cuit_cuil


   class Titular(models.Model):
       nombre = models.CharField(max_length=100)
       # CUIT y CUIL son el mismo número: una persona física tiene CUIT igual a su CUIL.
       # Por eso hay un solo campo, obligatorio y único, para todos los titulares.
       cuit_cuil = models.CharField('CUIT/CUIL', max_length=11, unique=True,
                                    validators=[validar_cuit_cuil])
       email = models.EmailField(blank=True)
       telefono = models.CharField(max_length=30, blank=True)
       # Los borrados son lógicos: el titular nunca se elimina. Suspendido = activo False.
       activo = models.BooleanField(default=True)
       fecha_suspension = models.DateTimeField(null=True, blank=True)

       class Meta:
           verbose_name = 'titular'
           verbose_name_plural = 'titulares'
           ordering = ['nombre']

       def __str__(self):
           # Si el titular es persona fisica o juridica, muestra el detalle con
           # DNI o CUIT/CUIL (asi se ve en el buscador del admin y en los desplegables).
           for relacion in ('personafisica', 'personajuridica'):
               try:
                   return str(getattr(self, relacion))
               except ObjectDoesNotExist:
                   continue
           return self.nombre

       @property
       def estado(self):
           return 'Activo' if self.activo else 'Suspendido'

       def _ajustar_cuentas(self):
           # Si un titular queda suspendido, suspendemos las cuentas
           # que no tengan ningún otro titular activo. Las cuentas compartidas siguen activas.
           for cuenta in self.cuentas.all():
               if cuenta.activa and not cuenta.tiene_titular_activo():
                   cuenta.suspender()

       def suspender(self):
           self.activo = False
           self.fecha_suspension = timezone.now()
           self.save(update_fields=['activo', 'fecha_suspension'])
           self._ajustar_cuentas()

       def reactivar(self):
           # Reactivar el titular NO reactiva sus cuentas: eso se hace cuenta por cuenta.
           self.activo = True
           self.fecha_suspension = None
           self.save(update_fields=['activo', 'fecha_suspension'])


   class PersonaFisica(Titular):
       apellido = models.CharField(max_length=100)
       dni = models.CharField(max_length=8, unique=True)
       edad = models.IntegerField()

       class Meta:
           verbose_name = 'persona física'
           verbose_name_plural = 'personas físicas'
           ordering = ['apellido', 'nombre']

       def __str__(self):
           return f'{self.apellido}, {self.nombre} (DNI {self.dni})'


   class PersonaJuridica(Titular):
       class Meta:
           verbose_name = 'persona jurídica'
           verbose_name_plural = 'personas jurídicas'
           ordering = ['nombre']

       def __str__(self):
           return f'{self.nombre} (CUIT/CUIL {self.cuit_cuil})'


   class Domicilio(models.Model):
       titular = models.OneToOneField('titulares.Titular',
                                      on_delete=models.CASCADE,
                                      related_name="domicilio"
                                      )
       localidad = models.ForeignKey('geografica.Localidad',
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

**Qué hace cada parte:**

- **`Titular`** es la tabla base. Tiene lo que comparten todos los titulares: nombre, CUIT/CUIL, contacto y estado.
  - `cuit_cuil = models.CharField('CUIT/CUIL', max_length=11, unique=True, validators=[validar_cuit_cuil])`:
    - `max_length=11`: el número tiene once dígitos.
    - `unique=True`: dos titulares no pueden compartir el número. La base lo rechaza si se intenta.
    - Sin `null=True` ni `blank=True`: la columna no admite nulo y el formulario exige el dato. Es la regla que pidió el proyecto.
    - `validators=[validar_cuit_cuil]`: cada vez que se valida el modelo (formularios y admin), se ejecuta la función del paso 4.
  - `estado` (propiedad): no se guarda; se calcula a partir de `activo`. Por eso se llama sin paréntesis: `titular.estado`.
- **`Titular.__str__`** arma el texto que representa al titular en listas y desplegables. Pregunta primero si tiene fila de persona física y después de persona jurídica. El `try/except` evita el error cuando la fila no existe. `getattr(self, relacion)` es lo mismo que `self.personafisica` pero con el nombre en una variable.
- **`_ajustar_cuentas`** (el guion bajo indica "uso interno"): recorre las cuentas del titular. Si una cuenta queda sin ningún titular activo, la suspende. Las cuentas compartidas con otro titular activo siguen funcionando.
- **`suspender`**: marca el titular como inactivo, guarda la fecha y después ajusta sus cuentas. `save(update_fields=[...])` escribe solo esas columnas.
- **`reactivar`**: vuelve a activar el titular. No reactiva las cuentas: eso se hace una por una, porque una cuenta puede haber quedado suspendida por otra razón.
- **`PersonaFisica(Titular)`** agrega `apellido`, `dni` (único, sin puntos) y `edad`. La clase hija `hereda` de `Titular`: su tabla tiene esos campos y además la clave que la une a la tabla base.
- **`PersonaJuridica(Titular)`** no agrega campos: el CUIT/CUIL ya está en el padre. Solo define nombres y orden.
- **`Domicilio`** tiene una relación uno a uno con `Titular` (`OneToOneField`): cada titular tiene como máximo un domicilio.
  - `on_delete=CASCADE` en `titular`: si se borra el titular, se borra su domicilio.
  - `on_delete=PROTECT` en `localidad`: no se puede borrar una localidad que tenga domicilios.
  - `related_name="domicilio"` permite escribir `titular.domicilio`.
  - `__str__` arma la dirección completa: calle, altura, piso y departamento si existen.

**Por qué esta estructura:**

1. **Herencia multi-tabla:** lo común va en `Titular` y lo propio en cada hija. Así una cuenta puede tener como titular a cualquiera de los dos tipos, porque todos son `Titular`.
2. **Un solo CUIT/CUIL:** no hay campos `cuil` y `cuit` separados. Esto evita que un mismo número se cargue dos veces con nombres distintos.
3. **Nunca se borra:** las cuentas, los movimientos y los domicilios siguen apuntando a una persona real aunque esté suspendida.

**Cómo comprobarlo:** después del paso 13 (migraciones), en `manage.py shell`:

```python
from titulares.models import Titular, PersonaFisica
p = PersonaFisica.objects.create(nombre='Ana', apellido='Pérez', dni='30123456',
                                 cuit_cuil='20301234563', edad=40)
Titular.objects.get(pk=p.pk).cuit_cuil          # '20301234563'
p.suspender()
p.activo, p.fecha_suspension                    # (False, datetime)
```

**Qué hay que notar:**

- **`save(update_fields=[...])`:** escribe solo las columnas nombradas. Evita pisar cambios hechos por otro proceso.
- **`ObjectDoesNotExist`:** es la excepción que Django lanza cuando se pide una fila hija que no existe.
- **`unique=True` con herencia:** el campo está en el padre, así que la unicidad se controla en `Titular` para todos los tipos.

---

## PASO 4: Validador de CUIT/CUIL

**Objetivo:** una única función que valide el número, usada por los formularios, el admin y el buscador.

**Trabajamos en:** `titulares/validadores.py` (archivo nuevo).

1. Crear el archivo:

   ```python
   import re

   from django.core.exceptions import ValidationError

   # Prefijos que AFIP asigna a CUIT y CUIL (20, 23, 24, 27 personas físicas; 30, 33, 34 jurídicas).
   PREFIJOS_VALIDOS = ('20', '23', '24', '27', '30', '33', '34')
   PESOS = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)


   def digito_verificador(primeros_diez):
       """Calcula el dígito verificador. Devuelve 10 si el número no tiene dígito posible."""
       suma = sum(int(d) * p for d, p in zip(primeros_diez, PESOS))
       resto = 11 - suma % 11
       return 0 if resto == 11 else resto


   def error_cuit_cuil(valor):
       """Devuelve el motivo por el que el CUIT o CUIL no sirve, o None si es válido."""
       if not re.fullmatch(r'\d{11}', valor or ''):
           return 'El CUIT o CUIL debe tener 11 dígitos, sin guiones.'
       if valor[:2] not in PREFIJOS_VALIDOS:
           return 'El CUIT o CUIL no es válido: el prefijo no corresponde.'
       if digito_verificador(valor[:10]) != int(valor[10]):
           return 'El CUIT o CUIL no es válido: el dígito verificador no coincide. Revisá el número cargado.'
       return None


   def validar_cuit_cuil(valor):
       motivo = error_cuit_cuil(valor)
       if motivo:
           raise ValidationError(motivo)
   ```

**Qué hace este paso y por qué:**

El CUIT y el CUIL tienen once dígitos. Los dos primeros son el **prefijo** (tipo de persona), los ocho siguientes identifican a la persona o empresa, y el último es el **dígito verificador**. Este último se calcula con los diez anteriores, así que detecta errores de tipeo sin consultar la base.

**Cada parte del código:**

- `PREFIJOS_VALIDOS`: prefijos que asigna AFIP. Un número que empiece con `10` o `26` no existe y se rechaza.
- `PESOS`: los factores fijos por posición: `5, 4, 3, 2, 7, 6, 5, 4, 3, 2`.
- **`digito_verificador(primeros_diez)`**:
  - `zip(primeros_diez, PESOS)` empareja cada dígito con su peso.
  - `int(d) * p` multiplica, y `sum(...)` suma todos los productos.
  - `suma % 11` es el resto de dividir por 11.
  - `resto = 11 - suma % 11` es el dígito candidato.
  - Si el resto es `11`, el dígito es `0`. Si es `10`, no existe dígito válido y la función devuelve `10`, que nunca coincide con un dígito real, así que el número se rechaza.
- **`error_cuit_cuil(valor)`**: devuelve el **texto** del error o `None` si el número es válido. Lo usa el buscador, que responde JSON.
  - `re.fullmatch(r'\d{11}', valor or '')` exige exactamente once dígitos. `valor or ''` evita el error si el valor es `None`.
  - Después revisa el prefijo y el dígito verificador.
- **`validar_cuit_cuil(valor)`**: llama a la anterior y, si hay error, lanza `ValidationError`. Los formularios y el admin muestran ese mensaje junto al campo.

**El cálculo, paso a paso**, con `2030123456`:

| Dígito | 2 | 0 | 3 | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|---|---|---|
| Peso | 5 | 4 | 3 | 2 | 7 | 6 | 5 | 4 | 3 | 2 |
| Producto | 10 | 0 | 9 | 0 | 7 | 12 | 15 | 16 | 15 | 12 |

1. La suma de productos es `96`.
2. `96 % 11 = 8`.
3. `11 - 8 = 3`. El CUIT completo es `20301234563`.

**Por qué dos funciones:** una devuelve texto (para JSON) y la otra lanza excepción (para formularios). La regla vive en un solo lugar.

**Cómo comprobarlo:**

```python
from titulares.validadores import error_cuit_cuil
error_cuit_cuil('20301234563')   # None (válido)
error_cuit_cuil('20301234564')   # mensaje de dígito verificador
error_cuit_cuil('2030123456')    # mensaje de 11 dígitos
error_cuit_cuil('10301234563')   # mensaje de prefijo
```

**Qué hay que notar:**

- No se distingue si el número es CUIT o CUIL. Para una persona física son el mismo número, y para una jurídica se valida igual.
- `re.fullmatch` en vez de `re.search`: `search` aceptaría texto extra alrededor de los once dígitos.

---

## PASO 5: Formularios de titulares

**Objetivo:** un formulario para persona física, otro para jurídica y otro para el domicilio. Todos validan el CUIT/CUIL con la misma regla.

**Trabajamos en:** `titulares/forms.py` (archivo nuevo).

1. Crear el archivo:

   ```python
   import re

   from django import forms
   from django.urls import reverse

   from banco.formularios import EstiloBootstrapMixin
   from geografica.models import Departamento, Localidad, Provincia

   from .models import Domicilio, PersonaFisica, PersonaJuridica
   from .validadores import error_cuit_cuil


   class PersonaFisicaForm(EstiloBootstrapMixin, forms.ModelForm):
       # Titular tiene nombre, cuit_cuil, email y telefono; PersonaFisica suma apellido, dni y edad.
       # Como es herencia multi-tabla, el formulario de la hija incluye los campos del padre.
       # cuit_cuil es obligatorio y se valida con el validador del modelo (validar_cuit_cuil).

       class Meta:
           model = PersonaFisica
           fields = ['nombre', 'apellido', 'dni', 'cuit_cuil', 'edad', 'email', 'telefono']
           labels = {
               'nombre': 'Nombre',
               'apellido': 'Apellido',
               'dni': 'DNI',
               'cuit_cuil': 'CUIT/CUIL',
               'edad': 'Edad',
               'email': 'Correo electrónico',
               'telefono': 'Teléfono',
           }
           widgets = {
               'dni': forms.TextInput(attrs={'inputmode': 'numeric', 'maxlength': 8}),
               'cuit_cuil': forms.TextInput(attrs={'inputmode': 'numeric', 'maxlength': 11}),
           }

       def clean_dni(self):
           dni = self.cleaned_data['dni'].strip()
           if not re.fullmatch(r'\d{7,8}', dni):
               raise forms.ValidationError('El DNI debe tener 7 u 8 dígitos, sin puntos.')
           return dni

       def clean(self):
           datos = super().clean()
           dni, numero = datos.get('dni'), datos.get('cuit_cuil')
           # Una persona física tiene CUIT/CUIL con su DNI en las posiciones 3 a 10.
           # Solo comparamos si el número ya pasó la validación del modelo (11 dígitos válidos).
           if dni and numero and error_cuit_cuil(numero) is None:
               if numero[2:10].lstrip('0') != dni.lstrip('0'):
                   self.add_error('cuit_cuil', 'El CUIT/CUIL no corresponde al DNI cargado. Revisá ambos datos.')
           return datos

       def clean_edad(self):
           edad = self.cleaned_data['edad']
           if not 0 <= edad <= 120:
               raise forms.ValidationError('Ingresá una edad entre 0 y 120 años.')
           return edad


   class PersonaJuridicaForm(EstiloBootstrapMixin, forms.ModelForm):

       class Meta:
           model = PersonaJuridica
           fields = ['nombre', 'cuit_cuil', 'email', 'telefono']
           labels = {
               'nombre': 'Razón social',
               'cuit_cuil': 'CUIT/CUIL',
               'email': 'Correo electrónico',
               'telefono': 'Teléfono',
           }
           widgets = {
               'cuit_cuil': forms.TextInput(attrs={'inputmode': 'numeric', 'maxlength': 11}),
           }


   class DomicilioForm(EstiloBootstrapMixin, forms.ModelForm):
       """Domicilio con selects encadenados: Provincia -> Departamento -> Localidad.

       sel_provincia y sel_departamento no son campos del modelo: sirven para filtrar.
       El script geo_cascada.js llena los selects dependientes usando las URLs de data-url.
       """
       sel_provincia = forms.ModelChoiceField(
           queryset=Provincia.objects.all(),
           label='Provincia',
       )
       sel_departamento = forms.ModelChoiceField(
           queryset=Departamento.objects.none(),
           label='Partido / departamento',
       )

       class Meta:
           model = Domicilio
           fields = ['localidad', 'calle', 'altura', 'piso', 'departamento']
           labels = {
               'localidad': 'Localidad',
               'calle': 'Calle',
               'altura': 'Altura',
               'piso': 'Piso',
               'departamento': 'Departamento (unidad)',
           }

       def __init__(self, *args, **kwargs):
           super().__init__(*args, **kwargs)
           self.fields['localidad'].queryset = Localidad.objects.none()
           self.fields['sel_provincia'].widget.attrs['data-url'] = reverse(
               'titulares_geo_departamentos')
           self.fields['sel_departamento'].widget.attrs['data-url'] = reverse(
               'titulares_geo_localidades')

           provincia_id = departamento_id = None
           if self.is_bound:
               provincia_id = self.data.get('sel_provincia') or None
               departamento_id = self.data.get('sel_departamento') or None
           elif self.instance.pk and self.instance.localidad_id:
               depto = self.instance.localidad.localidad  # Localidad.localidad es el Departamento
               provincia_id, departamento_id = depto.provincia_id, depto.pk
               self.initial['sel_provincia'] = provincia_id
               self.initial['sel_departamento'] = departamento_id

           if provincia_id and str(provincia_id).isdigit():
               self.fields['sel_departamento'].queryset = Departamento.objects.filter(
                   provincia_id=provincia_id)
           if departamento_id and str(departamento_id).isdigit():
               self.fields['localidad'].queryset = Localidad.objects.filter(
                   localidad_id=departamento_id)

           self.order_fields(['sel_provincia', 'sel_departamento', 'localidad',
                              'calle', 'altura', 'piso', 'departamento'])
   ```

**Qué hace cada parte:**

- **`PersonaFisicaForm`** es un `ModelForm`: Django arma los campos a partir del modelo `PersonaFisica`. Con `fields` elegimos cuáles mostrar y en qué orden. `Meta` es la configuración (modelo, campos, etiquetas, widgets).
  - **`labels`**: texto visible de cada campo.
  - **`widgets`**: cambian el HTML del campo. `inputmode: numeric` abre el teclado numérico en el celular; `maxlength` limita la cantidad de caracteres.
  - **`clean_dni`**: se ejecuta solo para el campo `dni`. Quita espacios y exige 7 u 8 dígitos sin puntos. Devuelve el valor limpio, que Django guarda.
  - **`clean`**: se ejecuta después de todos los `clean_<campo>`. Puede mirar varios campos juntos.
    - `datos.get('dni')` y `datos.get('cuit_cuil')` leen valores ya limpios.
    - `numero[2:10]` toma las posiciones 3 a 10 del CUIL. En una persona física son los dígitos del DNI.
    - `lstrip('0')` quita los ceros a la izquierda de ambos lados antes de comparar, porque un DNI de 7 dígitos se completa con ceros en el CUIL.
    - `self.add_error('cuit_cuil', ...)` asocia el mensaje al campo CUIT/CUIL y no al formulario completo.
    - Solo se compara si `error_cuit_cuil(numero) is None`, es decir, si el número ya es válido. Así no aparecen dos mensajes para el mismo error.
  - **`clean_edad`**: rango de edad razonable.
- **Validación del CUIT/CUIL**: el campo `cuit_cuil` no tiene `clean_cuit_cuil`. No hace falta. Como el campo del modelo tiene `validators=[validar_cuit_cuil]`, `ModelForm` lo valida solo, y el mensaje aparece junto al campo. Lo mismo ocurre en el admin.
- **`PersonaJuridicaForm`** muestra solo nombre, CUIT/CUIL, contacto. La validación es la misma que en la física, porque viene del modelo.
- **`DomicilioForm`** no es un `ModelForm` de un titular: edita el domicilio.
  - `sel_provincia` y `sel_departamento` son campos **que no existen en el modelo**. Son solo para filtrar en pantalla.
  - `queryset=Departamento.objects.none()` arranca vacío: el JavaScript llena el select cuando el usuario elige provincia.
  - `reverse('titulares_geo_departamentos')` arma la URL de la vista que responde los departamentos de una provincia. El atributo `data-url` la deja disponible para el JavaScript.
  - En `__init__`:
    - Si el formulario llega con datos (`is_bound`), toma los ids que mandó el navegador.
    - Si es edición (`self.instance.pk`), toma los ids del domicilio guardado para que los selects muestren lo que ya estaba.
    - Con esos ids filtra los querysets de departamento y localidad.
  - `order_fields` fija el orden visual: provincia, departamento, localidad y después la dirección.

**Cómo comprobarlo:** en el shell:

```python
from titulares.forms import PersonaFisicaForm
f = PersonaFisicaForm(data={'nombre': 'Ana', 'apellido': 'Pérez', 'dni': '30123456',
                            'cuit_cuil': '20301234564', 'edad': 40, 'email': '', 'telefono': ''})
f.is_valid(), f.errors
# (False, {'cuit_cuil': ['El CUIT o CUIL no es válido: el dígito verificador no coincide...']})
```

**Qué hay que notar:**

- **`ModelForm` vs. `Form`:** `ModelForm` ya conoce el modelo y guarda con `form.save()`. `Form` no guarda nada por sí solo.
- **`clean_<campo>` vs. `clean`:** el primero valida un campo; el segundo, datos cruzados.
- **`add_error`:** agrega un error a un campo puntual sin cortar la validación de los demás.

---

## PASO 6: Vistas, rutas y permisos de titulares

**Objetivo:** las pantallas de titulares (listado, alta, edición, suspensión, domicilio y buscador) y sus rutas. Solo el administrador las usa.

**Trabajamos en:** `banco/permisos.py` (nuevo), `titulares/views.py`, `titulares/urls.py`, `banco/views.py` (nuevo) y `banco/urls.py`.

### 6.1 Decorador de permisos: `banco/permisos.py`

```python
from functools import wraps

from django.core.exceptions import PermissionDenied


def solo_staff(vista):
    """Solo el rol administrador (usuario staff) puede usar la pantalla. Los demás reciben 403."""
    @wraps(vista)
    def envoltorio(request, *args, **kwargs):
        if not request.user.is_staff:
            raise PermissionDenied
        return vista(request, *args, **kwargs)
    return envoltorio
```

**Cada parte:**

- `solo_staff(vista)` recibe una vista y devuelve otra (el **envoltorio**). Eso es un decorador.
- `@wraps(vista)` copia el nombre y la documentación de la vista original. Sin eso, Django y las herramientas de depuración verían todas las vistas con el mismo nombre (`envoltorio`).
- `request.user.is_staff` pregunta si el usuario es del personal (administrador).
- `raise PermissionDenied` responde **403 (prohibido)**.
- `return vista(request, *args, **kwargs)` ejecuta la vista original si pasó el control.

Uso: se pone encima de cada vista que debe estar protegida: `@solo_staff`.

### 6.2 Inicio y gestión: `banco/views.py`

```python
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import render

from .permisos import solo_staff


@login_not_required
def inicio(request):
    """Portada pública: no pide sesión. El login se abre solo desde el botón Ingresar."""
    return render(request, 'inicio.html', {'titulo': 'Bienvenido a BANCO'})


@solo_staff
def gestion(request):
    """Menú del administrador: cuentas, titulares, panel de prueba y admin de Django."""
    return render(request, 'gestion/menu.html', {'titulo': 'Gestión'})
```

- `render(request, plantilla, contexto)` arma la página con la plantilla y el diccionario de datos. Las claves del diccionario se usan en el HTML como `{{ titulo }}`.
- `@login_not_required` marca la vista como pública. Sin esa marca, cuando se active el login (parte final), la portada redirigiría al formulario. Ver la parte final.

### 6.3 Vistas de titulares: `titulares/views.py`

```python
import re

from django.contrib import messages
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from banco.permisos import solo_staff

from cuentas.models import Titularidad
from geografica.models import Departamento, Localidad

from .forms import DomicilioForm, PersonaFisicaForm, PersonaJuridicaForm
from .models import Domicilio, PersonaFisica, PersonaJuridica, Titular
from .validadores import error_cuit_cuil


def _volver_url(request, por_defecto):
    """Si llegamos desde otra pantalla (?next=...), volvemos ahí. Solo dentro del sitio."""
    siguiente = request.GET.get('next') or request.POST.get('next')
    if siguiente and url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
        return siguiente
    return por_defecto


def _lista_url():
    return reverse('titulares_inicio')


def _titular_real(pk):
    """Devuelve (instancia de la subclase, formulario) según sea física o jurídica."""
    titular = get_object_or_404(Titular, pk=pk)
    if hasattr(titular, 'personafisica'):
        return PersonaFisica.objects.get(pk=pk), PersonaFisicaForm
    if hasattr(titular, 'personajuridica'):
        return PersonaJuridica.objects.get(pk=pk), PersonaJuridicaForm
    raise Http404('El titular no es persona física ni jurídica.')


@solo_staff
def lista(request):
    """Pantalla de inicio de Titulares: listado con filtro por tipo."""
    tipo = request.GET.get('tipo', '')
    titulares = list(Titular.objects.select_related('personafisica', 'personajuridica'))
    for titular in titulares:
        titular.es_fisica = hasattr(titular, 'personafisica')

    if tipo == 'fisica':
        titulares = [t for t in titulares if t.es_fisica]
    elif tipo == 'juridica':
        titulares = [t for t in titulares if not t.es_fisica]
    else:
        tipo = ''

    return render(request, 'titulares/lista.html', {'titulares': titulares, 'tipo': tipo})


@solo_staff
def detalle(request, pk):
    titular, _ = _titular_real(pk)
    domicilio = (Domicilio.objects
                 .select_related('localidad__localidad__provincia')
                 .filter(titular_id=pk).first())
    vinculos = Titularidad.objects.select_related('cuenta').filter(titular_id=pk)
    return render(request, 'titulares/detalle.html', {
        'titular': titular,
        'es_fisica': isinstance(titular, PersonaFisica),
        'domicilio': domicilio,
        'vinculos': vinculos,
    })


def _crear(request, FormClass, titulo):
    if request.method == 'POST':
        form = FormClass(request.POST)
        if form.is_valid():
            titular = form.save()
            messages.success(request, f'Titular "{titular}" creado correctamente.')
            return redirect(_volver_url(request, _lista_url()))
    else:
        form = FormClass()
    return render(request, 'crud/formulario.html', {
        'titulo': titulo,
        'form': form,
        'cancelar_url': _volver_url(request, _lista_url()),
    })


@solo_staff
def crear_fisica(request):
    return _crear(request, PersonaFisicaForm, 'Nueva persona física')


@solo_staff
def crear_juridica(request):
    return _crear(request, PersonaJuridicaForm, 'Nueva persona jurídica')


@solo_staff
def editar(request, pk):
    instancia, FormClass = _titular_real(pk)
    if request.method == 'POST':
        form = FormClass(request.POST, instance=instancia)
        if form.is_valid():
            form.save()
            messages.success(request, 'Titular actualizado correctamente.')
            return redirect(_lista_url())
    else:
        form = FormClass(instance=instancia)
    return render(request, 'crud/formulario.html', {
        'titulo': f'Editar titular: {instancia}',
        'form': form,
        'cancelar_url': _lista_url(),
    })


@require_POST
@solo_staff
def suspender(request, pk):
    titular = get_object_or_404(Titular, pk=pk)
    if not titular.activo:
        messages.error(request, 'El titular no se puede suspender en su estado actual.')
    else:
        titular.suspender()
        messages.success(request, f'Titular "{titular}" suspendido. Sus cuentas sin otro titular activo también fueron suspendidas.')
    return redirect(_lista_url())


@require_POST
@solo_staff
def reactivar(request, pk):
    titular = get_object_or_404(Titular, pk=pk)
    try:
        titular.reactivar()
    except ValueError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f'Titular "{titular}" reactivado. Sus cuentas deben reactivarse por separado.')
    return redirect(_lista_url())


@solo_staff
def domicilio(request, pk):
    """Crea o cambia el domicilio del titular (relación uno a uno)."""
    titular = get_object_or_404(Titular, pk=pk)
    instancia = Domicilio.objects.filter(titular=titular).first()

    if request.method == 'POST':
        form = DomicilioForm(request.POST, instance=instancia)
        if form.is_valid():
            dom = form.save(commit=False)
            dom.titular = titular
            dom.save()
            messages.success(request, f'Domicilio de "{titular}" guardado.')
            return redirect(_lista_url())
    else:
        form = DomicilioForm(instance=instancia)

    return render(request, 'titulares/domicilio.html', {
        'titulo': f'Domicilio de {titular}',
        'form': form,
        'cancelar_url': _lista_url(),
    })


# --- Buscador por CUIT o CUIL (lo usa el formulario de cuentas) ---

def datos_titular(titular):
    # titular puede venir de Titular (la tabla base): se mira si tiene la fila de persona física.
    fisica = hasattr(titular, 'personafisica')
    return {
        'id': titular.pk,
        'tipo': 'Persona física' if fisica else 'Persona jurídica',
        'nombre': str(titular),
        'documento': f'CUIT/CUIL {titular.cuit_cuil}',
        'email': titular.email or '—',
        'telefono': titular.telefono or '—',
        'estado': titular.estado,
        'disponible': titular.activo,
    }


@solo_staff
def buscar(request):
    """Busca por CUIT/CUIL. Antes de buscar valida el dígito verificador: si el número
    está mal cargado, responde con error y no ofrece agregar un titular nuevo.
    """
    documento = re.sub(r'\D', '', request.GET.get('q', ''))
    if not documento:
        return JsonResponse({'encontrado': False, 'error': False,
                             'mensaje': 'Ingresá el CUIT o CUIL para buscar.'})

    motivo = error_cuit_cuil(documento)
    if motivo:
        return JsonResponse({'encontrado': False, 'error': True, 'mensaje': motivo})

    titular = Titular.objects.filter(cuit_cuil=documento).first()
    if titular is None:
        return JsonResponse({'encontrado': False, 'error': False,
                             'mensaje': 'No hay ningún titular con ese CUIT o CUIL.'})
    return JsonResponse({'encontrado': True, 'error': False, 'item': datos_titular(titular)})


# --- Endpoints para los selects encadenados (los usa geo_cascada.js) ---

def geo_departamentos(request):
    pid = request.GET.get('provincia', '')
    qs = Departamento.objects.filter(provincia_id=pid) if pid.isdigit() else Departamento.objects.none()
    return JsonResponse({'items': [{'id': d.pk, 'nombre': d.nombre} for d in qs.order_by('nombre')]})


def geo_localidades(request):
    did = request.GET.get('departamento', '')
    qs = Localidad.objects.filter(localidad_id=did) if did.isdigit() else Localidad.objects.none()
    return JsonResponse({'items': [{'id': l.pk, 'nombre': l.nombre} for l in qs.order_by('nombre')]})
```

**Cada función, qué hace:**

- **`_volver_url(request, por_defecto)`**: si la pantalla llegó con `?next=/algo`, vuelve ahí después de guardar. `url_has_allowed_host_and_scheme` evita **redirecciones abiertas**: un `next` a otro sitio se ignora.
- **`_lista_url()`**: devuelve la URL del listado. Centraliza el nombre de la ruta.
- **`_titular_real(pk)`**: un `Titular` puede ser persona física o jurídica, pero la pantalla necesita la **subclase** para mostrar los campos correctos. Esta función devuelve la instancia correcta y el formulario que le corresponde. `hasattr(titular, 'personafisica')` es verdadero si existe la fila hija.
- **`lista`**: trae todos los titulares con sus hijos en una sola consulta (`select_related`). Marca `es_fisica` y filtra por `?tipo=fisica` o `?tipo=juridica`.
- **`detalle`**: muestra un titular con su domicilio y las cuentas vinculadas.
- **`_crear(request, FormClass, titulo)`**: lógica común de alta. Con `POST` valida y guarda, con `GET` muestra el formulario vacío. Es privada (`_`) porque la usan `crear_fisica` y `crear_juridica`.
- **`crear_fisica` / `crear_juridica`**: solo indican qué formulario usar. Así no repetimos la lógica.
- **`editar`**: usa `_titular_real` para editar con el formulario correcto. `instance=instancia` le dice al formulario que actualice esa fila y no cree una nueva.
- **`suspender` / `reactivar`**: solo aceptan **POST** (`@require_POST`). Un enlace (GET) no puede suspender a alguien por accidente. `try/except ValueError` muestra el mensaje si la operación no se puede hacer.
- **`domicilio`**: crea o cambia el domicilio. `form.save(commit=False)` arma el objeto sin guardarlo, le asigna el titular y recién después guarda. Así el titular no puede quedar sin valor.
- **`datos_titular(titular)`**: arma el diccionario que el buscador necesita (tipo, nombre, documento, estado). Se usa en la vista de búsqueda y en el formulario de cuentas.
- **`buscar`**: el endpoint JSON del buscador.
  - `re.sub(r'\D', '', ...)` quita todo lo que no sea dígito (guiones, espacios).
  - Valida el formato **antes** de consultar la base. Si el número está mal, responde `error: True` y el JavaScript no ofrece crear un titular.
  - `Titular.objects.filter(cuit_cuil=documento).first()` busca en la tabla base, que tiene todos los titulares, sea física o jurídica.
- **`geo_departamentos` / `geo_localidades`**: responden JSON para los selects encadenados. Si el id no es número, devuelven lista vacía.

**Qué hay que notar:**

- **`@solo_staff` y `@require_POST`** se combinan. El orden de los decoradores importa: el de más arriba se evalúa último.
- **`select_related`** trae las filas relacionadas en la misma consulta y evita una consulta extra por fila.
- **Vistas con `GET` y `POST`:** el patrón es siempre el mismo: si es `POST`, validar y guardar; si no, mostrar el formulario.

### 6.4 Rutas: `titulares/urls.py`

```python
from django.urls import path
from . import views


urlpatterns = [
    path("", views.lista, name="titulares_inicio"),
    path("listado/", views.lista, name="titulares_lista"),
    path("buscar/", views.buscar, name="titulares_buscar"),
    path("nueva/fisica/", views.crear_fisica, name="titulares_crear_fisica"),
    path("nueva/juridica/", views.crear_juridica, name="titulares_crear_juridica"),
    path("<int:pk>/", views.detalle, name="titulares_detalle"),
    path("<int:pk>/editar/", views.editar, name="titulares_editar"),
    path("<int:pk>/suspender/", views.suspender, name="titulares_suspender"),
    path("<int:pk>/reactivar/", views.reactivar, name="titulares_reactivar"),
    path("<int:pk>/domicilio/", views.domicilio, name="titulares_domicilio"),
    path("geo/departamentos/", views.geo_departamentos, name="titulares_geo_departamentos"),
    path("geo/localidades/", views.geo_localidades, name="titulares_geo_localidades"),
]
```

- `path(ruta, vista, name=...)`: ruta, función que la atiende y **nombre**. El nombre permite usar `reverse('titulares_detalle', args=[3])` o `{% url 'titulares_detalle' 3 %}` en lugar de escribir la URL a mano.
- `<int:pk>` captura un número de la URL y lo pasa a la vista como argumento `pk`.

### 6.5 Rutas del proyecto: `banco/urls.py`

```python
from django.urls import path, include
from django.contrib import admin
from . import views


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", views.inicio, name="banco_inicio"),
    path("gestion/", views.gestion, name="banco_gestion"),
    path("cuentas/", include("cuentas.urls")),
    path("titulares/", include("titulares.urls")),
]
```

- `include("titulares.urls")` delega todo lo que empieza con `titulares/` a ese archivo.
- En este punto **todavía no existen** `cuentas/urls.py` ni la plantilla `inicio.html`. Se crean en los pasos 10 y 12. Si querés probar antes, comentá las líneas de `cuentas`.

**Cómo comprobarlo:** después del paso 13, `runserver`, entrar como superusuario a `/titulares/nueva/fisica/`. Debe mostrar el formulario con el campo **CUIT/CUIL** obligatorio. Con un número mal digitado, debe aparecer el mensaje de error junto al campo.

---

## PASO 7: Admin de titulares sin borrado

**Objetivo:** que el admin de Django permita buscar titulares por CUIT/CUIL, y que nunca borre.

**Trabajamos en:** `titulares/admin.py`.

```python
from django import forms
from django.contrib import admin
from django.http import JsonResponse, HttpResponseForbidden
from django.urls import path, reverse

from geografica.models import Provincia, Departamento, Localidad

from .models import Titular, PersonaFisica, PersonaJuridica, Domicilio


@admin.register(Titular)
class TitularAdmin(admin.ModelAdmin):
    # Necesario para que Domicilio pueda usar autocomplete_fields = ['titular'].
    # Permite buscar por nombre o por CUIT/CUIL (el mismo campo para todos los titulares).
    search_fields = ['nombre', 'cuit_cuil']

    def has_delete_permission(self, request, obj=None):
        return False  # borrados lógicos: se suspende, no se elimina

    def get_queryset(self, request):
        # Evita una consulta por fila al armar el texto "Apellido, Nombre (DNI ...)".
        return super().get_queryset(request).select_related('personafisica', 'personajuridica')


@admin.register(PersonaFisica)
class PersonaFisicaAdmin(admin.ModelAdmin):
    search_fields = ['nombre', 'apellido', 'dni', 'cuit_cuil']

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(PersonaJuridica)
class PersonaJuridicaAdmin(admin.ModelAdmin):
    search_fields = ['nombre', 'cuit_cuil']

    def has_delete_permission(self, request, obj=None):
        return False
```

Después se agregan `DomicilioAdminForm`, `DomicilioAdmin` y sus endpoints JSON, que son el mismo patrón de los selects encadenados del paso 5 aplicado al admin. El archivo completo está en el proyecto (`titulares/admin.py`).

**Cada parte:**

- **`@admin.register(Modelo)`**: registra la clase en el admin. Es lo mismo que `admin.site.register(Modelo, Clase)`, con sintaxis de decorador.
- **`search_fields`**: campos por los que el buscador del admin busca. Al ser `cuit_cuil` un campo del padre, `PersonaFisicaAdmin` también lo busca sin tener que escribir `personafisica__`.
- **`has_delete_permission`** devuelve `False`: el botón "Eliminar" desaparece y no se puede borrar. Respeta el borrado lógico.
- **`get_queryset`**: trae las filas hijas junto con el padre. `__str__` las necesita para armar el texto del titular.

**Qué hay que notar:**

- Como el admin usa `ModelForm`, también valida el CUIT/CUIL con el validador del modelo. No hace falta código extra.
- Sin `search_fields` no funciona `autocomplete_fields` en otras pantallas (por ejemplo, el inline de titularidad del paso 11).

---

## PASO 8: Modelo de cuentas

**Objetivo:** cuentas con número automático, saldo, dos tipos (caja de ahorro y cuenta corriente), movimientos atómicos y suspensión.

**Trabajamos en:** `cuentas/models.py`.

```python
import secrets

from decimal import Decimal

from django.db import models, transaction
from django.utils import timezone


def generar_numero_cuenta():
    """Número de 14 dígitos único, generado por el sistema (no lo tipea el usuario)."""
    while True:
        candidato = str(secrets.randbelow(9) + 1) + ''.join(
            secrets.choice('0123456789') for _ in range(13))
        if not Cuenta.objects.filter(numero=candidato).exists():
            return candidato


class Cuenta(models.Model):
    # editable=False: no aparece en formularios; lo asigna save().
    numero = models.CharField(max_length=14, unique=True, blank=True, editable=False)
    titular = models.ManyToManyField('titulares.Titular',
                                     through='Titularidad',
                                     related_name="cuentas"
                                     )
    saldo = models.DecimalField(max_digits=12,
                                decimal_places=2,
                                default=0)
    # Los borrados son lógicos: la cuenta nunca se elimina. Suspendida = activa False.
    activa = models.BooleanField(default=True)
    fecha_suspension = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'cuenta'
        verbose_name_plural = 'cuentas'
        ordering = ['numero']

    def __str__(self):
        return f'Cuenta {self.numero}'

    def save(self, *args, **kwargs):
        if not self.numero:
            self.numero = generar_numero_cuenta()
        super().save(*args, **kwargs)

    @property
    def estado(self):
        return 'Activa' if self.activa else 'Suspendida'

    def tiene_titular_activo(self):
        return self.titularidades.filter(titular__activo=True).exists()

    def suspender(self):
        self.activa = False
        self.fecha_suspension = timezone.now()
        self.save(update_fields=['activa', 'fecha_suspension'])

    def reactivar(self):
        if not self.tiene_titular_activo():
            raise ValueError('La cuenta no tiene titulares activos.')
        self.activa = True
        self.fecha_suspension = None
        self.save(update_fields=['activa', 'fecha_suspension'])

    def descubierto_permitido(self):
        """Cuánto puede quedar en negativo la cuenta. Caja de ahorro: nada."""
        return Decimal('0')

    def registrar_movimiento(self, tipo, monto, descripcion):
        """Registra un depósito o una extracción y actualiza el saldo de forma atómica."""
        monto = Decimal(monto)
        if monto <= 0:
            raise ValueError('El monto debe ser mayor a cero.')
        with transaction.atomic():
            # select_for_update: dos movimientos simultáneos no pueden leer el mismo saldo.
            # type(self) para que descubierto_permitido() sea el de la subclase (corriente o ahorro).
            cuenta = type(self).objects.select_for_update().get(pk=self.pk)
            if tipo == Movimiento.DEPOSITO:
                nuevo_saldo = cuenta.saldo + monto
            elif tipo == Movimiento.EXTRACCION:
                if monto > cuenta.saldo + cuenta.descubierto_permitido():
                    raise ValueError('Saldo insuficiente para esa extracción.')
                nuevo_saldo = cuenta.saldo - monto
            else:
                raise ValueError('Tipo de movimiento inválido.')
            cuenta.saldo = nuevo_saldo
            cuenta.save(update_fields=['saldo'])
            movimiento = Movimiento.objects.create(
                cuenta=cuenta, tipo=tipo, monto=monto,
                descripcion=descripcion, saldo_posterior=nuevo_saldo)
        self.saldo = nuevo_saldo
        return movimiento


class CuentaAhorro(Cuenta):
    tasa_interes_anual = models.DecimalField(max_digits=5,
                                             decimal_places=2,
                                             default=0)

    class Meta:
        verbose_name = 'cuenta de ahorro'
        verbose_name_plural = 'cuentas de ahorro'
        ordering = ['numero']

    def __str__(self):
        return f'Caja de ahorro {self.numero}'


class CuentaCorriente(Cuenta):
    limite_descubierto = models.DecimalField(max_digits=12,
                                             decimal_places=2,
                                             default=0)

    def descubierto_permitido(self):
        return self.limite_descubierto

    class Meta:
        verbose_name = 'cuenta corriente'
        verbose_name_plural = 'cuentas corrientes'
        ordering = ['numero']

    def __str__(self):
        return f'Cuenta corriente {self.numero}'


class Movimiento(models.Model):
    DEPOSITO = 'deposito'
    EXTRACCION = 'extraccion'
    TIPOS = [(DEPOSITO, 'Depósito'), (EXTRACCION, 'Extracción')]

    cuenta = models.ForeignKey(Cuenta,
                               on_delete=models.PROTECT,
                               related_name='movimientos')
    fecha = models.DateTimeField(default=timezone.now)
    tipo = models.CharField(max_length=10, choices=TIPOS, default=DEPOSITO)
    monto = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descripcion = models.CharField(max_length=100, blank=True)
    saldo_posterior = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    class Meta:
        verbose_name = 'movimiento'
        verbose_name_plural = 'movimientos'
        ordering = ['-fecha', '-id']

    def __str__(self):
        return f'Movimiento #{self.pk} - {self.cuenta}'


class Titularidad(models.Model):
    """Tabla intermedia explicita entre Cuenta y Titular."""
    cuenta = models.ForeignKey(Cuenta,
                               on_delete=models.PROTECT,
                               related_name='titularidades')
    titular = models.ForeignKey('titulares.Titular',
                                on_delete=models.PROTECT,
                                related_name='titularidades')
    fecha_alta = models.DateField(auto_now_add=True)
    es_principal = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'titularidad'
        verbose_name_plural = 'titularidades'
        constraints = [
            models.UniqueConstraint(fields=['cuenta', 'titular'],
                                    name='uniq_cuenta_titular'),
        ]

    def __str__(self):
        return f'{self.titular} - {self.cuenta}'
```

**Cada parte:**

- **`generar_numero_cuenta()`**: arma un número de 14 dígitos con `secrets` (aleatorio criptográfico, no `random`). El primer dígito va de 1 a 9 para que no empiece con cero. Repite hasta encontrar uno que no exista en la base. El usuario nunca lo tipea.
- **`Cuenta`**:
  - `numero` con `editable=False`: no aparece en formularios. Lo asigna `save()`.
  - `titular = ManyToManyField(..., through='Titularidad')`: una cuenta tiene varios titulares y un titular puede tener varias cuentas. `through` indica que la relación se guarda en la tabla `Titularidad`, que tiene datos propios (fecha, principal).
  - `save()` sobrescrito: si la cuenta no tiene número, lo genera antes de guardar. Después llama al `save()` original con `super()`.
  - `tiene_titular_activo()`: consulta si existe al menos una titularidad cuyo titular esté activo.
  - `suspender()` y `reactivar()`: el mismo patrón que en `Titular`. `reactivar()` falla con `ValueError` si la cuenta no tiene titulares activos.
  - **`descubierto_permitido()`**: devuelve cuánto puede quedar la cuenta en negativo. En la caja de ahorro es `0`. La cuenta corriente lo sobrescribe.
  - **`registrar_movimiento(tipo, monto, descripcion)`**: el corazón del módulo.
    - `Decimal(monto)` evita errores de redondeo con `float`.
    - `transaction.atomic()` agrupa todo: si algo falla, no queda nada a medias.
    - `select_for_update()` bloquea la fila hasta terminar la transacción. Dos extracciones simultáneas no pueden leer el mismo saldo.
    - `type(self).objects` usa la clase real (caja de ahorro o corriente), para que `descubierto_permitido()` devuelva el valor correcto.
    - Según el tipo, calcula el nuevo saldo; si es extracción, controla el descubierto.
    - Guarda el saldo y crea el `Movimiento` con el saldo posterior, para tener historia.
- **`CuentaAhorro(Cuenta)` y `CuentaCorriente(Cuenta)`**: herencia multi-tabla, igual que los titulares. Cada una agrega su campo (tasa o límite).
- **`Movimiento`**: registro inmutable de cada depósito o extracción. `on_delete=PROTECT` impide borrar una cuenta que tenga movimientos. `TIPOS` es la lista de opciones que usa el campo `choices`.
- **`Titularidad`**: tabla intermedia con datos propios.
  - `UniqueConstraint` impide que el mismo titular aparezca dos veces en la misma cuenta.
  - `auto_now_add=True` guarda la fecha de alta sola.

**Qué hay que notar:**

- **`select_for_update` solo funciona dentro de una transacción** (`atomic`). Por eso está adentro del bloque `with`.
- **`Movimiento` tiene `saldo_posterior`:** así se puede reconstruir el saldo en cualquier fecha sin recalcular todo.

---

## PASO 9: Formulario de cuentas

**Objetivo:** alta y edición de cuentas, eligiendo titulares con el buscador. El formulario guarda la cuenta y sincroniza la tabla de titularidades.

**Trabajamos en:** `cuentas/forms.py`.

```python
from django import forms

from banco.formularios import EstiloBootstrapMixin
from titulares.models import Titular

from .models import Cuenta, CuentaAhorro, CuentaCorriente, Movimiento, Titularidad

TIPO_AHORRO = 'ahorro'
TIPO_CORRIENTE = 'corriente'


class CuentaForm(EstiloBootstrapMixin, forms.ModelForm):
    """Alta y edición de cuentas.

    - El número lo genera el sistema (no es un campo del formulario).
    - El tipo (caja de ahorro o cuenta corriente) se elige al crear. Al editar no cambia.
    - Los titulares se guardan en la tabla intermedia Titularidad.
    """

    tipo = forms.ChoiceField(
        choices=[(TIPO_AHORRO, 'Caja de ahorro'), (TIPO_CORRIENTE, 'Cuenta corriente')],
        label='Tipo de cuenta',
    )
    tasa_interes_anual = forms.DecimalField(
        max_digits=5, decimal_places=2, required=False,
        label='Tasa de interés anual (%)',
        help_text='Solo para caja de ahorro.',
    )
    limite_descubierto = forms.DecimalField(
        max_digits=12, decimal_places=2, required=False,
        label='Límite de descubierto ($)',
        help_text='Solo para cuenta corriente.',
    )
    # Los titulares se eligen con el buscador por CUIT o CUIL. El formulario guarda
    # solo los ids en campos ocultos; la vista muestra los datos de cada uno.
    titulares = forms.ModelMultipleChoiceField(
        queryset=Titular.objects.none(),
        label='Titulares',
        widget=forms.MultipleHiddenInput,
        error_messages={
            'required': 'Buscá al titular por CUIT o CUIL y agregalo a la cuenta. Si no existe, cargalo primero.',
        },
    )
    es_principal = forms.BooleanField(
        required=False,
        label='Es la cuenta principal de los titulares seleccionados',
    )

    class Meta:
        model = Cuenta
        fields = ['saldo']
        labels = {'saldo': 'Saldo ($)'}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['titulares'].queryset = Titular.objects.filter(
            activo=True)

        if self.instance.pk:
            # Edición: el tipo no se puede cambiar, se muestra fijo.
            tipo_actual = self._tipo_de_instancia()
            self.fields['tipo'].initial = tipo_actual
            self.fields['tipo'].disabled = True
            self.fields['tipo'].required = False

            vinculos = list(self.instance.titularidades.all())
            self.initial['titulares'] = [v.titular_id for v in vinculos]
            self.initial['es_principal'] = any(v.es_principal for v in vinculos)
            if isinstance(self.instance, CuentaAhorro):
                self.initial['tasa_interes_anual'] = self.instance.tasa_interes_anual
            if isinstance(self.instance, CuentaCorriente):
                self.initial['limite_descubierto'] = self.instance.limite_descubierto

    def _tipo_de_instancia(self):
        if isinstance(self.instance, CuentaAhorro):
            return TIPO_AHORRO
        if isinstance(self.instance, CuentaCorriente):
            return TIPO_CORRIENTE
        return None

    def clean(self):
        datos = super().clean()
        tipo = self._tipo_de_instancia() or datos.get('tipo')

        if tipo == TIPO_AHORRO and datos.get('tasa_interes_anual') is None:
            self.add_error('tasa_interes_anual', 'Indicá la tasa para una caja de ahorro.')
        if tipo == TIPO_CORRIENTE and datos.get('limite_descubierto') is None:
            self.add_error('limite_descubierto', 'Indicá el límite para una cuenta corriente.')
        return datos

    def save(self, *args, **kwargs):
        datos = self.cleaned_data
        if self.instance.pk:
            cuenta = self.instance
            cuenta.saldo = datos['saldo']
        elif datos['tipo'] == TIPO_AHORRO:
            cuenta = CuentaAhorro(saldo=datos['saldo'])
        else:
            cuenta = CuentaCorriente(saldo=datos['saldo'])

        if isinstance(cuenta, CuentaAhorro):
            cuenta.tasa_interes_anual = datos['tasa_interes_anual']
        if isinstance(cuenta, CuentaCorriente):
            cuenta.limite_descubierto = datos['limite_descubierto']

        cuenta.save()  # asigna el número automático si es nueva
        self._sincronizar_titulares(cuenta)
        return cuenta

    def _sincronizar_titulares(self, cuenta):
        seleccionados = self.cleaned_data['titulares']
        principal = self.cleaned_data['es_principal']

        # Quitamos los vínculos que ya no están marcados...
        Titularidad.objects.filter(cuenta=cuenta).exclude(titular__in=seleccionados).delete()

        # ...actualizamos la marca de principal y agregamos los nuevos.
        existentes = {v.titular_id: v for v in cuenta.titularidades.all()}
        for titular in seleccionados:
            vinculo = existentes.get(titular.pk)
            if vinculo:
                if vinculo.es_principal != principal:
                    vinculo.es_principal = principal
                    vinculo.save(update_fields=['es_principal'])
            else:
                Titularidad.objects.create(cuenta=cuenta, titular=titular,
                                           es_principal=principal)


class MovimientoForm(EstiloBootstrapMixin, forms.Form):
    """Carga manual de un depósito o una extracción en la cuenta de prueba."""
    tipo = forms.ChoiceField(choices=Movimiento.TIPOS, label='Tipo')
    monto = forms.DecimalField(max_digits=12, decimal_places=2, min_value=0.01, label='Monto')
    descripcion = forms.CharField(max_length=100, required=False, label='Descripción')
```

**Cada parte:**

- **Campos que no son del modelo:** `tipo`, `tasa_interes_anual`, `limite_descubierto`, `titulares` y `es_principal` se declaran a mano porque no son columnas de `Cuenta`. `ModelForm` solo arma campos del modelo, así que estos se suman.
- **`titulares`** es un `ModelMultipleChoiceField` con `MultipleHiddenInput`: el navegador no muestra una lista; manda `<input type="hidden" name="titulares">` por cada titular que el JavaScript agregó (paso 12). `error_messages` cambia el mensaje de "obligatorio" por una instrucción útil.
- **`Meta`** limita el modelo a `saldo`. Lo demás se maneja con los campos declarados.
- **`__init__`**:
  - Los titulares ofrecidos son solo los activos (`activo=True`). Un suspendido no puede agregarse.
  - En **edición** (`self.instance.pk` existe):
    - El tipo se muestra pero **no se puede cambiar** (`disabled = True`).
    - Carga en `initial` los titulares y el estado de principal que ya tiene la cuenta. Así el buscador empieza con los titulares correctos.
- **`_tipo_de_instancia()`**: devuelve `'ahorro'`, `'corriente'` o `None` según la subclase de la instancia.
- **`clean()`**: validación cruzada. Si el tipo es caja de ahorro, la tasa es obligatoria; si es cuenta corriente, el límite lo es. El tipo puede venir de la instancia (edición) o del formulario (alta).
- **`save()`**: crea la subclase correcta según el tipo (en alta) o usa la instancia existente (en edición), asigna los valores específicos, guarda la cuenta (que genera el número) y después sincroniza los titulares. Un `ModelForm` normal guardaría solo el modelo base, por eso hay que sobrescribir `save`.
- **`_sincronizar_titulares(cuenta)`**: hace que la tabla `Titularidad` coincida con lo elegido:
  1. Borra los vínculos de titulares que ya no están seleccionados.
  2. Para los que siguen, actualiza `es_principal` solo si cambió.
  3. Crea los nuevos.
  - `existentes = {v.titular_id: v ...}` arma un diccionario para buscar por id sin consultar la base en cada vuelta.
- **`MovimientoForm`** es un formulario común (`forms.Form`), no de modelo: valida lo que llega del panel de prueba.

**Qué hay que notar:**

- Con `ModelForm`, si sobrescribís `save()` tenés que llamar a `cuenta.save()` vos mismo. Acá lo hace `save()` del formulario.
- El `clean()` del formulario se ejecuta antes de `save()`: nunca se guarda una cuenta inválida.

---

## PASO 10: Vistas de cuentas

**Objetivo:** pantallas de listado, detalle, alta, edición, suspensión y el panel de prueba.

**Trabajamos en:** `cuentas/views.py`, `cuentas/urls.py`.

### 10.1 Vistas: `cuentas/views.py`

```python
from urllib.parse import quote

from django.contrib import messages
from django.db.models import Prefetch
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from banco.permisos import solo_staff

from titulares.models import Titular
from titulares.views import datos_titular

from .datos_prueba import MOVIMIENTOS_EJEMPLO, obtener_cuenta_prueba
from .forms import CuentaForm, MovimientoForm
from .models import Cuenta, CuentaAhorro, CuentaCorriente, Movimiento, Titularidad


def _tipo(cuenta):
    if hasattr(cuenta, 'cuentaahorro'):
        return 'Caja de ahorro'
    if hasattr(cuenta, 'cuentacorriente'):
        return 'Cuenta corriente'
    return 'Cuenta'


def _cuenta_real(pk):
    """Devuelve la instancia de la subclase (CuentaAhorro / CuentaCorriente) si existe."""
    base = get_object_or_404(Cuenta, pk=pk)
    if hasattr(base, 'cuentaahorro'):
        return CuentaAhorro.objects.get(pk=pk)
    if hasattr(base, 'cuentacorriente'):
        return CuentaCorriente.objects.get(pk=pk)
    return base


def _real(titular):
    """Devuelve la instancia física o jurídica de un Titular base."""
    if hasattr(titular, 'personafisica'):
        return titular.personafisica
    return titular.personajuridica


@solo_staff
def lista(request):
    """Pantalla de inicio de Cuentas: listado con filtro por tipo."""
    tipo = request.GET.get('tipo', '')
    vinculos = Titularidad.objects.select_related('titular__personafisica',
                                                  'titular__personajuridica')
    cuentas = list(Cuenta.objects
                   .select_related('cuentaahorro', 'cuentacorriente')
                   .prefetch_related(Prefetch('titularidades', queryset=vinculos))
                   .order_by('numero'))
    for cuenta in cuentas:
        cuenta.tipo_nombre = _tipo(cuenta)
        for vinculo in cuenta.titularidades.all():
            vinculo.real = _real(vinculo.titular)

    if tipo == 'ahorro':
        cuentas = [c for c in cuentas if hasattr(c, 'cuentaahorro')]
    elif tipo == 'corriente':
        cuentas = [c for c in cuentas if hasattr(c, 'cuentacorriente')]
    else:
        tipo = ''

    return render(request, 'cuentas/lista.html', {'cuentas': cuentas, 'tipo': tipo})


@solo_staff
def detalle(request, pk):
    cuenta = _cuenta_real(pk)
    vinculos = list(Titularidad.objects
                    .select_related('titular__personafisica', 'titular__personajuridica')
                    .filter(cuenta_id=pk))
    for vinculo in vinculos:
        vinculo.real = _real(vinculo.titular)
    return render(request, 'cuentas/detalle.html', {
        'cuenta': cuenta,
        'tipo_nombre': _tipo(cuenta),
        'vinculos': vinculos,
    })


def _contexto_formulario(request, form, titulo):
    """Datos que necesita el formulario: titulares ya elegidos y enlaces para crear uno nuevo."""
    if form.is_bound:
        ids = form.data.getlist('titulares')
    else:
        ids = form.initial.get('titulares', [])
    ids = [i for i in ids if str(i).isdigit()]

    elegidos = Titular.objects.select_related('personafisica', 'personajuridica').filter(pk__in=ids)
    seleccionados = [datos_titular(_real(t)) for t in elegidos]

    retorno = '?next=' + quote(request.get_full_path())
    return {
        'titulo': titulo,
        'form': form,
        'seleccionados': seleccionados,
        'cancelar_url': reverse('cuentas_inicio'),
        'url_buscar': reverse('titulares_buscar'),
        'enlace_fisica': reverse('titulares_crear_fisica') + retorno,
        'enlace_juridica': reverse('titulares_crear_juridica') + retorno,
    }


@solo_staff
def crear(request):
    if request.method == 'POST':
        form = CuentaForm(request.POST)
        if form.is_valid():
            cuenta = form.save()
            messages.success(request, f'Cuenta {cuenta.numero} creada correctamente.')
            return redirect('cuentas_inicio')
    else:
        form = CuentaForm()
    return render(request, 'cuentas/formulario.html',
                  _contexto_formulario(request, form, 'Nueva cuenta'))


@solo_staff
def editar(request, pk):
    cuenta = _cuenta_real(pk)
    if request.method == 'POST':
        form = CuentaForm(request.POST, instance=cuenta)
        if form.is_valid():
            form.save()
            messages.success(request, f'Cuenta {cuenta.numero} actualizada correctamente.')
            return redirect('cuentas_inicio')
    else:
        form = CuentaForm(instance=cuenta)
    return render(request, 'cuentas/formulario.html',
                  _contexto_formulario(request, form, f'Editar cuenta {cuenta.numero}'))


@require_POST
@solo_staff
def suspender(request, pk):
    cuenta = get_object_or_404(Cuenta, pk=pk)
    if not cuenta.activa:
        messages.error(request, f'La cuenta {cuenta.numero} no se puede suspender en su estado actual.')
    else:
        cuenta.suspender()
        messages.success(request, f'Cuenta {cuenta.numero} suspendida.')
    return redirect('cuentas_inicio')


@require_POST
@solo_staff
def reactivar(request, pk):
    cuenta = get_object_or_404(Cuenta, pk=pk)
    try:
        cuenta.reactivar()
    except ValueError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f'Cuenta {cuenta.numero} reactivada.')
    return redirect('cuentas_inicio')


@solo_staff
def panel_prueba(request):
    """Panel del administrador para cargar movimientos en la cuenta de prueba."""
    cuenta = obtener_cuenta_prueba()
    form = MovimientoForm()

    if request.method == 'POST':
        if cuenta is None:
            messages.error(request, 'Primero creá los datos de prueba: manage.py crear_datos_prueba')
            return redirect('cuentas_panel_prueba')

        if request.POST.get('accion') == 'ejemplo':
            try:
                for tipo, monto, descripcion in MOVIMIENTOS_EJEMPLO:
                    cuenta.registrar_movimiento(tipo, monto, descripcion)
            except ValueError as error:
                messages.error(request, str(error))
            else:
                messages.success(request, 'Movimientos de ejemplo cargados.')
            return redirect('cuentas_panel_prueba')

        form = MovimientoForm(request.POST)
        if form.is_valid():
            try:
                cuenta.registrar_movimiento(form.cleaned_data['tipo'],
                                            form.cleaned_data['monto'],
                                            form.cleaned_data['descripcion'])
            except ValueError as error:
                messages.error(request, str(error))
            else:
                messages.success(request, 'Movimiento registrado.')
                return redirect('cuentas_panel_prueba')

    return render(request, 'cuentas/panel_prueba.html', {
        'cuenta': cuenta,
        'form': form,
        'movimientos': cuenta.movimientos.all()[:50] if cuenta else [],
    })
```

**Cada función, qué hace:**

- **`_tipo(cuenta)`**: devuelve el nombre legible del tipo. `hasattr(cuenta, 'cuentaahorro')` pregunta si la fila hija existe, porque la instancia base no sabe de qué subclase es.
- **`_cuenta_real(pk)`**: igual que `_titular_real`. Devuelve la subclase para que el formulario de edición muestre los campos correctos.
- **`_real(titular)`**: convierte un `Titular` base en `PersonaFisica` o `PersonaJuridica`, para mostrar nombre y documento.
- **`lista`**: consultas optimizadas.
  - `select_related` trae las cuentas con su tipo.
  - `Prefetch('titularidades', queryset=vinculos)` trae todas las titularidades con sus titulares en **dos consultas en total**, en lugar de una por cuenta.
  - El filtro `?tipo=ahorro` o `?tipo=corriente` se hace en Python sobre la lista ya traída.
- **`detalle`**: muestra la cuenta, su tipo y sus titulares.
- **`_contexto_formulario(request, form, titulo)`**: arma todo lo que necesita la plantilla del formulario.
  - Toma los ids de los titulares ya elegidos: del POST si el formulario llegó con datos (`form.data.getlist`), o de `initial` si es la primera vez.
  - `[i for i in ids if str(i).isdigit()]` descarta cualquier valor que no sea número.
  - `datos_titular(_real(t))` arma los datos para mostrar cada titular elegido.
  - `retorno = '?next=' + quote(request.get_full_path())`: al crear un titular nuevo desde esta pantalla, el sistema vuelve acá después (con `quote` se codifica la URL).
- **`crear` / `editar`**: el mismo patrón de POST y GET que en titulares.
- **`suspender` / `reactivar`**: solo POST. Llaman al método del modelo y muestran el resultado.
- **`panel_prueba`**: pantalla de prueba para cargar movimientos sobre la cuenta de prueba. Recibe dos tipos de POST: el botón "ejemplo" carga movimientos predefinidos, y el formulario carga un movimiento manual. Ambos llaman a `registrar_movimiento`, que controla saldo y transacción.

**Qué hay que notar:**

- **`Prefetch`** es la forma de evitar el problema de las "N+1 consultas". Sin eso, `lista` haría una consulta extra por cada cuenta.
- **Los errores de negocio** (saldo insuficiente, monto inválido) llegan como `ValueError` desde el modelo. La vista los convierte en mensajes con `messages.error`.

### 10.2 Rutas: `cuentas/urls.py`

```python
from django.urls import path
from . import views


urlpatterns = [
    path("", views.lista, name="cuentas_inicio"),
    path("listado/", views.lista, name="cuentas_lista"),
    path("nueva/", views.crear, name="cuentas_crear"),
    path("<int:pk>/", views.detalle, name="cuentas_detalle"),
    path("<int:pk>/editar/", views.editar, name="cuentas_editar"),
    path("<int:pk>/suspender/", views.suspender, name="cuentas_suspender"),
    path("<int:pk>/reactivar/", views.reactivar, name="cuentas_reactivar"),
    path("prueba/", views.panel_prueba, name="cuentas_panel_prueba"),
]
```

### 10.3 Datos de prueba: `cuentas/datos_prueba.py` (parte que hace falta para las vistas)

```python
def cuil_para(dni):
    """CUIL con dígito verificador válido para un DNI de 8 dígitos (prefijo de persona física)."""
    for prefijo in ('27', '20', '23'):
        base = prefijo + dni.zfill(8)
        verificador = digito_verificador(base)
        if verificador < 10:
            return base + str(verificador)
    raise ValueError('No se pudo calcular un CUIL válido para ese DNI.')
```

- Arma un CUIL **válido** para un DNI, para cargar datos de prueba sin inventar números que fallen la validación.
- `zfill(8)` completa el DNI con ceros a la izquierda hasta 8 dígitos.
- Prueba con distintos prefijos hasta que el dígito verificador sea menor que 10.
- Se usa en `crear_datos_prueba` (comando de gestión) y en los tests.

Las funciones `obtener_cuenta_prueba` y `crear_datos_prueba` completan el archivo (ver proyecto).

**Cómo comprobarlo:** entrar a `/cuentas/nueva/`, buscar un CUIT/CUIL válido de un titular cargado y agregarlo. Guardar. La cuenta aparece en el listado con su número de 14 dígitos.

---

## PASO 11: Admin de cuentas (sin cuentas huérfanas)

**Objetivo:** que el admin no permita guardar una cuenta sin titulares, y que tampoco borre cuentas.

**Trabajamos en:** `cuentas/admin.py`.

```python
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.forms.models import BaseInlineFormSet

from .models import Cuenta, CuentaAhorro, CuentaCorriente, Movimiento, Titularidad


class TitularidadFormSet(BaseInlineFormSet):
    """Una cuenta no puede quedar sin titulares: al guardar exige al menos uno."""

    def clean(self):
        super().clean()
        vigentes = [
            f for f in self.forms
            if f.cleaned_data and not f.cleaned_data.get('DELETE') and f.cleaned_data.get('titular')
        ]
        if not vigentes:
            raise ValidationError('Una cuenta necesita al menos un titular.')


class TitularidadInline(admin.TabularInline):
    model = Titularidad
    formset = TitularidadFormSet
    extra = 1
    autocomplete_fields = ['titular']   # buscador por nombre / CUIT / CUIL
    readonly_fields = ['fecha_alta']


class CuentaAdmin(admin.ModelAdmin):
    inlines = [TitularidadInline]

    def has_delete_permission(self, request, obj=None):
        return False  # borrados lógicos: se suspende, no se elimina


admin.site.register(Cuenta, CuentaAdmin)
admin.site.register(CuentaAhorro, CuentaAdmin)
admin.site.register(CuentaCorriente, CuentaAdmin)
admin.site.register(Movimiento)
# Titularidad no se registra sola: quitar vínculos sin pasar por la cuenta
# podría dejarla sin titulares.
```

**Cada parte:**

- **`TitularidadFormSet`**: un *formset* es el conjunto de formularios de un inline (las filas de titulares dentro de la cuenta). Su método `clean()` revisa el conjunto completo.
  - `super().clean()` ejecuta la validación normal.
  - La lista `vigentes` toma las filas con titular y que no estén marcadas para borrar (`DELETE`).
  - Si no queda ninguna, lanza `ValidationError` y no se guarda.
- **`TitularidadInline`**: muestra la tabla de titulares dentro de la cuenta en el admin.
  - `extra = 1` agrega una fila vacía para cargar uno nuevo.
  - `autocomplete_fields` usa el buscador del admin del titular (paso 7).
  - `readonly_fields` muestra la fecha sin permitir cambiarla.
- **`CuentaAdmin`**: `inlines` pone la tabla de titulares dentro de la pantalla de la cuenta. `has_delete_permission` oculta el borrado.
- **Los tres `register`**: la cuenta base y sus dos subclases usan la misma clase de administración.
- **`Movimiento`** se registra en el admin solo para consulta.
- **`Titularidad`** no se registra sola: si se pudiera editar desde ahí, se podría quitar el último titular sin pasar por la validación del inline.

**Qué hay que notar:**

- Un `formset` valida **el conjunto**, no cada fila por separado. Por eso el "al menos uno" va acá y no en un `clean` de una fila.
- `DELETE` existe en el formset porque el admin muestra una casilla "Borrar" en cada fila del inline. Acá se trata como "no vigente".

---

## PASO 12: Buscador: plantilla y JavaScript

**Objetivo:** buscar titulares por CUIT/CUIL sin recargar la página, mostrar los datos y agregarlos a la cuenta. Si no existe, ofrecer crearlo y volver.

**Trabajamos en:** `templates/cuentas/formulario.html` y `cuentas/static/cuentas/js/buscar_titulares.js`.

### 12.1 Plantilla: fragmento del buscador

Dentro de `templates/cuentas/formulario.html`, el bloque de titulares:

```html
<section id="buscador-titulares" class="mb-4"
         data-url-buscar="{{ url_buscar }}"
         data-enlace-fisica="{{ enlace_fisica }}"
         data-enlace-juridica="{{ enlace_juridica }}">
    <h2 class="h6 text-uppercase text-muted">Titulares</h2>

    <label class="form-label" for="buscar-documento">Buscar por CUIT o CUIL</label>
    <div class="input-group mb-2">
        <input type="text" id="buscar-documento" class="form-control"
               inputmode="numeric" placeholder="Ej: 20301234563" autocomplete="off">
        <button type="button" id="btn-buscar" class="btn btn-outline-primary">
            <i class="fa-solid fa-magnifying-glass"></i> Buscar
        </button>
    </div>
    <div id="resultado-busqueda"></div>

    <p class="form-label mt-3 mb-1">Titulares de la cuenta</p>
    <ul id="lista-seleccionados" class="list-group">
        <li id="sin-titulares" class="list-group-item text-muted" {% if seleccionados %}hidden{% endif %}>
            Todavía no hay titulares elegidos.
        </li>
        {% for s in seleccionados %}
            <li class="list-group-item d-flex justify-content-between align-items-center flex-wrap gap-2" data-id="{{ s.id }}">
                <div>
                    <strong>{{ s.nombre }}</strong>
                    <div class="small text-muted">{{ s.tipo }} · {{ s.documento }}</div>
                </div>
                <input type="hidden" name="titulares" value="{{ s.id }}">
                <button type="button" class="btn btn-outline-danger btn-sm" data-quitar>
                    <i class="fa-solid fa-xmark"></i> Quitar
                </button>
            </li>
        {% endfor %}
    </ul>
    {% for error in form.titulares.errors %}
        <div class="text-danger small mt-1">{{ error }}</div>
    {% endfor %}
</section>
```

**Qué hace cada parte:**

- **`data-*`** son atributos que guardan datos para el JavaScript: la URL del buscador y los enlaces para crear titulares. Así el JavaScript no escribe URLs a mano: las manda Django con `{% url %}` desde la vista.
- **`#resultado-busqueda`** es el lugar donde aparece el resultado (encontrado, error o no encontrado).
- **`#lista-seleccionados`** muestra los titulares elegidos. Cada uno tiene un `<input type="hidden" name="titulares">`: es lo que viaja con el formulario al guardar.
- **`#sin-titulares`** es el mensaje vacío. Tiene `hidden` si ya hay titulares.
- **`{% for error in form.titulares.errors %}`** muestra el error si no se eligió ningún titular.

### 12.2 JavaScript: `buscar_titulares.js`

```javascript
// Buscador de titulares por CUIT o CUIL para el formulario de cuentas.
// Muestra los datos del titular encontrado y permite agregarlo a la cuenta.
// Si no existe, ofrece crearlo y volver a este formulario.
(function () {
    const seccion = document.getElementById('buscador-titulares');
    if (!seccion) return;

    const urlBuscar = seccion.dataset.urlBuscar;
    const enlaceFisica = seccion.dataset.enlaceFisica;
    const enlaceJuridica = seccion.dataset.enlaceJuridica;

    const entrada = document.getElementById('buscar-documento');
    const botonBuscar = document.getElementById('btn-buscar');
    const resultado = document.getElementById('resultado-busqueda');
    const lista = document.getElementById('lista-seleccionados');

    function el(tag, attrs, texto) {
        const nodo = document.createElement(tag);
        Object.entries(attrs || {}).forEach(([clave, valor]) => nodo.setAttribute(clave, valor));
        if (texto) nodo.textContent = texto;
        return nodo;
    }

    function idsElegidos() {
        return Array.from(lista.querySelectorAll('li[data-id]')).map((li) => li.dataset.id);
    }

    function actualizarVacio() {
        const vacio = document.getElementById('sin-titulares');
        if (vacio) vacio.hidden = idsElegidos().length > 0;
    }

    function mensaje(texto, tipo) {
        resultado.replaceChildren(el('div', { class: `alert alert-${tipo} small` }, texto));
    }

    function agregar(item) {
        if (idsElegidos().includes(String(item.id))) {
            mensaje('Ese titular ya está en la cuenta.', 'warning');
            return;
        }
        const detalle = el('div');
        detalle.append(
            el('strong', {}, item.nombre),
            el('div', { class: 'small text-muted' }, `${item.tipo} · ${item.documento}`)
        );
        const oculto = el('input', { type: 'hidden', name: 'titulares', value: item.id });
        const quitar = el('button', { type: 'button', class: 'btn btn-outline-danger btn-sm', 'data-quitar': '' }, 'Quitar');

        const fila = el('li', {
            class: 'list-group-item d-flex justify-content-between align-items-center flex-wrap gap-2',
            'data-id': item.id,
        });
        fila.append(detalle, oculto, quitar);
        lista.append(fila);

        actualizarVacio();
        resultado.replaceChildren();
        entrada.value = '';
        entrada.focus();
    }

    function mostrarEncontrado(item) {
        const cuerpo = el('div', { class: 'card-body' });
        cuerpo.append(
            el('h5', { class: 'card-title mb-1' }, item.nombre),
            el('p', { class: 'mb-1 small' }, `${item.tipo} · ${item.documento}`),
            el('p', { class: 'mb-1 small' }, `Correo: ${item.email} · Teléfono: ${item.telefono}`),
            el('p', { class: 'mb-2 small' }, `Estado: ${item.estado}`)
        );

        if (item.disponible) {
            const boton = el('button', { type: 'button', class: 'btn btn-success btn-sm' }, 'Agregar a la cuenta');
            boton.addEventListener('click', () => agregar(item));
            cuerpo.append(boton);
        } else {
            cuerpo.append(el('div', { class: 'alert alert-danger py-1 mb-0 small' },
                'Este titular no se puede asociar porque está suspendido.'));
        }

        resultado.replaceChildren(el('div', { class: 'card border-success mb-3' }, null));
        resultado.firstElementChild.append(cuerpo);
    }

    function mostrarNoEncontrado(texto) {
        const caja = el('div', { class: 'alert alert-warning' });
        caja.append(el('div', {}, `${texto} ¿Querés agregarlo?`));

        const enlaces = el('div', { class: 'd-flex flex-wrap gap-2 mt-2' });
        enlaces.append(
            el('a', { href: enlaceFisica, class: 'btn btn-sm btn-outline-primary' }, 'Agregar persona física'),
            el('a', { href: enlaceJuridica, class: 'btn btn-sm btn-outline-primary' }, 'Agregar persona jurídica')
        );
        caja.append(enlaces);
        resultado.replaceChildren(caja);
    }

    async function buscar() {
        const documento = entrada.value.trim();
        if (!documento) {
            mensaje('Ingresá el CUIT o CUIL para buscar.', 'secondary');
            return;
        }
        try {
            const respuesta = await fetch(`${urlBuscar}?q=${encodeURIComponent(documento)}`, {
                headers: { Accept: 'application/json' },
            });
            const datos = await respuesta.json();
            if (datos.encontrado) {
                mostrarEncontrado(datos.item);
            } else if (datos.error) {
                mensaje(datos.mensaje, 'danger');
            } else {
                mostrarNoEncontrado(datos.mensaje);
            }
        } catch (error) {
            mensaje('No se pudo completar la búsqueda. Probá de nuevo.', 'danger');
        }
    }

    botonBuscar.addEventListener('click', buscar);
    entrada.addEventListener('keydown', (evento) => {
        if (evento.key === 'Enter') {
            evento.preventDefault();
            buscar();
        }
    });

    lista.addEventListener('click', (evento) => {
        const boton = evento.target.closest('[data-quitar]');
        if (!boton) return;
        boton.closest('li[data-id]').remove();
        actualizarVacio();
    });

    actualizarVacio();
})();
```

**Cada parte del JavaScript:**

- **`(function () { ... })();`** es una función que se ejecuta sola. Sus variables no quedan globales, así no chocan con otros scripts de la página.
- **`if (!seccion) return;`**: si la página no tiene el buscador (por ejemplo, otra pantalla que carga el mismo archivo), no hace nada.
- **Variables** (`entrada`, `botonBuscar`, `resultado`, `lista`): se toman una vez con `getElementById` y se reutilizan.
- **`el(tag, attrs, texto)`**: crea elementos HTML con `createElement`. Se usa en lugar de concatenar HTML en texto para **evitar inyección de HTML**: `textContent` escribe el texto literal, aunque tenga `<`.
- **`idsElegidos()`**: lista los ids de los titulares ya en la lista. Sirve para no agregar el mismo dos veces.
- **`actualizarVacio()`**: muestra u oculta el mensaje "Todavía no hay titulares elegidos".
- **`mensaje(texto, tipo)`**: muestra una alerta de Bootstrap en la zona de resultados. `replaceChildren()` reemplaza el contenido anterior.
- **`agregar(item)`**: crea la fila de titular con su `input hidden` y el botón "Quitar", la agrega a la lista y limpia la búsqueda.
- **`mostrarEncontrado(item)`**: muestra la tarjeta con los datos. Si el titular está activo, ofrece "Agregar a la cuenta"; si está suspendido, muestra el motivo y no permite agregarlo.
- **`mostrarNoEncontrado(texto)`**: ofrece crear persona física o jurídica. Los enlaces ya incluyen `?next=` (paso 10), así que al guardar el titular se vuelve a este formulario.
- **`buscar()`** (`async`): lee el texto, llama a la vista con `fetch`, espera la respuesta JSON (`await`) y decide qué mostrar:
  - `encontrado` → tarjeta;
  - `error` → alerta roja (número mal digitado, sin buscar en la base);
  - si no, → ofrecer crear.
  - El `try/catch` muestra un mensaje si no hay conexión.
- **Eventos**:
  - `click` en el botón buscar.
  - `keydown` en la entrada: la tecla Enter también busca, y `preventDefault()` evita que se envíe el formulario.
  - `click` en la lista usa **delegación de eventos**: un solo listener escucha en `lista`, y `closest('[data-quitar]')` detecta si el clic fue en un botón "Quitar". Así funciona también con las filas agregadas después.

**Cómo comprobarlo:** en `/cuentas/nueva/`, escribir un CUIT/CUIL válido de un titular cargado y pulsar Buscar. Debe aparecer la tarjeta. Escribir uno con el último dígito cambiado: debe aparecer el error de dígito verificador y ningún botón para crear.

**Qué hay que notar:**

- El buscador **no decide nada en el navegador**. Valida y busca en el servidor. El JavaScript solo muestra lo que responde la vista.
- Los datos que viajan al formulario son solo ids (`name="titulares"`). El servidor vuelve a validar que existan y estén activos (`queryset` de `CuentaForm`).

---

## PASO 13: Migraciones

**Objetivo:** crear las tablas de titulares, cuentas y geografía en la base.

**Trabajamos en:** la terminal, carpeta `banco\` (la que contiene `manage.py`).

### 13.1 Proyecto nuevo (base vacía)

```powershell
..\.venv\Scripts\python.exe manage.py makemigrations geografica titulares cuentas
..\.venv\Scripts\python.exe manage.py migrate
```

**Qué hacen los comandos:**

- `makemigrations` compara los modelos con el estado anterior y escribe, en `migrations/`, un archivo con los cambios. El orden de las apps importa: `geografica` primero, porque `titulares` la referencia en `Domicilio`.
- `migrate` ejecuta esos archivos sobre la base y crea las tablas.

### 13.2 Proyecto que ya tiene datos (cambio de CUIL/CUIT a `cuit_cuil`)

Si la base ya tiene titulares cargados con los campos viejos (`cuil` en persona física y `cuit` en jurídica), no alcanza con borrar y volver a crear las tablas: se pierden datos. Se usa una **migración de datos**. Así quedó la migración `titulares/migrations/0007_cuit_cuil_en_titular.py`:

```python
from django.db import migrations, models

from titulares.validadores import validar_cuit_cuil


def copiar_a_titular(apps, schema_editor):
    """Pasa el CUIL de personas físicas y el CUIT de jurídicas al campo común de Titular."""
    Titular = apps.get_model('titulares', 'Titular')
    PersonaFisica = apps.get_model('titulares', 'PersonaFisica')
    PersonaJuridica = apps.get_model('titulares', 'PersonaJuridica')

    for persona in PersonaFisica.objects.all():
        Titular.objects.filter(pk=persona.pk).update(cuit_cuil=persona.cuil)
    for empresa in PersonaJuridica.objects.all():
        Titular.objects.filter(pk=empresa.pk).update(cuit_cuil=empresa.cuit)

    # Sin CUIT/CUIL no se puede volver el campo obligatorio: se corta con un mensaje claro.
    sin_numero = Titular.objects.filter(cuit_cuil__isnull=True).count()
    if sin_numero:
        raise RuntimeError(
            f'{sin_numero} titular(es) no tienen CUIL/CUIT. Cargalo antes de migrar.')


def copiar_a_hijos(apps, schema_editor):
    """Inversa: devuelve el número a la tabla de cada tipo de titular."""
    Titular = apps.get_model('titulares', 'Titular')
    PersonaFisica = apps.get_model('titulares', 'PersonaFisica')
    PersonaJuridica = apps.get_model('titulares', 'PersonaJuridica')

    for titular in Titular.objects.all():
        if PersonaFisica.objects.filter(pk=titular.pk).exists():
            PersonaFisica.objects.filter(pk=titular.pk).update(cuil=titular.cuit_cuil)
        elif PersonaJuridica.objects.filter(pk=titular.pk).exists():
            PersonaJuridica.objects.filter(pk=titular.pk).update(cuit=titular.cuit_cuil)


class Migration(migrations.Migration):

    dependencies = [
        ('titulares', '0006_personafisica_user'),
    ]

    operations = [
        # 1. Agregamos el campo en Titular, primero permitiendo null para poder copiar.
        migrations.AddField(
            model_name='titular',
            name='cuit_cuil',
            field=models.CharField(max_length=11, null=True, unique=True, verbose_name='CUIT/CUIL'),
        ),
        # 2. Copiamos los datos desde las tablas de persona física y jurídica.
        migrations.RunPython(copiar_a_titular, copiar_a_hijos),
        # 3. Ahora el campo es obligatorio (no null, no blank) en el titular base.
        migrations.AlterField(
            model_name='titular',
            name='cuit_cuil',
            field=models.CharField(max_length=11, unique=True, validators=[validar_cuit_cuil],
                                   verbose_name='CUIT/CUIL'),
        ),
        # 4. Quitamos los campos viejos de los hijos.
        migrations.RemoveField(
            model_name='personafisica',
            name='cuil',
        ),
        migrations.RemoveField(
            model_name='personajuridica',
            name='cuit',
        ),
    ]
```

**Cómo funciona una migración de datos:**

- Las funciones reciben `apps`, que contiene los modelos **tal como estaban en esa migración**, no los de `models.py` (que pueden haber cambiado). Por eso usan `apps.get_model`.
- `RunPython(adelante, atras)` ejecuta la función de datos. El segundo argumento es lo que hace `migrate` al **revertir**.
- El orden de las operaciones es lo importante: primero se agrega el campo que permite nulo, después se copian los datos, después se vuelve obligatorio y recién al final se borran los campos viejos. Si se borrara antes, se perderían los datos.
- Antes de volver obligatorio el campo, la función cuenta cuántos titulares quedaron sin número y corta con un mensaje claro. Así nunca queda una base a medio migrar.
- `copiar_a_hijos` es la inversa: si alguien revierte la migración, los números vuelven a la tabla de cada tipo.

**Cómo comprobarlo:**

```powershell
..\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
```

Debe responder `No changes detected`: los modelos y las migraciones coinciden.

**Qué hay que notar:**

- **`validators=[validar_cuit_cuil]` aparece en la migración** porque es parte del campo. Si el modelo tiene un validador y la migración no, `makemigrations` detecta una diferencia y lo informa.
- Importar `validar_cuit_cuil` dentro de una migración es aceptable acá porque es una función pura. En general, una migración no debería depender del código de la app, porque ese código puede cambiar después.

---

## PASO 14: Pruebas y verificación

**Objetivo:** comprobar que las reglas se cumplen, sin depender de la pantalla.

**Trabajamos en:** `titulares/tests/` y `cuentas/tests/`.

### 14.1 Ejecutar las pruebas

```powershell
..\.venv\Scripts\python.exe manage.py test
```

Un resultado correcto termina con `OK`. En el proyecto de referencia son **124 pruebas**.

### 14.2 Prueba de la regla del CUIT/CUIL: `titulares/tests/test_modelos.py`

```python
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from titulares.models import PersonaFisica, PersonaJuridica, Titular


def crear_persona(dni='30123456', cuit_cuil='20301234563'):
    return PersonaFisica.objects.create(
        nombre='Juan', apellido='Pérez', dni=dni, cuit_cuil=cuit_cuil, edad=40)


class CuitCuilObligatorioTests(TestCase):
    """CUIT/CUIL es un solo campo en Titular: obligatorio y único para todos los titulares."""

    def test_titular_sin_cuit_cuil_no_pasa_validacion(self):
        titular = Titular(nombre='Sin número')
        with self.assertRaises(ValidationError) as ctx:
            titular.full_clean()
        self.assertIn('cuit_cuil', ctx.exception.message_dict)

    def test_persona_fisica_y_juridica_usan_el_mismo_campo(self):
        pf = crear_persona(dni='30123456', cuit_cuil='20301234563')
        pj = PersonaJuridica.objects.create(nombre='Comercio SRL', cuit_cuil='30711122233')
        self.assertEqual(Titular.objects.get(pk=pf.pk).cuit_cuil, '20301234563')
        self.assertEqual(Titular.objects.get(pk=pj.pk).cuit_cuil, '30711122233')

    def test_no_se_repite_el_mismo_cuit_cuil(self):
        crear_persona(dni='30123456', cuit_cuil='20301234563')
        with self.assertRaises(IntegrityError), transaction.atomic():
            PersonaJuridica.objects.create(nombre='Otra', cuit_cuil='20301234563')
```

**Qué prueba cada test:**

- `crear_persona` es una **función auxiliar**: arma una persona con datos por defecto para no repetir código en cada test.
- `test_titular_sin_cuit_cuil_no_pasa_validacion`: `full_clean()` es la validación completa del modelo. Debe fallar si falta el CUIT/CUIL.
- `test_persona_fisica_y_juridica_usan_el_mismo_campo`: confirma que los dos tipos guardan el número en la misma tabla base.
- `test_no_se_repite_el_mismo_cuit_cuil`: la base rechaza un segundo titular con el mismo número. `transaction.atomic()` aísla el error para que el resto de la prueba siga funcionando.

### 14.3 Pruebas del validador: `titulares/tests/test_validadores.py` (resumen)

Prueban cada caso de `error_cuit_cuil`:

- número válido → `None`;
- menos de 11 dígitos, con guiones, vacío o `None` → mensaje de 11 dígitos;
- prefijo inválido (`10...`) → mensaje de prefijo;
- último dígito cambiado → mensaje de dígito verificador;
- `validar_cuit_cuil` → lanza `ValidationError` en los casos inválidos.

### 14.4 Lista de verificación manual

Comprobar en el navegador (con `runserver` y el superusuario):

1. `/titulares/nueva/fisica/` → el campo **CUIT/CUIL** es obligatorio. Con 11 dígitos inválidos, muestra el mensaje junto al campo.
2. Cargar una persona física con un CUIL cuyo DNI no coincida → error "no corresponde al DNI".
3. `/titulares/nueva/juridica/` → mismo comportamiento con CUIT/CUIL; no hay campo `cuit` aparte.
4. `/titulares/<id>/` → se muestra **CUIT/CUIL** (una sola fila, en ambos tipos).
5. `/cuentas/nueva/` → buscar por CUIT/CUIL válido: aparece la tarjeta. Número mal digitado: aparece el error y no el botón de crear.
6. Crear una cuenta de ahorro con un titular → aparece en `/cuentas/` con número de 14 dígitos.
7. Suspender el único titular de una cuenta → la cuenta queda suspendida.
8. `/admin/` → no aparece botón "Eliminar" en titulares ni cuentas.

---

## Resumen de archivos

| Archivo | Qué hace |
|---|---|
| `banco/settings.py` | Apps, plantillas, estáticos, idioma y zona horaria |
| `banco/formularios.py` | `EstiloBootstrapMixin`: estilo de Bootstrap para los formularios |
| `banco/permisos.py` | `solo_staff`: decorador que restringe pantallas al administrador |
| `banco/views.py` | `inicio` y `gestion` |
| `banco/urls.py` | Rutas del proyecto |
| `geografica/models.py` | Provincia, Departamento y Localidad (apuntes 03 a 05) |
| `titulares/models.py` | `Titular` (con `cuit_cuil`), `PersonaFisica`, `PersonaJuridica`, `Domicilio` |
| `titulares/validadores.py` | Validación de CUIT/CUIL |
| `titulares/forms.py` | Formularios de persona física, jurídica y domicilio |
| `titulares/views.py` | Pantallas, suspensión, domicilio, buscador y endpoints JSON |
| `titulares/urls.py` | Rutas de titulares |
| `titulares/admin.py` | Admin de titulares sin borrado y con búsqueda por CUIT/CUIL |
| `titulares/migrations/0007_cuit_cuil_en_titular.py` | Migración de datos del campo unificado |
| `accesos/models.py` | `PerfilSeguridad` y la señal que lo crea con cada usuario (paso 15.4) |
| `accesos/forms.py` | `LoginDNIForm`: ingreso por DNI con bloqueo a 3 intentos (paso 15.7) |
| `accesos/middleware.py` | `ClaveVencidaMiddleware`: clave vencida o inicial (paso 15.8) |
| `accesos/views.py`, `accesos/urls.py` | Login, logout y cambio de clave (paso 15.9) |
| `accesos/admin.py` | Desbloquear y forzar cambio de clave (paso 15.11) |
| `accesos/tests/test_acceso.py` | Pruebas del ingreso (paso 15.13) |
| `portal/views.py`, `portal/urls.py` | Área del titular: cuentas, movimientos y domicilio (paso 16) |
| `cuentas/management/commands/crear_datos_prueba.py` | Comando que crea el administrador y el titular de prueba (paso 17) |
| `templates/accesos/login.html`, `templates/accesos/cambiar_clave.html` | Pantallas de ingreso y cambio de clave (paso 15.10) |
| `templates/portal/inicio.html`, `templates/portal/cuenta.html` | Pantallas del titular (paso 16) |
| `templates/crud/confirmar.html` | Confirmación genérica antes de suspender o reactivar (paso 18) |
| `static/js/main.js` | Scripts generales del sitio (paso 18) |
| `cuentas/models.py` | Cuentas, caja de ahorro, cuenta corriente, movimientos y titularidades |
| `cuentas/forms.py` | `CuentaForm` y `MovimientoForm` |
| `cuentas/views.py` | Pantallas de cuentas y panel de prueba |
| `cuentas/urls.py` | Rutas de cuentas |
| `cuentas/admin.py` | Admin de cuentas con regla "al menos un titular" |
| `cuentas/datos_prueba.py` | Datos de prueba y `cuil_para` |
| `cuentas/static/cuentas/js/buscar_titulares.js` | Buscador de titulares en el formulario de cuentas |
| `templates/cuentas/formulario.html` | Formulario de cuentas con el buscador |
| `templates/titulares/detalle.html` | Muestra CUIT/CUIL en ambos tipos |

---


---

## PASO 15: Login de BANCO (app `accesos`)

**Objetivo:** el ingreso se hace con DNI y clave. La clave se guarda con hash Argon2, la cuenta se bloquea a los 3 intentos fallidos, la clave vence cada 90 días, hay una clave inicial que obliga a cambiarla, y suspender a un titular le impide entrar.

Esta parte incorpora por completo el login que antes estaba en un apunte aparte. Todo el código necesario está en esta guía.

> **Nota:** la guía no se probó dentro del proyecto de la cátedra. El código se revisó contra la documentación de Django 5.1 o superior. Si algo no coincide con tu versión, avisá.

### 15.0 Qué vamos a hacer

1. Crear la app `accesos`.
2. Configurar hash, validadores de clave, login y protección global en `settings.py`.
3. Crear el modelo `PerfilSeguridad` (intentos, bloqueo, fecha de cambio de clave).
4. Crear el usuario automáticamente al cargar una persona física, con el DNI.
5. Sincronizar la suspensión del titular con el acceso.
6. Escribir el formulario de login con bloqueo a 3 intentos.
7. Escribir el middleware que obliga a cambiar la clave vencida o inicial.
8. Crear las vistas y rutas de login, logout y cambio de clave.
9. Crear los templates.
10. Agregar desbloqueo y forzado de cambio al admin.
11. Migrar, cargar datos existentes y probar.

### 15.1 Conceptos clave del login

- **Hash:** transformación de un solo sentido. La base guarda el hash, nunca la clave. Django no puede "devolver" la clave original.
- **Argon2:** algoritmo de hash diseñado para resistir ataques con GPU. Es el recomendado por OWASP.
- **Salt:** valor aleatorio que se mezcla con la clave antes del hash. Dos usuarios con la misma clave tienen hashes distintos.
- **`set_password()` vs. asignar el campo:** `set_password()` aplica el hash. Escribir `user.password = 'abc'` guarda la clave en texto plano y no permite ingresar.
- **Contraseña inutilizable (`set_unusable_password()`):** el usuario existe pero no puede ingresar hasta que alguien le ponga una clave.
- **Bloqueo:** después de N intentos fallidos la cuenta no acepta más intentos hasta que un administrador la desbloquee.
- **Middleware:** código que corre en cada pedido, antes de la vista. Lo usamos para forzar el cambio de clave y para exigir login en todo el sitio.

### 15.2 Crear la app `accesos` y Argon2

**Trabajamos en:** la carpeta que contiene `manage.py`.

1. Ejecutar:

   ```bash
   ..\.venv\Scripts\python.exe manage.py startapp accesos
   ..\.venv\Scripts\python.exe -m pip install "django[argon2]"
   ```

   > **Nota:** también se puede agregar `django[argon2]` a `requirements.txt` si el proyecto lo usa.

**Qué hace este paso:** `startapp` crea la carpeta `accesos/` con los archivos vacíos que Django necesita. Separar la seguridad en su propia app evita mezclarla con la lógica de titulares y cuentas. Argon2 no viene incluido en Django: `django[argon2]` instala `argon2-cffi`, que el hasher usa por debajo.

**Cómo comprobarlo:** `..\.venv\Scripts\python.exe -c "import argon2; print('ok')"` imprime `ok`.

### 15.3 Configurar `settings.py`

**Trabajamos en:** `banco/settings.py`.

1. Agregar `'accesos'` y `'portal'` a `INSTALLED_APPS`:

   ```python
   INSTALLED_APPS = [
       'django.contrib.admin',
       'django.contrib.auth',
       'django.contrib.contenttypes',
       'django.contrib.sessions',
       'django.contrib.messages',
       'django.contrib.staticfiles',
       'accesos',
       'cuentas',
       'titulares',
       'geografica',
       'portal',
   ]
   ```

2. Reemplazar `MIDDLEWARE` completo por:

   ```python
   MIDDLEWARE = [
       'django.middleware.security.SecurityMiddleware',
       'django.contrib.sessions.middleware.SessionMiddleware',
       'django.middleware.common.CommonMiddleware',
       'django.middleware.csrf.CsrfViewMiddleware',
       'django.contrib.auth.middleware.AuthenticationMiddleware',
       'django.contrib.auth.middleware.LoginRequiredMiddleware',  # exige login en todo el sitio
       'accesos.middleware.ClaveVencidaMiddleware',               # obliga a cambiar clave vencida
       'django.contrib.messages.middleware.MessageMiddleware',
       'django.middleware.clickjacking.XFrameOptionsMiddleware',
   ]
   ```

3. Agregar al final del archivo:

   ```python
   # --- Hash de claves: Argon2 primero. Las claves viejas siguen funcionando y se rehashean al ingresar.
   PASSWORD_HASHERS = [
       'django.contrib.auth.hashers.Argon2PasswordHasher',
       'django.contrib.auth.hashers.PBKDF2PasswordHasher',
   ]

   # --- Reglas de clave: se aplican al cambiar la clave, al crear superusuarios y desde el admin.
   AUTH_PASSWORD_VALIDATORS = [
       {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
       {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {'min_length': 12}},
       {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
       {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
   ]

   # --- Login
   LOGIN_URL = 'login'
   LOGIN_REDIRECT_URL = 'banco_inicio'
   LOGOUT_REDIRECT_URL = 'login'

   # --- Seguridad de acceso (valores propios de BANCO)
   MAX_INTENTOS_FALLIDOS = 3     # al llegar a este número, la cuenta se bloquea
   CLAVE_DIAS_VENCIMIENTO = 90   # días hasta que la clave debe cambiarse
   ```

**Qué hace este paso:** `INSTALLED_APPS` le indica a Django que `accesos` y `portal` existen. `MIDDLEWARE` define los filtros por los que pasa cada pedido, en orden, y el orden importa: `ClaveVencidaMiddleware` va después de `AuthenticationMiddleware` porque necesita saber quién es el usuario. `PASSWORD_HASHERS` elige cómo se guardan las claves: Argon2 primero, y PBKDF2 solo para leer claves viejas. `AUTH_PASSWORD_VALIDATORS` rechaza claves débiles. `MAX_INTENTOS_FALLIDOS` y `CLAVE_DIAS_VENCIMIENTO` son constantes propias de BANCO: cambiar su valor cambia el comportamiento sin tocar código.

**Qué hay que notar:**

- **`LoginRequiredMiddleware`:** exige sesión en todas las rutas. Así no hace falta poner `@login_required` en cada vista. Las vistas públicas se marcan con `@login_not_required` (paso 6.2).
- **`MinimumLengthValidator` en 12:** es el mínimo recomendado hoy. Se puede subir.

**Cómo comprobarlo:** `manage.py check` va a fallar hasta crear los archivos de los pasos 15.7 y 15.8, porque `MIDDLEWARE` apunta a clases que todavía no existen. Es normal. Al terminar el paso 15.9, tiene que terminar sin errores.

### 15.4 Modelo `PerfilSeguridad`

**Objetivo:** guardar intentos fallidos, estado de bloqueo y fecha del último cambio de clave, sin tocar la tabla de usuarios de Django.

**Trabajamos en:** `accesos/models.py`. Reemplazarlo completo por:

```python
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone


class PerfilSeguridad(models.Model):
    """Datos de seguridad de cada usuario. Se crea solo, junto con el usuario."""
    usuario = models.OneToOneField(settings.AUTH_USER_MODEL,
                                   on_delete=models.CASCADE,
                                   related_name='perfil_seguridad')
    intentos_fallidos = models.PositiveSmallIntegerField(default=0)
    bloqueado = models.BooleanField(default=False)
    # None significa que nunca cambió la clave: debe cambiarla en el primer ingreso.
    fecha_cambio_clave = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'perfil de seguridad'
        verbose_name_plural = 'perfiles de seguridad'

    def __str__(self):
        return f'Seguridad de {self.usuario.username}'

    def clave_vencida(self):
        if self.fecha_cambio_clave is None:
            return True
        vence = self.fecha_cambio_clave + timedelta(days=settings.CLAVE_DIAS_VENCIMIENTO)
        return timezone.now() > vence

    def registrar_fallo(self):
        self.intentos_fallidos += 1
        if self.intentos_fallidos >= settings.MAX_INTENTOS_FALLIDOS:
            self.bloqueado = True
        self.save(update_fields=['intentos_fallidos', 'bloqueado'])

    def registrar_exito(self):
        self.intentos_fallidos = 0
        self.save(update_fields=['intentos_fallidos'])


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def crear_perfil_seguridad(sender, instance, created, **kwargs):
    # Cada usuario nuevo recibe su perfil. Así siempre existe y no hay que crearlo a mano.
    if created:
        PerfilSeguridad.objects.create(usuario=instance)
```

**Qué hace este código:**

- `OneToOneField` une el perfil con el usuario sin modificar la tabla `User` de Django.
- `clave_vencida()` concentra la regla del vencimiento en un solo lugar: el middleware y el admin usan el mismo método.
- `registrar_fallo()` suma un intento y bloquea al llegar al límite. Se guarda en la base, no en la sesión: cerrar el navegador no reinicia los intentos.
- `registrar_exito()` borra el contador después de un ingreso correcto.
- La señal `post_save` crea el perfil cada vez que se crea un usuario, incluido el superusuario.
- `fecha_cambio_clave = None` es la clave inicial. Sin fecha, `clave_vencida()` devuelve `True`.

**Cómo comprobarlo:** en `manage.py shell`:

```python
from django.contrib.auth import get_user_model
from accesos.models import PerfilSeguridad
get_user_model().objects.create_user(username='99999999')
PerfilSeguridad.objects.filter(usuario__username='99999999').exists()   # debe dar True
```

Después, borrar ese usuario de prueba desde el admin.

### 15.5 Vincular la persona física con su usuario

**Objetivo:** cada persona física tiene un usuario cuyo `username` es su DNI.

**Trabajamos en:** `titulares/models.py`, `titulares/forms.py` y la consola.

1. En `titulares/models.py`, `PersonaFisica` tiene el campo de usuario (ya está en el paso 3, si lo copiaste de esta guía; si no, agregarlo):

   ```python
   class PersonaFisica(Titular):
       apellido = models.CharField(max_length=100)
       dni = models.CharField(max_length=8, unique=True)
       edad = models.IntegerField()
       # Usuario para ingresar a BANCO. El username es el DNI.
       user = models.OneToOneField(settings.AUTH_USER_MODEL,
                                   null=True, blank=True,
                                   on_delete=models.PROTECT,
                                   related_name='persona')
   ```

   Agregar `from django.conf import settings` arriba del archivo. Si el modelo ya tiene `cuit_cuil` (paso 3), mantenelo: el campo de CUIT/CUIL no cambia.

2. En `titulares/forms.py`, agregar `from django.contrib.auth import get_user_model` y reemplazar `clean_dni` y `save` dentro de `PersonaFisicaForm` por:

   ```python
       def clean_dni(self):
           dni = self.cleaned_data['dni'].strip()
           if not re.fullmatch(r'\d{7,8}', dni):
               raise forms.ValidationError('El DNI debe tener 7 u 8 dígitos, sin puntos.')
           # El DNI es el usuario de ingreso: no puede existir otro usuario con ese nombre.
           otro = get_user_model().objects.filter(username=dni)
           if self.instance.pk and self.instance.user_id:
               otro = otro.exclude(pk=self.instance.user_id)
           if otro.exists():
               raise forms.ValidationError('Ya existe un usuario de acceso con ese DNI.')
           return dni

       def save(self, commit=True):
           persona = super().save(commit=False)
           Usuario = get_user_model()
           if persona.user_id is None:
               # Sin clave: el usuario existe, pero no puede ingresar hasta que se le asigne una.
               persona.user = Usuario.objects.create_user(username=persona.dni)
           elif persona.user.username != persona.dni:
               persona.user.username = persona.dni
               persona.user.save(update_fields=['username'])
           if commit:
               persona.save()
           return persona
   ```

   Se conserva el `clean()` del paso 5, que cruza DNI y CUIT/CUIL.

3. Generar y aplicar la migración:

   ```bash
   ..\.venv\Scripts\python.exe manage.py makemigrations titulares
   ..\.venv\Scripts\python.exe manage.py migrate
   ```

4. Vincular las personas que ya existían (una sola vez). En `manage.py shell`:

   ```python
   from django.contrib.auth import get_user_model
   from titulares.models import PersonaFisica

   for persona in PersonaFisica.objects.filter(user__isnull=True):
       persona.user = get_user_model().objects.create_user(username=persona.dni)
       persona.save(update_fields=['user'])
   ```

   Salir con `exit()`.

**Qué hace este paso:**

- `create_user(username=...)` sin clave crea el usuario pero no le permite ingresar. La persona existe en el sistema desde el alta y la clave se asigna después.
- `clean_dni` avisa en el formulario si el DNI ya es el usuario de otra persona. Es mejor avisar acá que fallar en la base.
- `save()` mantiene sincronizados el DNI y el `username` cuando alguien edita la persona.
- `on_delete=PROTECT` impide borrar el usuario mientras tenga una persona vinculada.
- El bucle de la consola vincula a los titulares cargados antes de este paso, porque el formulario solo actúa sobre altas y ediciones.

**Cómo comprobarlo:** crear una persona física desde BANCO. En el admin de Django, en "Usuarios", debe aparecer un usuario con el DNI como nombre. En la consola, `PersonaFisica.objects.filter(user__isnull=True).count()` debe dar `0`.

### 15.6 Suspender el titular también suspende el acceso

**Objetivo:** un titular suspendido no puede ingresar. Al reactivarlo, vuelve a poder hacerlo.

**Trabajamos en:** `titulares/models.py`, clase `Titular`. Agregar el método y llamarlo desde `suspender()` y `reactivar()`:

```python
    def _sincronizar_acceso(self, activo):
        try:
            persona = self.personafisica
        except ObjectDoesNotExist:
            return  # las personas jurídicas no tienen usuario
        if persona.user_id:
            persona.user.is_active = activo
            persona.user.save(update_fields=['is_active'])

    def suspender(self):
        self.activo = False
        self.fecha_suspension = timezone.now()
        self.save(update_fields=['activo', 'fecha_suspension'])
        self._ajustar_cuentas()
        self._sincronizar_acceso(False)

    def reactivar(self):
        self.activo = True
        self.fecha_suspension = None
        self.save(update_fields=['activo', 'fecha_suspension'])
        self._sincronizar_acceso(True)
```

Agregar `from django.core.exceptions import ObjectDoesNotExist` si no está.

**Qué hace este paso:** en lugar de revisar el estado en cada vista, se cambia `is_active` del usuario, que Django ya respeta en el login. `_sincronizar_acceso` ignora a las personas jurídicas: el `try/except` evita el error que aparecería al pedir `personafisica` a un titular que no lo es.

**Qué hay que notar:** hay dos sistemas de "activo". `Titular.activo` es del negocio y `User.is_active` es del acceso. Este método los mantiene iguales.

**Cómo comprobarlo:** suspender una persona física que tenga usuario. En la consola, `User.objects.get(username='DNI').is_active` debe dar `False`. Reactivarla debe dar `True`.

### 15.7 Formulario de login con bloqueo a 3 intentos

**Objetivo:** el login pide DNI y clave. Después de 3 fallos, el DNI queda bloqueado.

**Trabajamos en:** `accesos/forms.py` (archivo nuevo):

```python
from django import forms
from django.contrib.auth.forms import AuthenticationForm

from .models import PerfilSeguridad


class LoginDNIForm(AuthenticationForm):
    """Ingreso con DNI y clave. Bloquea el acceso tras varios intentos fallidos."""

    MENSAJE_BLOQUEO = ('Tu acceso está bloqueado por demasiados intentos fallidos. '
                       'Pedí al administrador que lo desbloquee.')

    def __init__(self, request=None, *args, **kwargs):
        super().__init__(request, *args, **kwargs)
        self.fields['username'].label = 'DNI'
        self.fields['username'].widget.attrs.update({
            'class': 'form-control', 'inputmode': 'numeric', 'autofocus': True})
        self.fields['password'].widget.attrs.update({'class': 'form-control'})

    def clean(self):
        dni = (self.data.get(self.add_prefix('username')) or '').strip()
        perfil = (PerfilSeguridad.objects.select_related('usuario')
                  .filter(usuario__username=dni).first())

        if perfil and perfil.bloqueado:
            raise forms.ValidationError(self.MENSAJE_BLOQUEO)
        if perfil and not perfil.usuario.is_active:
            raise forms.ValidationError('La cuenta no está habilitada. Consultá en administración.')

        try:
            datos = super().clean()
        except forms.ValidationError:
            if perfil:
                perfil.registrar_fallo()
                if perfil.bloqueado:
                    raise forms.ValidationError(self.MENSAJE_BLOQUEO)
            raise

        if perfil:
            perfil.registrar_exito()
        return datos
```

**Qué hace este código:**

- `AuthenticationForm` ya valida la clave. `LoginDNIForm` agrega dos cosas: revisa el bloqueo antes de validar, para no seguir aceptando intentos sobre un DNI bloqueado, y suma un fallo cuando la validación no pasa.
- `self.data.get(self.add_prefix('username'))` lee el DNI que llegó en el formulario. Si el DNI no existe, `perfil` es `None` y no hay contador que sumar.
- Un ingreso correcto llama a `registrar_exito()`, que borra los fallos anteriores.

**Qué hay que notar:**

- **Mismo mensaje para DNI inexistente y clave incorrecta:** así no se puede averiguar qué DNI existe.
- **Compromiso del bloqueo:** el mensaje de bloqueo sí confirma que el DNI existe. Es un costo aceptado a cambio de frenar la fuerza bruta.

**Cómo comprobarlo:** con un DNI válido, probar tres veces con clave incorrecta. El tercer intento tiene que mostrar el mensaje de bloqueo. Después, con la clave correcta, no debe entrar.

### 15.8 Middleware de clave vencida o inicial

**Objetivo:** si la clave venció o es la inicial, el usuario solo puede cambiarla o salir.

**Trabajamos en:** `accesos/middleware.py` (archivo nuevo):

```python
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse

from .models import PerfilSeguridad


class ClaveVencidaMiddleware:
    """Si la clave venció o nunca se cambió, redirige a la pantalla de cambio de clave."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = request.user
        if usuario.is_authenticated and request.path not in self._rutas_libres():
            perfil, _ = PerfilSeguridad.objects.get_or_create(usuario=usuario)
            if perfil.clave_vencida():
                messages.warning(request, 'Tu clave venció o es la inicial. Cambiala para seguir.')
                return redirect('cambiar_clave')
        return self.get_response(request)

    def _rutas_libres(self):
        return {reverse('cambiar_clave'), reverse('logout')}
```

**Qué hace este código:** corre en cada pedido. Si el usuario está logueado y su clave venció o es la inicial, lo redirige a cambiarla. Las dos rutas libres evitan un bucle: si la página de cambio de clave también redirigiera, nunca podría mostrarse. `logout` queda libre para que la persona pueda salir sin cambiar la clave.

**Qué hay que notar:**

- **`get_or_create`:** cubre a los superusuarios creados antes de la señal.
- **Rutas libres:** si no se excluyen `cambiar_clave` y `logout`, el usuario queda en un bucle de redirecciones.

**Cómo comprobarlo:** en el admin, forzar el cambio de clave a un perfil (paso 15.11). Entrar con esa cuenta y navegar: cualquier página debe llevar a `/acceso/clave/cambiar/`. Desde esa pantalla, "Salir" debe cerrar la sesión sin pedir el cambio.

### 15.9 Vistas y rutas de acceso

**Objetivo:** login, logout y cambio de clave.

**Trabajamos en:** `accesos/views.py`, `accesos/urls.py` (archivos nuevos) y `banco/urls.py`.

1. `accesos/views.py`:

   ```python
   from django.contrib.auth.views import PasswordChangeView
   from django.urls import reverse_lazy
   from django.utils import timezone

   from .models import PerfilSeguridad


   class CambiarClaveView(PasswordChangeView):
       template_name = 'accesos/cambiar_clave.html'
       success_url = reverse_lazy('banco_inicio')

       def form_valid(self, form):
           respuesta = super().form_valid(form)
           perfil, _ = PerfilSeguridad.objects.get_or_create(usuario=self.request.user)
           perfil.fecha_cambio_clave = timezone.now()
           perfil.save(update_fields=['fecha_cambio_clave'])
           return respuesta
   ```

2. `accesos/urls.py`:

   ```python
   from django.contrib.auth.views import LoginView, LogoutView
   from django.urls import path

   from . import views
   from .forms import LoginDNIForm


   urlpatterns = [
       path('login/', LoginView.as_view(
           template_name='accesos/login.html',
           authentication_form=LoginDNIForm,
           redirect_authenticated_user=True,
       ), name='login'),
       path('logout/', LogoutView.as_view(), name='logout'),
       path('clave/cambiar/', views.CambiarClaveView.as_view(), name='cambiar_clave'),
   ]
   ```

3. `banco/urls.py`: agregar las rutas de acceso y del portal. Las demás quedan igual:

   ```python
   from django.contrib import admin
   from django.urls import include, path

   from . import views

   urlpatterns = [
       path("admin/", admin.site.urls),
       path("acceso/", include("accesos.urls")),
       path("", views.inicio, name="banco_inicio"),
       path("gestion/", views.gestion, name="banco_gestion"),
       path("mi-banco/", include("portal.urls")),
       path("cuentas/", include("cuentas.urls")),
       path("titulares/", include("titulares.urls")),
   ]
   ```

**Qué hace este paso:** `LoginView` valida con `LoginDNIForm` y maneja la sesión. `LogoutView` la cierra. `PasswordChangeView` cambia la clave aplicando `AUTH_PASSWORD_VALIDATORS`. Lo propio de BANCO es `CambiarClaveView`, que además guarda la fecha del cambio: sin esa fecha, el middleware del paso 15.8 seguiría mandando al usuario a cambiar la clave. `include("accesos.urls")` deja las rutas bajo `/acceso/`.

**Qué hay que notar:**

- **`LogoutView` solo acepta POST:** así un enlace o una imagen no puede cerrar la sesión de alguien. Por eso el botón "Salir" es un formulario.
- **`redirect_authenticated_user=True`:** si ya hay sesión, `/acceso/login/` lleva al inicio.

**Cómo comprobarlo:** visitar `/acceso/login/`: debe mostrar el campo "DNI". Visitar `/acceso/clave/cambiar/` sin sesión: debe redirigir al login. `manage.py check` debe terminar sin errores.

### 15.10 Templates del acceso y botón "Salir"

**Trabajamos en:** `templates/accesos/login.html`, `templates/accesos/cambiar_clave.html` (nuevos) y `templates/base.html`.

1. `templates/accesos/login.html`:

   ```html
   {% extends 'base.html' %}

   {% block titulo_pagina %}Ingreso{% endblock %}

   {% block contenido %}
       <div class="row justify-content-center">
           <div class="col-md-5">
               <div class="card shadow-sm">
                   <div class="card-body p-4">
                       <h1 class="h4 mb-3"><i class="fa-solid fa-lock"></i> Ingreso a BANCO</h1>

                       {% if form.non_field_errors %}
                           <div class="alert alert-danger">
                               {% for error in form.non_field_errors %}<div>{{ error }}</div>{% endfor %}
                           </div>
                       {% endif %}

                       <form method="post" novalidate>
                           {% csrf_token %}
                           {% for campo in form %}
                               <div class="mb-3">
                                   <label class="form-label" for="{{ campo.id_for_label }}">{{ campo.label }}</label>
                                   {{ campo }}
                                   {% for error in campo.errors %}<div class="text-danger small">{{ error }}</div>{% endfor %}
                               </div>
                           {% endfor %}
                           <input type="hidden" name="next" value="{{ next }}">
                           <button type="submit" class="btn btn-primary w-100">
                               <i class="fa-solid fa-right-to-bracket"></i> Ingresar
                           </button>
                       </form>
                   </div>
               </div>
           </div>
       </div>
   {% endblock %}
   ```

2. `templates/accesos/cambiar_clave.html`:

   ```html
   {% extends 'base.html' %}

   {% block titulo_pagina %}Cambiar clave{% endblock %}

   {% block contenido %}
       <div class="row justify-content-center">
           <div class="col-md-5">
               <div class="card shadow-sm">
                   <div class="card-body p-4">
                       <h1 class="h4 mb-3"><i class="fa-solid fa-key"></i> Cambiar clave</h1>
                       <p class="small text-muted">
                           La clave debe tener al menos 12 caracteres, no ser común y no parecerse a tus datos.
                       </p>

                       <form method="post" novalidate>
                           {% csrf_token %}
                           {% for campo in form %}
                               <div class="mb-3">
                                   <label class="form-label" for="{{ campo.id_for_label }}">{{ campo.label }}</label>
                                   {{ campo }}
                                   {% for error in campo.errors %}<div class="text-danger small">{{ error }}</div>{% endfor %}
                               </div>
                           {% endfor %}
                           <button type="submit" class="btn btn-primary w-100">Guardar nueva clave</button>
                       </form>
                   </div>
               </div>
           </div>
       </div>
   {% endblock %}
   ```

3. `templates/base.html`: reemplazar cada enlace "Salir" (que apunta a `banco_inicio`) por este formulario. Buscalos con `Ctrl+F` buscando `Salir`. Lo mismo en `templates/titulares/detalle.html` si tiene uno propio:

   ```html
   <form method="post" action="{% url 'logout' %}" class="d-inline">
       {% csrf_token %}
       <button type="submit" class="btn btn-outline-secondary btn-sm">
           <i class="fa-solid fa-right-from-bracket"></i> Salir
       </button>
   </form>
   ```

4. `templates/inicio.html`: la portada es pública y el login no aparece ahí. Solo hay un botón según el estado de la sesión. Debajo del texto de bienvenida:

   ```html
   {% if user.is_authenticated %}
       {% if user.is_staff %}
           <a href="{% url 'banco_gestion' %}" class="btn btn-primary btn-lg">Ir a gestión</a>
       {% else %}
           <a href="{% url 'portal_inicio' %}" class="btn btn-primary btn-lg">Ir a mi banco</a>
       {% endif %}
   {% else %}
       <a href="{% url 'login' %}" class="btn btn-primary btn-lg">
           <i class="fa-solid fa-right-to-bracket"></i> Ingresar
       </a>
   {% endif %}
   ```

   Y en `banco/views.py`, la vista `inicio` lleva `@login_not_required` (paso 6.2). Las vistas de login ya vienen marcadas como públicas en Django.

**Qué hace este paso:** `login.html` y `cambiar_clave.html` extienden `base.html`, así heredan menú y estilo. El "Salir" tiene que ser formulario porque `LogoutView` solo acepta POST: un enlace (`<a>`) siempre hace GET y no cerraría la sesión.

**Cómo comprobarlo:** abrir `/` sin sesión: debe verse la bienvenida y el botón "Ingresar", **sin** el formulario. Al hacer clic, aparece el formulario de DNI. Después de ingresar, "Salir" debe llevar a la pantalla de login.

### 15.11 Admin: desbloquear y forzar cambio de clave

**Trabajamos en:** `accesos/admin.py`. Reemplazarlo completo por:

```python
from django.contrib import admin

from .models import PerfilSeguridad


@admin.action(description='Desbloquear y reiniciar intentos')
def desbloquear(modeladmin, request, queryset):
    queryset.update(bloqueado=False, intentos_fallidos=0)


@admin.action(description='Forzar cambio de clave en el próximo ingreso')
def forzar_cambio(modeladmin, request, queryset):
    queryset.update(fecha_cambio_clave=None)


@admin.register(PerfilSeguridad)
class PerfilSeguridadAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'bloqueado', 'intentos_fallidos', 'fecha_cambio_clave')
    list_filter = ('bloqueado',)
    actions = [desbloquear, forzar_cambio]

    def has_add_permission(self, request):
        return False  # los perfiles los crea el sistema

    def has_delete_permission(self, request, obj=None):
        return False  # borrados lógicos: no se eliminan perfiles de seguridad
```

**Qué hace este código:** las acciones usan `queryset.update()`, que modifica todos los perfiles seleccionados en una sola consulta. No se pueden crear ni borrar perfiles desde el admin: los crea el sistema y no se eliminan.

**Qué hay que notar:** cambiar la clave desde el admin de Django no reinicia el vencimiento. Por eso conviene usar "Forzar cambio" después de asignar una clave temporal.

### 15.12 Migrar, crear datos y probar

**Trabajamos en:** la carpeta que contiene `manage.py`.

1. Generar y aplicar migraciones:

   ```bash
   ..\.venv\Scripts\python.exe manage.py makemigrations accesos titulares
   ..\.venv\Scripts\python.exe manage.py migrate
   ```

   > **Nota:** en el proyecto de referencia, el campo `user` es la migración `0006_personafisica_user` y el campo unificado `cuit_cuil` es `0007`. Si armás el proyecto desde cero, `makemigrations` incluye todo en `0001_initial` y no hace falta el paso 13.2.

2. Crear un superusuario para el admin:

   ```bash
   ..\.venv\Scripts\python.exe manage.py createsuperuser
   ```

   La clave tiene que tener al menos 12 caracteres. El `username` puede ser cualquier nombre.

3. Asignar una clave a una persona de prueba (en `manage.py shell`):

   ```python
   from django.contrib.auth import get_user_model

   usuario = get_user_model().objects.get(username='30123456')
   usuario.set_password('Clave-Segura-Ejemplo-2026')
   usuario.save()
   ```

   Como `fecha_cambio_clave` sigue vacía, el primer ingreso obliga a cambiarla.

4. Levantar el servidor con `..\.venv\Scripts\python.exe manage.py runserver`.

5. Checklist de pruebas manuales (cada casilla es una regla):

   - [ ] `/` sin sesión muestra la bienvenida y el botón "Ingresar", sin formulario.
   - [ ] `/acceso/login/` muestra el campo "DNI".
   - [ ] Entrar a `/titulares/` sin sesión redirige al login.
   - [ ] Clave incorrecta 3 veces: en el tercer intento aparece el mensaje de bloqueo.
   - [ ] Con la clave correcta y el DNI bloqueado, no se entra.
   - [ ] En el admin, la acción "Desbloquear" permite volver a ingresar.
   - [ ] El primer ingreso lleva a `/acceso/clave/cambiar/`.
   - [ ] Cambiar la clave a una débil (por ejemplo `12345678`) muestra error.
   - [ ] Después de cambiarla, se llega al inicio y se puede navegar.
   - [ ] Poner `fecha_cambio_clave` hace 100 días (desde la consola) y comprobar que se pide cambiarla.
   - [ ] Suspender un titular desde BANCO impide su ingreso. Reactivarlo lo permite.
   - [ ] El botón "Salir" cierra la sesión.

   > **Nota:** si aparece un bucle de redirecciones, revisar que `cambiar_clave` y `logout` estén en `_rutas_libres()`, y que `LOGIN_URL` sea `'login'`.

   Para probar el vencimiento sin esperar 90 días, desde la consola:

   ```python
   from datetime import timedelta
   from django.utils import timezone
   from accesos.models import PerfilSeguridad
   PerfilSeguridad.objects.filter(usuario__username='30123456').update(
       fecha_cambio_clave=timezone.now() - timedelta(days=100))
   ```

### 15.13 Pruebas automáticas del acceso

**Trabajamos en:** `accesos/tests/__init__.py` (vacío) y `accesos/tests/test_acceso.py`.

```python
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from titulares.forms import PersonaFisicaForm
from titulares.models import PersonaFisica

from ..admin import desbloquear
from ..models import PerfilSeguridad

CLAVE = 'Clave-de-prueba-2026'


def crear_usuario(username='30123456', clave=CLAVE, vigente=True):
    usuario = get_user_model().objects.create_user(username=username, password=clave)
    perfil = usuario.perfil_seguridad
    if vigente:
        perfil.fecha_cambio_clave = timezone.now()
        perfil.save(update_fields=['fecha_cambio_clave'])
    return usuario


def ingresar(client, dni, clave):
    return client.post(reverse('login'), {'username': dni, 'password': clave})


class LoginTests(TestCase):
    def test_portada_es_publica_y_no_muestra_el_formulario(self):
        resp = self.client.get(reverse('banco_inicio'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, reverse('login'))  # botón Ingresar
        self.assertNotContains(resp, 'Ingreso a BANCO')  # el formulario no aparece en la portada

    def test_pantalla_protegida_sin_sesion_redirige_al_login(self):
        resp = self.client.get(reverse('titulares_inicio'))
        self.assertRedirects(resp, reverse('login') + '?next=/titulares/')

    def test_login_pide_dni(self):
        resp = self.client.get(reverse('login'))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, 'DNI')

    def test_ingreso_correcto_muestra_inicio(self):
        crear_usuario()
        resp = ingresar(self.client, '30123456', CLAVE)
        self.assertRedirects(resp, reverse('banco_inicio'))

    def test_logout_solo_acepta_post(self):
        crear_usuario()
        ingresar(self.client, '30123456', CLAVE)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.client.post(reverse('logout'))
        self.assertNotIn('_auth_user_id', self.client.session)


class BloqueoTests(TestCase):
    def test_bloquea_al_tercer_fallo_aunque_la_clave_sea_correcta(self):
        crear_usuario()
        for _ in range(3):
            ingresar(self.client, '30123456', 'clave-mal')
        perfil = PerfilSeguridad.objects.get(usuario__username='30123456')
        self.assertTrue(perfil.bloqueado)

        ingresar(self.client, '30123456', CLAVE)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_clave_correcta_reinicia_los_intentos(self):
        crear_usuario()
        ingresar(self.client, '30123456', 'clave-mal')
        ingresar(self.client, '30123456', 'clave-mal')
        ingresar(self.client, '30123456', CLAVE)
        perfil = PerfilSeguridad.objects.get(usuario__username='30123456')
        self.assertEqual(perfil.intentos_fallidos, 0)
        self.assertFalse(perfil.bloqueado)

    def test_admin_desbloquea_y_el_usuario_puede_ingresar(self):
        crear_usuario()
        for _ in range(3):
            ingresar(self.client, '30123456', 'clave-mal')
        desbloquear(None, None, PerfilSeguridad.objects.all())
        resp = ingresar(self.client, '30123456', CLAVE)
        self.assertRedirects(resp, reverse('banco_inicio'))


class ClaveVencidaTests(TestCase):
    def test_clave_inicial_obliga_a_cambiarla(self):
        crear_usuario(vigente=False)
        ingresar(self.client, '30123456', CLAVE)
        resp = self.client.get(reverse('banco_inicio'))
        self.assertRedirects(resp, reverse('cambiar_clave'))

    def test_clave_vencida_por_fecha(self):
        usuario = crear_usuario()
        perfil = usuario.perfil_seguridad
        perfil.fecha_cambio_clave = timezone.now() - timedelta(days=91)
        self.assertTrue(perfil.clave_vencida())

    def test_clave_vigente_no_redirige(self):
        crear_usuario()
        ingresar(self.client, '30123456', CLAVE)
        resp = self.client.get(reverse('banco_inicio'))
        self.assertEqual(resp.status_code, 200)

    def test_cambiar_clave_actualiza_la_fecha(self):
        usuario = crear_usuario(vigente=False)
        self.client.force_login(usuario)
        self.client.post(reverse('cambiar_clave'), {
            'old_password': CLAVE,
            'new_password1': 'Otra-clave-segura-2026',
            'new_password2': 'Otra-clave-segura-2026',
        })
        usuario.perfil_seguridad.refresh_from_db()
        self.assertIsNotNone(usuario.perfil_seguridad.fecha_cambio_clave)


class AccesoPersonaTests(TestCase):
    DATOS = {'nombre': 'Ana', 'apellido': 'Pérez', 'dni': '31123456',
             'cuit_cuil': '27311234566', 'edad': 30, 'email': '', 'telefono': ''}

    def test_crear_persona_crea_usuario_con_su_dni_sin_clave(self):
        form = PersonaFisicaForm(self.DATOS)
        self.assertTrue(form.is_valid(), form.errors)
        persona = form.save()
        self.assertEqual(persona.user.username, '31123456')
        self.assertFalse(persona.user.has_usable_password())

    def test_dni_con_usuario_existente_no_se_guarda(self):
        crear_usuario(username='31123456')
        form = PersonaFisicaForm(self.DATOS)
        self.assertFalse(form.is_valid())
        self.assertIn('dni', form.errors)

    def test_suspender_titular_bloquea_el_ingreso(self):
        persona = PersonaFisica.objects.create(
            nombre='Ana', apellido='Pérez', dni='31123456', cuit_cuil='27311234566', edad=30)
        persona.user = crear_usuario(username='31123456')
        persona.save(update_fields=['user'])

        ingresar(self.client, '31123456', CLAVE)
        self.assertIn('_auth_user_id', self.client.session)
        self.client.post(reverse('logout'))

        persona.suspender()
        resp = ingresar(self.client, '31123456', CLAVE)
        self.assertNotIn('_auth_user_id', self.client.session)
        self.assertContains(resp, 'no está habilitada')

    def test_reactivar_titular_restaura_el_ingreso(self):
        persona = PersonaFisica.objects.create(
            nombre='Ana', apellido='Pérez', dni='31123456', cuit_cuil='27311234566', edad=30)
        persona.user = crear_usuario(username='31123456')
        persona.save(update_fields=['user'])
        persona.suspender()
        persona.reactivar()
        resp = ingresar(self.client, '31123456', CLAVE)
        self.assertRedirects(resp, reverse('banco_inicio'))


class AdminAccesosTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            username='admin_test', password=CLAVE, email='')
        perfil_admin = self.admin.perfil_seguridad
        perfil_admin.fecha_cambio_clave = timezone.now()  # clave vigente: no redirige a cambiarla
        perfil_admin.save(update_fields=['fecha_cambio_clave'])
        self.client.force_login(self.admin)
        self.perfil = crear_usuario(username='30123456').perfil_seguridad

    def test_listado_de_perfiles_responde(self):
        resp = self.client.get(reverse('admin:accesos_perfilseguridad_changelist'))
        self.assertEqual(resp.status_code, 200)

    def test_no_permite_borrar_perfiles(self):
        resp = self.client.get(reverse('admin:accesos_perfilseguridad_delete', args=[self.perfil.pk]))
        self.assertEqual(resp.status_code, 403)

    def test_accion_forzar_cambio_de_clave(self):
        self.client.post(reverse('admin:accesos_perfilseguridad_changelist'), {
            'action': 'forzar_cambio',
            '_selected_action': [self.perfil.pk],
        })
        self.perfil.refresh_from_db()
        self.assertIsNone(self.perfil.fecha_cambio_clave)
```

Estas pruebas forman parte de las **124 pruebas** del proyecto. Ejecutarlas con `..\.venv\Scripts\python.exe manage.py test`.

---

## PASO 16: App `portal` (área del titular)

**Objetivo:** que cada persona física vea sus cuentas, sus movimientos y cambie su propio domicilio. No accede a las pantallas de gestión.

**Trabajamos en:** `portal/` (app nueva) y `templates/portal/`.

1. Crear la app: `..\.venv\Scripts\python.exe manage.py startapp portal`. Ya quedó registrada en `INSTALLED_APPS` en el paso 15.3.

2. `portal/apps.py` (lo genera `startapp`; agregar `verbose_name`):

   ```python
   from django.apps import AppConfig


   class PortalConfig(AppConfig):
       default_auto_field = "django.db.models.BigAutoField"
       name = "portal"
       verbose_name = "Portal del titular"
   ```

3. `portal/views.py`:

   ```python
   """Área del titular: ver saldos y movimientos, y cambiar su propio domicilio.

   El titular solo ve sus cuentas (las que figuran a su nombre) y solo edita su domicilio.
   No tiene acceso a las pantallas de administración (`solo_staff`).
   """
   from django.contrib import messages
   from django.core.exceptions import PermissionDenied
   from django.shortcuts import get_object_or_404, redirect, render
   from django.urls import reverse

   from cuentas.models import Cuenta
   from titulares.forms import DomicilioForm
   from titulares.models import Domicilio, PersonaFisica


   def _titular_logueado(request):
       """La persona física vinculada al usuario que ingresó. Sin vínculo no hay área de titular."""
       try:
           return request.user.persona
       except PersonaFisica.DoesNotExist:
           raise PermissionDenied


   def _tipo_nombre(cuenta):
       if hasattr(cuenta, 'cuentaahorro'):
           return 'Caja de ahorro'
       if hasattr(cuenta, 'cuentacorriente'):
           return 'Cuenta corriente'
       return 'Cuenta'


   def _cuentas_base(persona):
       return (Cuenta.objects
               .select_related('cuentaahorro', 'cuentacorriente')
               .filter(titularidades__titular_id=persona.pk)
               .distinct()
               .order_by('numero'))


   def inicio(request):
       persona = _titular_logueado(request)
       cuentas = list(_cuentas_base(persona))
       for cuenta in cuentas:
           cuenta.tipo_nombre = _tipo_nombre(cuenta)
       domicilio = Domicilio.objects.select_related('localidad').filter(titular_id=persona.pk).first()
       return render(request, 'portal/inicio.html', {
           'persona': persona,
           'domicilio': domicilio,
           'cuentas': cuentas,
       })


   def domicilio(request):
       persona = _titular_logueado(request)
       instancia = Domicilio.objects.filter(titular_id=persona.pk).first()
       if request.method == 'POST':
           form = DomicilioForm(request.POST, instance=instancia)
           if form.is_valid():
               dom = form.save(commit=False)
               dom.titular_id = persona.pk
               dom.save()
               messages.success(request, 'Tu domicilio se guardó correctamente.')
               return redirect('portal_inicio')
       else:
           form = DomicilioForm(instance=instancia)
       return render(request, 'titulares/domicilio.html', {
           'titulo': 'Mi domicilio',
           'form': form,
           'cancelar_url': reverse('portal_inicio'),
       })


   def cuenta(request, pk):
       persona = _titular_logueado(request)
       # Solo cuentas donde la persona figura como titular; cualquier otra responde 404.
       cuenta_titular = get_object_or_404(_cuentas_base(persona), pk=pk)
       cuenta_titular.tipo_nombre = _tipo_nombre(cuenta_titular)
       return render(request, 'portal/cuenta.html', {
           'cuenta': cuenta_titular,
           'movimientos': cuenta_titular.movimientos.all()[:100],
       })
   ```

4. `portal/urls.py`:

   ```python
   from django.urls import path

   from . import views


   urlpatterns = [
       path('', views.inicio, name='portal_inicio'),
       path('domicilio/', views.domicilio, name='portal_domicilio'),
       path('cuentas/<int:pk>/', views.cuenta, name='portal_cuenta'),
   ]
   ```

5. `templates/portal/inicio.html`:

   ```html
   {% extends 'base.html' %}

   {% block titulo_pagina %}Mi banco{% endblock %}

   {% block contenido %}
       <h1 class="h3 mb-4"><i class="fa-solid fa-user"></i> Hola, {{ persona.nombre }} {{ persona.apellido }}</h1>

       <div class="card shadow-sm mb-4">
           <div class="card-body d-flex flex-wrap justify-content-between align-items-center gap-3">
               <div>
                   <h2 class="h6 text-muted mb-1">Mi domicilio</h2>
                   {% if domicilio %}
                       <div>{{ domicilio }}</div>
                   {% else %}
                       <div class="text-muted">Todavía no cargaste tu domicilio.</div>
                   {% endif %}
               </div>
               <a href="{% url 'portal_domicilio' %}" class="btn btn-outline-primary btn-sm">
                   <i class="fa-solid fa-pen"></i> {% if domicilio %}Cambiar domicilio{% else %}Cargar domicilio{% endif %}
               </a>
           </div>
       </div>

       <h2 class="h5 mb-3">Mis cuentas</h2>
       {% if cuentas %}
           <div class="table-responsive">
               <table class="table table-hover bg-white align-middle">
                   <thead>
                       <tr><th>Número</th><th>Tipo</th><th class="text-end">Saldo</th><th>Estado</th><th></th></tr>
                   </thead>
                   <tbody>
                       {% for cuenta in cuentas %}
                           <tr>
                               <td>{{ cuenta.numero }}</td>
                               <td>{{ cuenta.tipo_nombre }}</td>
                               <td class="text-end">${{ cuenta.saldo }}</td>
                               <td>{{ cuenta.estado }}</td>
                               <td class="text-end">
                                   <a href="{% url 'portal_cuenta' cuenta.pk %}" class="btn btn-outline-secondary btn-sm">Ver movimientos</a>
                               </td>
                           </tr>
                       {% endfor %}
                   </tbody>
               </table>
           </div>
       {% else %}
           <div class="alert alert-info">No tenés cuentas asociadas.</div>
       {% endif %}
   {% endblock %}
   ```

6. `templates/portal/cuenta.html`:

   ```html
   {% extends 'base.html' %}

   {% block titulo_pagina %}Cuenta {{ cuenta.numero }}{% endblock %}

   {% block contenido %}
       <h1 class="h3 mb-3"><i class="fa-solid fa-wallet"></i> {{ cuenta.tipo_nombre }} {{ cuenta.numero }}</h1>

       <div class="card shadow-sm mb-4">
           <div class="card-body">
               <p class="mb-1"><strong>Saldo actual:</strong> ${{ cuenta.saldo }}</p>
               <p class="mb-0"><strong>Estado:</strong> {{ cuenta.estado }}</p>
           </div>
       </div>

       <h2 class="h5 mb-3">Movimientos</h2>
       {% if movimientos %}
           <div class="table-responsive">
               <table class="table table-striped bg-white align-middle">
                   <thead>
                       <tr><th>Fecha</th><th>Descripción</th><th>Tipo</th><th class="text-end">Monto</th><th class="text-end">Saldo</th></tr>
                   </thead>
                   <tbody>
                       {% for mov in movimientos %}
                           <tr>
                               <td>{{ mov.fecha|date:"d/m/Y H:i" }}</td>
                               <td>{{ mov.descripcion|default:"—" }}</td>
                               <td>{{ mov.get_tipo_display }}</td>
                               <td class="text-end">{% if mov.tipo == 'extraccion' %}-{% else %}+{% endif %}${{ mov.monto }}</td>
                               <td class="text-end">${{ mov.saldo_posterior }}</td>
                           </tr>
                       {% endfor %}
                   </tbody>
               </table>
           </div>
       {% else %}
           <div class="alert alert-info">Todavía no hay movimientos en esta cuenta.</div>
       {% endif %}

       <a href="{% url 'portal_inicio' %}" class="btn btn-outline-secondary mt-3">
           <i class="fa-solid fa-arrow-left"></i> Volver a mi banco
       </a>
   {% endblock %}
   ```

**Qué hace este paso:** `_titular_logueado` toma la persona vinculada al usuario (`request.user.persona`, del paso 15.5). Si el usuario no tiene persona, responde 403. `_cuentas_base` filtra por titularidad, así un titular nunca ve la cuenta de otro: si pide una cuenta ajena, `get_object_or_404` responde 404.

**Cómo comprobarlo:** ingresar con un titular de prueba: debe ver sus cuentas en `/mi-banco/`. Pedir `/mi-banco/cuentas/<pk>/` de una cuenta que no es suya: 404.

---

## PASO 17: Datos de prueba y comando `crear_datos_prueba`

**Objetivo:** tener un administrador, un titular ficticio y su caja de ahorro para probar todo sin cargar nada a mano.

> Este paso reemplaza la versión parcial del paso 10.3.

**Trabajamos en:** `cuentas/datos_prueba.py` y `cuentas/management/commands/crear_datos_prueba.py`.

1. `cuentas/datos_prueba.py`:

   ```python
   """Datos ficticios para probar BANCO: un titular de prueba con su caja de ahorro.

   Los crea el comando `manage.py crear_datos_prueba`. Son datos inventados: no corresponden
   a ninguna persona real. El DNI y la clave provisoria son solo para la clase.
   """
   from decimal import Decimal

   from django.contrib.auth import get_user_model

   from accesos.models import PerfilSeguridad
   from titulares.models import PersonaFisica
   from titulares.validadores import digito_verificador

   from .models import CuentaAhorro, Movimiento, Titularidad

   DNI_TITULAR_PRUEBA = '30555123'
   CLAVE_PROVISORIA = 'Provisoria-2026'   # el titular debe cambiarla en su primer ingreso
   CLAVE_ADMIN = 'admin'

   # Movimientos que carga el botón "Cargar movimientos de ejemplo" del panel de prueba.
   MOVIMIENTOS_EJEMPLO = [
       (Movimiento.DEPOSITO, Decimal('150000'), 'Acreditación de sueldo'),
       (Movimiento.EXTRACCION, Decimal('25000'), 'Extracción por cajero automático'),
       (Movimiento.DEPOSITO, Decimal('8000'), 'Transferencia recibida'),
       (Movimiento.EXTRACCION, Decimal('12000'), 'Pago de servicios'),
   ]


   def cuil_para(dni):
       """CUIL con dígito verificador válido para un DNI de 8 dígitos (prefijo de persona física)."""
       for prefijo in ('27', '20', '23'):
           base = prefijo + dni.zfill(8)
           verificador = digito_verificador(base)
           if verificador < 10:
               return base + str(verificador)
       raise ValueError('No se pudo calcular un CUIL válido para ese DNI.')


   def obtener_cuenta_prueba():
       return (CuentaAhorro.objects
               .filter(titularidades__titular__personafisica__dni=DNI_TITULAR_PRUEBA)
               .first())


   def crear_datos_prueba():
       """Crea (si faltan) el administrador, el titular ficticio y su caja de ahorro.

       Es idempotente: ejecutarlo dos veces no duplica nada.
       """
       Usuario = get_user_model()

       admin, creado = Usuario.objects.get_or_create(
           username='admin', defaults={'is_staff': True, 'is_superuser': True})
       if creado:
           admin.set_password(CLAVE_ADMIN)
           admin.save()
       # Un admin creado antes de existir accesos puede no tener perfil: se crea si falta.
       perfil_admin, _ = PerfilSeguridad.objects.get_or_create(usuario=admin)
       if perfil_admin.fecha_cambio_clave is None:
           perfil_admin.fecha_cambio_clave = admin.date_joined  # clave vigente: no se fuerza el cambio
           perfil_admin.save(update_fields=['fecha_cambio_clave'])

       persona = PersonaFisica.objects.filter(dni=DNI_TITULAR_PRUEBA).first()
       if persona is None:
           persona = PersonaFisica.objects.create(
               nombre='Lucía', apellido='Prueba', dni=DNI_TITULAR_PRUEBA,
               cuit_cuil=cuil_para(DNI_TITULAR_PRUEBA), edad=35,
               email='titular.prueba@ejemplo.com')

       if persona.user is None:
           usuario = Usuario.objects.create_user(username=DNI_TITULAR_PRUEBA)
           usuario.set_password(CLAVE_PROVISORIA)
           usuario.save()
           persona.user = usuario   # el perfil queda sin fecha de cambio: debe cambiar la clave al ingresar
           persona.save(update_fields=['user'])

       cuenta = obtener_cuenta_prueba()
       if cuenta is None:
           cuenta = CuentaAhorro.objects.create(tasa_interes_anual=Decimal('1.50'))
           Titularidad.objects.create(cuenta=cuenta, titular=persona, es_principal=True)

       return persona, cuenta
   ```

2. `cuentas/management/commands/crear_datos_prueba.py` (crear también `__init__.py` vacíos en `management/` y `management/commands/`):

   ```python
   from django.core.management.base import BaseCommand

   from cuentas.datos_prueba import CLAVE_PROVISORIA, DNI_TITULAR_PRUEBA, crear_datos_prueba


   class Command(BaseCommand):
       help = 'Crea el administrador (admin/admin), un titular ficticio y su caja de ahorro de prueba.'

       def handle(self, *args, **options):
           persona, cuenta = crear_datos_prueba()
           self.stdout.write(self.style.SUCCESS('Datos de prueba listos.'))
           self.stdout.write(f'Administrador: admin / admin')
           self.stdout.write(f'Titular de prueba: DNI {DNI_TITULAR_PRUEBA} (clave provisoria {CLAVE_PROVISORIA})')
           self.stdout.write(f'Caja de ahorro: {cuenta.numero}')
   ```

**Qué hace este paso:** `crear_datos_prueba()` es idempotente: cada bloque pregunta si el dato existe antes de crearlo, así ejecutarlo dos veces no duplica nada. El titular de prueba recibe una clave provisoria sin fecha de cambio, así que al ingresar debe cambiarla: es el mismo flujo que vive un titular real. `cuil_para()` calcula un CUIL con dígito verificador válido para el DNI, usando `digito_verificador` de `validadores.py`.

**Cómo comprobarlo:** `..\.venv\Scripts\python.exe manage.py crear_datos_prueba`. Debe mostrar los datos de acceso. Ejecutarlo otra vez no debe crear nada nuevo.

---

## PASO 18: Estáticos y plantillas comunes

**Trabajamos en:** `static/js/main.js` y `templates/crud/confirmar.html`.

1. `static/js/main.js`:

   ```javascript
   // main.js - scripts generales de todo el sitio BANCO UTN-FINTECH
   document.addEventListener('DOMContentLoaded', function () {

     // 1. Marcar en negrita el enlace de la pagina actual en el menu
     var enlaces = document.querySelectorAll('nav a');
     enlaces.forEach(function (a) {
       if (a.pathname === window.location.pathname) {
         a.style.fontWeight = 'bold';
       }
     });

     // 2. Mensaje en consola para comprobar que el archivo cargo
     console.log('main.js cargado correctamente');
   });
   ```

   Se carga desde `base.html` con `{% static 'js/main.js' %}`.

2. `templates/crud/confirmar.html`: pantalla genérica de confirmación para acciones que cambian datos (suspender, reactivar). Recibe por contexto `titulo`, `texto`, `objeto`, `advertencia`, `boton` y `cancelar_url`:

   ```html
   {% extends 'base.html' %}

   {% block titulo_pagina %}{{ titulo }}{% endblock %}

   {% block contenido %}
       <div class="row justify-content-center">
           <div class="col-lg-6">
               <h1 class="h3 mb-3">{{ titulo }}</h1>

               <div class="card shadow-sm">
                   <div class="card-body p-4">
                       <p class="mb-2">{{ texto|default:"¿Confirmás la acción?" }}</p>
                       <p class="fw-bold fs-5">{{ objeto }}</p>

                       {% if advertencia %}
                           <div class="alert alert-warning">
                               <i class="fa-solid fa-triangle-exclamation"></i> {{ advertencia }}
                           </div>
                       {% endif %}

                       <form method="post" class="d-flex gap-2 mt-4">
                           {% csrf_token %}
                           <button type="submit" class="btn btn-danger">
                               <i class="fa-solid fa-user-slash"></i> {{ boton|default:"Confirmar" }}
                           </button>
                           <a href="{{ cancelar_url }}" class="btn btn-outline-secondary">Cancelar</a>
                       </form>
                   </div>
               </div>
           </div>
       </div>
   {% endblock %}
   ```

**Qué hace este paso:** `confirmar.html` hace que una acción que deja inactivo a alguien pida confirmación antes. El formulario es `POST` con `{% csrf_token %}`, así el cambio nunca ocurre por un enlace.

**Cómo comprobarlo:** en `/titulares/<id>/`, el botón de suspender abre esta pantalla. "Cancelar" vuelve sin cambiar nada.

---

## PASO 19: Lista final de verificación

Antes de dar el proyecto por terminado, recorrer esta lista:

- [ ] `manage.py check` sin errores.
- [ ] `manage.py makemigrations --check` dice "No changes detected".
- [ ] `manage.py test` termina con **124 pruebas** y `OK`.
- [ ] `manage.py crear_datos_prueba` crea los datos, y repetirlo no duplica nada.
- [ ] La portada `/` no muestra el formulario; el botón "Ingresar" sí lleva a `/acceso/login/`.
- [ ] El titular de prueba (DNI `30555123`) entra con la clave provisoria, debe cambiarla y después ve su cuenta en `/mi-banco/`.
- [ ] Suspender al titular desde BANCO le impide ingresar. Reactivarlo lo permite.
- [ ] Tres intentos fallidos bloquean el DNI. Desbloquear desde el admin lo restaura.
- [ ] "Salir" cierra la sesión desde cualquier pantalla.
- [ ] Las pantallas de gestión responden 403 a un titular que no es `staff`.

> **Nota:** `python manage.py check --deploy` lista los problemas de configuración para publicar. Antes de publicar, ver el anexo de ciberseguridad.

---

## ANEXO: Consejos de ciberseguridad para proyectos futuros

Esta sección resume prácticas que conviene aplicar en cualquier proyecto con usuarios. Varias ya están en BANCO; otras son para cuando el proyecto salga a internet.

### A.1 Claves

| Práctica | Por qué | Cómo en Django |
|---|---|---|
| Mínimo 12 caracteres | Más largo = más combinaciones | `MinimumLengthValidator` |
| Frases largas (passphrases) | Son fáciles de recordar y difíciles de adivinar | Permitir espacios y símbolos |
| No usar claves comunes | Los atacantes prueban listas de claves filtradas | `CommonPasswordValidator` |
| No usar datos personales | Fechas, nombres, DNI | `UserAttributeSimilarityValidator` |
| No usar solo números | Reduce el espacio de búsqueda | `NumericPasswordValidator` |
| Gestor de contraseñas | Genera y guarda claves únicas por sitio | Recomendar en la cátedra |
| No reutilizar claves | Una filtración afecta a todos los sitios | Política y educación |

**Recomendación para alumnos:** una frase de cuatro o cinco palabras no relacionadas, con un número o símbolo, por ejemplo `tren-cafe-montaña-7-verde`. Es más fácil de recordar que `Xq#8!pL2` y más segura que `Password123`.

### A.2 Almacenamiento de claves

- **Nunca en texto plano**, ni en la base, ni en logs, ni en el código.
- **Hash con sal y algoritmo lento:** Argon2 (recomendado), bcrypt, scrypt o PBKDF2 con muchas iteraciones. Los hashes rápidos como MD5 o SHA-1 no sirven para claves.
- **No usar cifrado reversible** para claves. Si se puede descifrar, se puede robar.
- **Actualizar hashes viejos:** Django los rehashea al ingresar con el hasher nuevo.

### A.3 Ataques contra el ingreso

| Ataque | Defensa aplicada en BANCO | Defensa extra |
|---|---|---|
| Fuerza bruta (probar claves) | Bloqueo a 3 intentos | Retardo progresivo, CAPTCHA |
| Password spraying (una clave común en muchos usuarios) | Bloqueo por usuario | Límite por IP, monitoreo |
| Enumeración de usuarios | Mensaje genérico | Tiempo de respuesta parejo |
| Credential stuffing (claves filtradas de otro sitio) | Hash fuerte | Revisar claves contra listas filtradas (HaveIBeenPwned) |

**Costo del bloqueo:** un atacante puede bloquear cuentas ajenas a propósito (denegación de servicio). Por eso el desbloqueo lo hace el administrador, y en proyectos grandes se usa un bloqueo temporal (por ejemplo, 15 minutos) en lugar de uno permanente.

### A.4 Vencimiento periódico de la clave

BANCO obliga a cambiarla cada 90 días. Conviene saber que **NIST SP 800-63B**, la guía de referencia de Estados Unidos, recomienda *no* forzar cambios periódicos salvo que haya indicios de compromiso. Los cambios forzados suelen producir claves predecibles (`Clave1`, `Clave2`, `Clave3`).

| Situación | Recomendación |
|---|---|
| Sistema académico o regulado que exige rotación | Usar vencimiento (como en BANCO) y combinarlo con MFA |
| Proyecto general | Cambiar solo si hay sospecha de filtración, y revisar la clave contra listas filtradas |
| Cuenta de administrador | Rotar más seguido y exigir MFA |

### A.5 Autenticación de dos factores (MFA)

- Combinar algo que se sabe (clave) con algo que se tiene (celular, app TOTP).
- Django tiene paquetes como `django-otp`. Para la cátedra, es un buen ejercicio extra.
- Los códigos de respaldo se guardan con hash, igual que las claves.

### A.6 Sesiones

```python
SESSION_COOKIE_HTTPONLY = True         # el JavaScript no puede leer la cookie (por defecto en Django)
SESSION_COOKIE_SECURE = True           # la cookie solo viaja por HTTPS
SESSION_COOKIE_SAMESITE = 'Lax'        # evita envíos desde otros sitios
SESSION_COOKIE_AGE = 60 * 30           # 30 minutos de vida máxima
SESSION_SAVE_EVERY_REQUEST = True      # renueva la vida con cada pedido: cierra por inactividad
```

- Cerrar sesión debe invalidar la sesión en el servidor (`LogoutView` lo hace).
- Al cambiar la clave, cerrar las otras sesiones abiertas. Django lo hace al usar `PasswordChangeView`, salvo la sesión actual.

### A.7 Transporte y cabeceras

Para producción, en `settings.py` (con variables de entorno, nunca escritas en el código):

```python
DEBUG = False
ALLOWED_HOSTS = ['tu-dominio.com']
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True                 # redirige HTTP a HTTPS
SECURE_HSTS_SECONDS = 31536000             # el navegador recuerda usar HTTPS por un año
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'                   # evita que otro sitio muestre BANCO en un iframe
```

### A.8 Secretos y configuración

- **`SECRET_KEY` nunca en el código.** Usar variables de entorno: `SECRET_KEY = os.environ['DJANGO_SECRET_KEY']`.
- **Nada de contraseñas, tokens ni `.env` en Git.** Agregarlos a `.gitignore`.
- **Si un secreto se publicó, cambiarlo.** Borrarlo del historial no alcanza: ya fue copiado.
- **`DEBUG = True` solo en desarrollo.** En producción muestra rutas y datos internos.
- Ejecutar `python manage.py check --deploy` antes de publicar. Lista los problemas de configuración.

### A.9 Código

- **ORM en lugar de SQL armado a mano:** evita la inyección SQL. Si hay SQL crudo, usar parámetros.
- **Escapar la salida:** los templates de Django escapan por defecto (protección contra XSS). No usar `|safe` con datos del usuario.
- **CSRF:** todo formulario que cambie datos lleva `{% csrf_token %}`. Las acciones de cambio solo por POST (`@require_POST`, como en BANCO).
- **Validar en el servidor:** lo que valida el JavaScript se puede saltear. Las reglas de CUIT y CUIL viven en `validadores.py`, no en el navegador.
- **Autorización:** no alcanza con estar logueado. Verificar que el usuario puede ver o cambiar **ese** registro (un titular no debe ver la cuenta de otro).
- **Mínimo privilegio:** los usuarios comunes no son `staff`. Los permisos del admin se dan solo a quien los necesita.

### A.10 Operación

- **Registro de eventos:** guardar intentos fallidos, bloqueos, cambios de clave y accesos al admin. Sin registros no se detecta un ataque.
- **Dependencias al día:** `pip list --outdated` y revisar avisos de seguridad de Django.
- **Copias de seguridad probadas:** una copia que nunca se restauró no sirve.
- **Actualizaciones de seguridad de Django:** suscribirse a los avisos oficiales y aplicarlas rápido.
- **Plan de respuesta:** qué hacer si se filtra una base. Quién cambia qué, y cómo se avisa a los usuarios.

### A.11 Checklist para cada proyecto nuevo

- [ ] Claves con hash Argon2 y validadores activos.
- [ ] Bloqueo tras varios intentos fallidos, con desbloqueo del administrador.
- [ ] Política de vencimiento decidida y justificada (ver A.4).
- [ ] Clave inicial que obliga a cambiarla.
- [ ] Login requerido en todo el sitio, con excepciones explícitas.
- [ ] Cookies seguras y sesión con vencimiento por inactividad.
- [ ] HTTPS, HSTS y `DEBUG = False` en producción.
- [ ] `SECRET_KEY` y credenciales fuera del código.
- [ ] Acciones que cambian datos solo por POST con CSRF.
- [ ] Autorización por registro, no solo por login.
- [ ] Registro de eventos de seguridad.
- [ ] `python manage.py check --deploy` sin advertencias.
- [ ] Dependencias actualizadas.

---

## Qué sigue

- Probar la lista del paso 19 y anotar cualquier diferencia con lo que describe la guía.
- Como ejercicio para alumnos: agregar MFA con TOTP, o revisar la clave contra listas de claves filtradas.
