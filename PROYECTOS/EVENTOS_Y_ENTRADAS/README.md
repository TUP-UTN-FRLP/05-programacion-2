# Eventitos - Venta de entradas para eventos

Desarrollado por **Los Reales**.

Proyecto de Programación 2 (UTN FRLP).

Sistema web hecho en Django para ver los próximos eventos, consultar su información y comprar entradas.

## Integrantes y roles

| Integrante | Rol |
|---|---|
| PINTO, Tomás | Marketing y contenido multimedia |
| KRMPOTIC, Matías | Backend |
| SENESSI, Lucas | Frontend |

## Cómo se usa

No hace falta iniciar sesión para ver los eventos ni para comprar.

1. **Ver los próximos eventos:** entrar a la página de inicio.
2. **Consultar un evento:** abrirlo para ver su información (descripción, categoría, lugar, hora e imagen).
3. **Comprar una entrada:** tocar **Comprar entrada** y completar los datos del asistente.
4. **Confirmación:** se muestra un resumen con el evento, el lugar, los datos del asistente y el número de ticket.

> La compra es una simulación: no se piden datos de tarjeta ni se hacen pagos reales.

## Apps del proyecto

| App | Qué maneja |
|---|---|
| `asistentes` | Los datos de las personas que asisten |
| `eventos` | Los eventos y su información |
| `tickets` | Las entradas y la lógica de compra |

La configuración del proyecto está en `evento/`, las plantillas en `templates/`, los archivos CSS, JavaScript e imágenes del sitio en `static/` y las fotos de los eventos en `media/`.

## Requisitos

- Git
- Python 3.14
- Dependencias de `requirements.txt`
- Base de datos SQLite (incluida en Python)

## Cómo ejecutarlo

Clonar el repositorio y entrar a la carpeta del proyecto (la que contiene `manage.py`):

```powershell
git clone URL-DEL-REPO
cd CARPETA-DEL-PROYECTO
```

Crear y activar el entorno virtual:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

En Linux o macOS, activarlo con `source .venv/bin/activate`.

Instalar las dependencias, aplicar las migraciones y levantar el servidor:

```powershell
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Abrir http://127.0.0.1:8000/ en el navegador.

Si PowerShell no deja activar el entorno ("running scripts is disabled"), ejecutar antes:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Acceso de administrador

Entrar a http://127.0.0.1:8000/admin/ con:

| Usuario | Contraseña |
|---|---|
| `admin` | `admin` |

Si el usuario no existe (por ejemplo, con una base de datos nueva), crearlo con:

```powershell
python manage.py createsuperuser
```

Ingresar `admin` como usuario y contraseña. Django va a advertir que la contraseña es débil: responder `y` para crearlo igual.

> Estas credenciales son solo para desarrollo y pruebas. No usarlas en un sitio publicado.

## Tests

```powershell
python manage.py test
```
