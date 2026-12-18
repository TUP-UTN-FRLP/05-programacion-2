# Guía: Templates y renderizado en Django

Proyecto: **BANCO**

En esta guía vamos a crear las plantillas (templates) de las vistas principales del proyecto. Todas comparten el mismo esqueleto (header, nav, main y footer) y solo cambia el contenido del main. Así no repetimos HTML en cada página.

> Todo se hace dentro de la carpeta que contiene `manage.py`. En este proyecto es `banco\banco`.

---

## Qué vamos a hacer

1. Configurar Django para que encuentre la carpeta `templates`.
2. Crear la estructura de carpetas y archivos.
3. Crear el template base (`base.html`).
4. Crear los templates de cada app, que heredan de la base.
5. Renderizar los templates desde las vistas.
6. Conectar las URLs.
7. Probar en el navegador.

---

## Conceptos clave

- **Template:** archivo HTML con partes dinámicas escritas con `{{ variable }}` y `{% etiqueta %}`.
- **`{% extends %}`:** indica que la página hereda de otra plantilla.
- **`{% block %}`:** marca un hueco que la plantilla hija puede completar.
- **`render()`:** función que junta la plantilla con los datos (contexto) y devuelve la página.

---

## Paso 1: configurar `settings.py`

Abrir `banco/settings.py` y cambiar `DIRS` dentro de `TEMPLATES`. Así Django sabe que existe una carpeta `templates` en la raíz del proyecto.

```python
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
```

`BASE_DIR` ya está definido en el archivo y apunta a la carpeta que contiene `manage.py`.

---

## Paso 2: crear las carpetas y los archivos

Estructura final:

```
banco/                      ← carpeta que contiene manage.py
├── manage.py
├── banco/
│   ├── settings.py
│   ├── urls.py
│   └── views.py
├── templates/              ← NUEVO: plantillas del proyecto
│   ├── base.html
│   ├── inicio.html
│   ├── cuentas/
│   │   └── inicio.html
│   ├── titulares/
│   │   └── inicio.html
│   └── geografica/
│       └── inicio.html
├── cuentas/
├── titulares/
└── geografica/
```

Desde la carpeta que contiene `manage.py`, en PowerShell:

```powershell
mkdir templates\cuentas, templates\titulares, templates\geografica
New-Item templates\base.html, templates\inicio.html, templates\cuentas\inicio.html, templates\titulares\inicio.html, templates\geografica\inicio.html -ItemType File
```

> Regla: **una carpeta por app** dentro de `templates`. Así, si dos apps tienen un `inicio.html`, no se pisan.

---

## Paso 3: el template base

Archivo `templates/base.html`. Es el esqueleto común. Lo que cambia entre páginas va en `{% block %}`.

```html
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>BANCO - {% block titulo_pagina %}{% endblock %}</title>
    <style>
        body { margin: 0; font-family: Arial, sans-serif; }
        header, nav, main, footer { padding: 1rem; }
        header { background-color: #0d6efd; color: #ffffff; }
        nav { background-color: #0dcaf0; color: #212529; }
        nav a { margin-right: 1rem; color: #212529; }
        main { background-color: #198754; color: #ffffff; min-height: 60vh; }
        footer { background-color: #212529; color: #ffffff; }
    </style>
</head>
<body>
    <header>
        <h3>BANCO</h3>
    </header>

    <nav>
        <a href="{% url 'banco_inicio' %}">Inicio</a>
        <a href="{% url 'cuentas_inicio' %}">Cuentas</a>
        <a href="{% url 'titulares_inicio' %}">Titulares</a>
        <a href="{% url 'geografica_inicio' %}">Geografía</a>
        <a href="{% url 'admin:index' %}">Administración</a>
    </nav>

    <main>
        {% block contenido %}{% endblock %}
    </main>

    <footer>
        <p>BANCO - Clase de templates</p>
    </footer>
</body>
</html>
```

**Qué hay que notar:**

- `{% block titulo_pagina %}` y `{% block contenido %}` son los huecos que completan las plantillas hijas.
- `{% url 'nombre' %}` genera el link a partir del nombre de la ruta. Así, si cambia la URL, el link no se rompe.

---

## Paso 4: los templates hijos

Cada página hereda de `base.html` y completa sus bloques.

**`templates/inicio.html`**

```html
{% extends 'base.html' %}

{% block titulo_pagina %}Inicio{% endblock %}

{% block contenido %}
    <h1>{{ titulo }}</h1>
    <p>Esta página se renderiza desde <b>templates/inicio.html</b>.</p>
{% endblock %}
```

**`templates/cuentas/inicio.html`**

```html
{% extends 'base.html' %}

{% block titulo_pagina %}Cuentas{% endblock %}

{% block contenido %}
    <h1>{{ titulo }}</h1>
    <p>Esta página se renderiza desde <b>templates/cuentas/inicio.html</b>.</p>
{% endblock %}
```

**`templates/titulares/inicio.html`**

```html
{% extends 'base.html' %}

{% block titulo_pagina %}Titulares{% endblock %}

{% block contenido %}
    <h1>{{ titulo }}</h1>
    <p>Esta página se renderiza desde <b>templates/titulares/inicio.html</b>.</p>
{% endblock %}
```

**`templates/geografica/inicio.html`**

```html
{% extends 'base.html' %}

{% block titulo_pagina %}Geografía{% endblock %}

{% block contenido %}
    <h1>{{ titulo }}</h1>
    <p>Esta página se renderiza desde <b>templates/geografica/inicio.html</b>.</p>
{% endblock %}
```

**Qué hay que notar:**

- `{{ titulo }}` no está escrito en el template. El valor llega desde la vista, en el diccionario que se pasa a `render()`.

---

## Paso 5: renderizar desde las vistas

La vista ya no devuelve HTML a mano. Llama a `render()` con la plantilla y los datos.

**`banco/views.py`**

```python
from django.shortcuts import render


def inicio(request):
    return render(request, 'inicio.html', {'titulo': 'Bienvenido a BANCO'})
```

**`cuentas/views.py`**

```python
from django.shortcuts import render


def inicio(request):
    return render(request, 'cuentas/inicio.html', {'titulo': 'Bienvenido a CUENTAS'})
```

**`titulares/views.py`**

```python
from django.shortcuts import render


def inicio(request):
    return render(request, 'titulares/inicio.html', {'titulo': 'Bienvenido a TITULARES'})
```

**`geografica/views.py`**

```python
from django.shortcuts import render


def inicio(request):
    return render(request, 'geografica/inicio.html', {'titulo': 'Bienvenido a GEOGRAFÍA'})
```

**Qué hay que notar:**

- `render(request, 'ruta/plantilla.html', contexto)`: la ruta es relativa a la carpeta `templates`.
- El diccionario `{'titulo': ...}` es el contexto. Cada clave pasa a ser una variable en el template.

---

## Paso 6: conectar las URLs

`cuentas/urls.py` ya está bien y no cambia.

**`titulares/urls.py`**

```python
from django.urls import path
from . import views


urlpatterns = [
    path("", views.inicio, name="titulares_inicio"),
]
```

**`geografica/urls.py`**: igual, pero con `name="geografica_inicio"`.

**`banco/urls.py`**: agregar las dos rutas nuevas.

```python
from django.urls import path, include
from django.contrib import admin
from . import views


urlpatterns = [
    path("admin/", admin.site.urls, name="admin"),
    path("", views.inicio, name="banco_inicio"),
    path("cuentas/", include("cuentas.urls")),
    path("titulares/", include("titulares.urls")),
    path("geografica/", include("geografica.urls")),
]
```

> **Nota:** el `inicio` de `banco/views.py` es la vista de la raíz y reemplaza al `inicio` con HTML (`bienvenida` en el apunte 05, ya renombrada). Se mantiene `name="banco_inicio"`. La ruta `/cuentas/saludo/` del apunte 05 no forma parte de este paso.

**Qué hay que notar:**

- El `name=` de cada ruta es el que usa `{% url %}` en el `base.html`. Si los nombres no coinciden, la página da error.

---

## Paso 7: probar

```powershell
python manage.py runserver
```

Abrir en el navegador:

- `http://127.0.0.1:8000/`
- `http://127.0.0.1:8000/cuentas/`
- `http://127.0.0.1:8000/titulares/`
- `http://127.0.0.1:8000/geografica/`

Las cuatro páginas deben mostrar el mismo header, nav, main y footer. Solo cambia el contenido del main.

Si algo falla, Django muestra el archivo y la línea del error. Revisar primero los nombres de las rutas y las rutas de los templates.

---

## Resumen

| Concepto | Dónde se usa | Para qué |
|---|---|---|
| `DIRS` | `settings.py` | Indicar dónde están los templates |
| `base.html` | `templates/` | Esqueleto común de todas las páginas |
| `{% extends %}` | Templates hijos | Heredar el esqueleto |
| `{% block %}` | Base e hijos | Marcar y completar huecos |
| `{{ variable }}` | Templates | Mostrar datos de la vista |
| `render()` | Views | Juntar plantilla y datos |
| `{% url %}` | `base.html` | Generar links por nombre de ruta |

En la próxima clase vamos a agregar formularios y Bootstrap sobre esta misma base.
