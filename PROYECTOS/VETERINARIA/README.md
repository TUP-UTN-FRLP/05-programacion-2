TUP13 - Nubia Solutions
Proyecto: PatitasVet

Integrantes:

CASTRO Sanchez Liliana - 37099 - sanchezlylyana

GRONDA Anabella - 36718 - AnaGronda

MONLEZUN Neilen - 36734 - NeilenC

ZOPPOLI Luciano - 37105 - luchozoppo


## Tema

Sistema de gestión para una veterinaria, hecho con Django. El personal administra dueños,
mascotas, turnos y consultas; cada dueño entra para ver sus mascotas, su historia clínica
y sacar turnos.

## Requisitos

| Herramienta | Versión | Verificar con |
|-------------|---------|---------------|
| Python      | 3.12 o superior | `python --version` |
| Git         | cualquiera | `git --version` |

La base de datos es SQLite, no hace falta instalar nada más. Las pantallas cargan Bootstrap
desde internet (CDN).

## Instalación

1. Clonar el repositorio y entrar a la carpeta del proyecto:

   ```powershell
   git clone <URL-DEL-REPO>
   cd 05-programacion-2/PROYECTOS/VETERINARIA
   ```

2. Crear y activar el entorno virtual:

   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```

   En macOS/Linux: `source venv/bin/activate`

3. Instalar las dependencias:

   ```powershell
   pip install -r requirements.txt
   ```

4. Opcional: copiar `.env.example` como `.env` para definir `SECRET_KEY` y `DEBUG`.
   Sin ese archivo se usan valores de desarrollo.

5. Crear la base de datos y un superusuario:

   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```

6. Levantar el servidor y abrir http://127.0.0.1:8000/

   ```powershell
   python manage.py runserver
   ```

## Carga masiva de datos iniciales

La base arranca vacía. Los siguientes comandos cargan datos de ejemplo desde archivos CSV.
Se pueden correr varias veces sin duplicar registros.

1. **Especies y razas** (desde `mascotas/data/especies.csv` y `mascotas/data/razas.csv`):

   ```powershell
   python manage.py cargar_especies_razas
   ```

   Carga 5 especies (Canino, Felino, Ave, Roedor, Reptil) y 26 razas.

2. **Veterinarios** (desde `veterinarios/data/veterinarios.csv`):

   ```powershell
   python manage.py cargar_veterinarios
   ```

   Crea cada veterinario junto con su cuenta de usuario (`is_staff=True`, DNI como
   nombre de usuario). Las contraseñas generadas se muestran una sola vez en la terminal.

   Para poner la misma contraseña a todos:

   ```powershell
   python manage.py cargar_veterinarios --clave MiClave123
   ```

Los dos comandos aceptan `--simular` para ver qué harían sin guardar nada, y se les
puede pasar un archivo distinto con `--archivo` (veterinarios) o `--especies`/`--razas`
(especies y razas).

### Primeros pasos manuales

3. En **Dueños**, cargar una persona física y agregarle una mascota.
4. Para que ese dueño pueda entrar, ir a `/admin/` > **Personas físicas**, seleccionarla y
   usar la acción **Crear acceso al portal**. La contraseña temporal se muestra una sola vez.

## Tipos de usuario

| Usuario | Qué puede hacer | Panel `/admin/` |
|---------|-----------------|-----------------|
| Dueño (usuario común) | Mis mascotas, historia clínica, sacar turno y ver o cancelar sus turnos | No |
| Personal (`is_staff`) | Dueños, especies, razas, listado de veterinarios, todos los turnos y consultas | No |
| Superusuario | Todo lo del personal, y crear y editar veterinarios | Sí |

Se inicia sesión con el DNI. Un superusuario con otro nombre de usuario entra por el enlace
**Ingreso de administrador** del login. Los dueños no se registran solos: la veterinaria les crea la cuenta desde
`/admin/` (Personas físicas → casilla o acción **Crear acceso al portal**). El sistema genera
una contraseña temporal que se muestra una sola vez y el dueño la cambia al primer ingreso.

## Apps

| Carpeta | Contenido |
|---------|-----------|
| `config/`       | Settings, urls y página de inicio |
| `accesos/`      | Login, alta de accesos desde administración, cambio de contraseña, permisos por tipo de usuario |
| `duenios/`      | Alta, edición y suspensión de dueños |
| `mascotas/`     | Especies, razas y mascotas |
| `veterinarios/` | Listado con búsqueda, alta, edición y carga masiva de veterinarios |
| `turnos/`       | Agenda, reserva y cancelación de turnos |
| `consultas/`    | Registro de consultas, vacunas y tratamientos |
| `portal/`       | Mis mascotas e historia clínica |

Las reglas que involucran varios pasos están en el `servicios.py` de cada app; las de un
solo dato, en los modelos, formularios y validadores.

## Entidades

| Entidad | Descripción |
|---------|-------------|
| `Duenio` | Base de todos los dueños: contacto y estado (activo o suspendido) |
| `PersonaFisica` / `PersonaJuridica` | Tipos de dueño. Solo la persona física puede tener cuenta |
| `Especie`, `Raza` | Cada raza pertenece a una especie |
| `Mascota` | Pertenece a una raza y puede tener varios dueños |
| `MascotaDuenio` | Une mascotas y dueños e indica el responsable principal |
| `Veterinario` | Con cuenta de usuario opcional |
| `Turno` | Mascota, veterinario, fecha y hora, motivo y estado |
| `Consulta` | Diagnóstico e importe de un turno atendido |
| `Vacuna`, `VacunaAplicada` | Catálogo de vacunas y las aplicadas en cada consulta |
| `Medicamento`, `Tratamiento` | Catálogo de medicamentos y lo indicado en cada consulta |
| `PerfilSeguridad` | Datos de seguridad de cada usuario de Django |

## Reglas de negocio

**Dueños**
- El DNI tiene 7 u 8 dígitos y no se repite.
- El CUIT/CUIL tiene 11 dígitos, con dígito verificador válido, y no se repite.
- El teléfono tiene entre 8 y 15 dígitos; se admiten espacios y guiones, y se guarda sin ellos.
- Suspender exige fecha y motivo. A un dueño suspendido no se le agregan mascotas.

**Mascotas**
- No se repiten especies, ni razas dentro de una especie (sin distinguir mayúsculas).
- La fecha de nacimiento no puede ser futura y el peso tiene que ser mayor que 0.
- El microchip es opcional y no se repite.
- Hay un solo responsable principal por mascota.

**Turnos**
- Se atiende de 9 a 18, en bloques de 60 minutos. La agenda no permite elegir domingos.
- No se reservan turnos en el pasado ni para mascotas inactivas.
- Un veterinario no puede tener dos turnos en el mismo horario. Un turno cancelado
  sigue ocupando su bloque.
- Solo se cancela un turno pendiente. El personal puede hacerlo siempre; el dueño, solo los
  de sus mascotas y hasta 24 horas antes.
- Un turno atendido o cancelado no cambia de estado.

**Consultas**
- Se registra una por turno, cuando el turno está pendiente y ya llegó su hora.
- El importe es mayor que 0. Al guardarla, el turno pasa a atendido.
- La fecha de refuerzo de una vacuna es posterior a la consulta. Hay un listado de
  refuerzos que vencen en los próximos 30 días.

**Accesos**
- Las cuentas creadas por la veterinaria tienen que cambiar la contraseña al primer ingreso.
- Los intentos fallidos de inicio de sesión se cuentan, pero no bloquean la cuenta.

El horario y la duración de los turnos se cambian en `config/settings.py`
(`HORA_APERTURA_TURNOS`, `HORA_CIERRE_TURNOS`, `DURACION_TURNO_MINUTOS`).

## Tests

Con el entorno virtual activado:

```powershell
python manage.py test                 # todos (tarda unos minutos)
python manage.py test turnos          # una sola app
python manage.py test accesos.tests_permisos   # permisos por tipo de usuario
```

Los tests usan una base temporal: no tocan tus datos.

## Problemas comunes

- **`python` no se reconoce:** reinstalar Python marcando "Add Python to PATH".
- **No se puede ejecutar `activate` en PowerShell:** correr una vez
  `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
- **`No module named django`:** el entorno virtual no está activado (debe verse `(venv)` en la terminal).
- **`TemplateDoesNotExist` después de actualizar:** reiniciar `runserver`.

El modelo de datos completo (DER) está en Notion, en la página VETERINARIA.
