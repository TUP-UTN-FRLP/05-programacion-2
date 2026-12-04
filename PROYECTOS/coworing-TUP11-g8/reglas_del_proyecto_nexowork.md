# Reglas del Proyecto y Contexto Técnico — NexoWork Coworking
**Materia:** Programación 2 (UTN FRLP)  
**Stack Estricto:** Python 3 + Django (Arquitectura Monolítica MVT)  
**Propósito:** Este archivo define las reglas absolutas que debe respetar cualquier asistente de código al leer o modificar este proyecto.

---

## 1. Restricciones Tecnológicas Absolutas
* **Arquitectura Monolítica Pura (MVT):** Todo se procesa y renderiza en el servidor mediante Django.
* **Prohibición de Frontend Moderno:** Queda terminantemente prohibido generar, sugerir o instalar React, Vue, Angular, Next.js, TypeScript, Vite, Webpack, Node.js o archivos `package.json` / `tsconfig.json`.
* **Interfaz de Usuario:** Exclusivamente Django Templates (`.html`), herencia de plantillas (`{% extends 'base.html' %}`), CSS clásico y Bootstrap 5.
* **Sin JavaScript innecesario:** Priorizar siempre flujos nativos de Django (formularios `GET`/`POST`, vistas y redirecciones) antes que scripts en el cliente.

---

## 2. Estructura Modular del Proyecto
* **Carpeta de configuración:** `core_coworking/` (`settings.py`, `urls.py`, `wsgi.py`, `asgi.py`).
* **Apps independientes:**
  * `base/`: Portada pública institucional, configuración de la empresa (`ConfiguracionEmpresa`) y comandos de carga (`cargar_demo`).
  * `usuarios/`: Modelo de usuario personalizado (`CustomUser`), autenticación, registro, gestión jerárquica y decoradores de permisos (`decorators.py`).
  * `espacios/`: Catálogo físico de salas, oficinas y puestos (`EspacioTrabajo`).
  * `peticiones/`: Reservas de espacios, dictámenes administrativos, consultas y Espacio de trabajo (`Peticion`).
* **Convención interna por app:** Mantener responsabilidades separadas en `models.py`, `forms.py`, `views.py`, `urls.py`, `admin.py` y `validadores.py`.
* **Panel nativo de Django:** Se mantiene desplazado en `/django-admin/` para no colisionar con la interfaz administrativa propia del negocio.

---

## 3. Reglas de Modelado, Base de Datos y Validación (Backend-First)
Toda regla de seguridad e integridad de datos se valida en el servidor:
* **Custom User:** `AUTH_USER_MODEL = 'usuarios.CustomUser'` (hereda de `AbstractUser`).
* **Integridad Referencial:** Toda `ForeignKey` debe usar `on_delete=models.PROTECT` para evitar borrados en cascada accidentales, salvo justificación explícita.
* **Validadores aislados:** Expresiones regulares (`RegexValidator`) y validaciones de negocio complejas van en `validadores.py` de cada app.
* **Validación en 3 capas:**
  1. Validadores nativos en campos del modelo (`models.py`) y formularios (`forms.py`).
  2. Reglas multicampo o de negocio sobrescribiendo `clean()` en el modelo.
  3. Llamada obligatoria a `self.full_clean()` dentro del método `save()` de los modelos críticos antes de `super().save()`.
* **Metadatos y Clean Code:** Todos los modelos deben incluir clase `Meta` con `verbose_name`, `verbose_name_plural` en español y `ordering`. Toda clase debe definir `__str__` con f-strings y docstrings claros.
* **Optimización ORM:** Usar `.select_related()` / `.prefetch_related()` en vistas con listados relacionales para evitar consultas $N+1$.

---

## 4. Jerarquía de Roles y Permisos (Lógica Backend)
Internamente en el backend (`CustomUser.NivelJerarquia`), existen 3 niveles numéricos:
1. **Nivel 1 (`Usuario`):** Acceso a su panel para solicitar reservas, editarlas/cancelarlas y enviar consultas. No tiene acceso administrativo.
2. **Nivel 2 (`Administrador`):** Accede mediante correo electrónico y contraseña. Puede aceptar/denegar reservas, responder consultas y crear/eliminar únicamente usuarios de Nivel 1. **Prohibido** crear, modificar o eliminar Nivel 2 o Nivel 3.
3. **Nivel 3 (`Superadministrador`):** Accede mediante correo electrónico y contraseña. Tiene todos los permisos de gestión de reservas y consultas, puede crear/eliminar Administradores (Nivel 2) y Usuarios (Nivel 1), y es el único autorizado a editar el mensaje de bienvenida institucional de la portada.

*Todos los endpoints protegidos deben usar los decoradores de `usuarios/decorators.py` (`@requiere_usuario_autenticado`, `@requiere_nivel_administrador`, `@requiere_nivel_superadministrador`).*

---

## 5. Reglas Estrictas de Vocabulario y UI (Frontend)
Estas reglas aplican a **todos los archivos `.html`**, mensajes flash (`messages`), títulos y etiquetas visibles:
* **Prohibido mostrar niveles numéricos:** Nunca mostrar "Nivel 1", "Nivel 2" o "Nivel 3" en el frontend. Usar exclusivamente: **Usuario**, **Administrador** y **Superadministrador**.
* **Prohibido el término "Común":** Nunca escribir "Usuario Común"; usar solo **Usuario**.
* **Prohibido el término "Dashboard":** Reemplazar siempre por **Espacio de trabajo**.
* **Sin datos de prueba visibles en producción:** No mostrar recuadros con credenciales de ejemplo ni fichas institucionales de demostración en las vistas públicas o de login.

---

## 6. Alcance Funcional Activo y Evolución del Sistema
Al modificar o agregar funcionalidades, respetar estos flujos definidos:
* **Portada (`base`):** Vista pública con bienvenida institucional (editable por el Superadministrador), catálogo de espacios y botón de acceso.
* **Autenticación (`usuarios`):**
  * Inicio de sesión unificado por correo electrónico y contraseña para los tres roles, con redirección automática al Espacio de trabajo correspondiente al rol.
  * Login y Registro de Usuario en vistas/templates separados.
* **Reservas (`espacios` + `peticiones`):**
  * Sin categorías de petición (las solicitudes de espacio son reservas directas).
  * Flujo de reserva: primero solicitar **fecha de inicio** y **cantidad de personas**, luego filtrar y mostrar solo los espacios disponibles que cumplan capacidad y disponibilidad.
  * El Usuario puede editar y cancelar sus reservas desde su panel.
  * Al aceptar una reserva, el sistema envía automáticamente un correo electrónico de confirmación al usuario solicitante (`django.core.mail`).
* **Consultas (`peticiones`):** Bandeja/espacio dedicado dentro del Espacio de trabajo para que Administradores y Superadministradores gestionen consultas generales de los usuarios.

---

## 7. Instrucciones de Trabajo para el Agente IA
1. Modificar únicamente los archivos del módulo solicitado en el prompt actual.
2. Si se altera algún campo en `models.py`, indicar explícitamente los comandos `python manage.py makemigrations` y `python manage.py migrate`.
3. Respetar los nombres de rutas con `namespace` (`base:...`, `usuarios:...`, `espacios:...`, `peticiones:...`) y el uso de `{% csrf_token %}` en todo formulario `POST`.
4. No tocar archivos fuera de la carpeta del proyecto (`coworing-TUP11-g8/`).