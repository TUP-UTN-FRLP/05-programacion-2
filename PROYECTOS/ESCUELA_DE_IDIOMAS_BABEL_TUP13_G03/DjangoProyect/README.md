# Babel — Gestión de cursos e inscripciones

## Tema

Aplicación web para administrar una institución de idiomas: sus alumnos, los
cursos disponibles, los profesores y las inscripciones de alumnos a cursos.
Está desarrollada con Django y utiliza SQLite como base de datos.

## Apps y entidades

- **`alumnos` — personas:** `Alumno`, con datos de identificación, contacto,
  fecha de nacimiento y estado.
- **`cursos` — recursos:** `Curso`, con idioma, nivel, horario, cupo,
  descripción y cuota. También contiene la entidad `Profesores`.
- **`inscripciones` — operaciones:** `Inscripcion`, que vincula a un alumno
  con un curso y registra fecha, año lectivo, regularidad y nota final.

Cada curso puede tener un profesor y cada profesor puede estar asignado a un
solo curso. Esta relación uno a uno es una decisión de diseño del proyecto.

## Reglas de negocio

- Las inscripciones regulares no pueden superar el cupo del curso.
- No se puede reducir el cupo de un curso por debajo de sus inscripciones
  regulares existentes.
- Un alumno no puede tener más de una inscripción regular al mismo curso.
- No se puede inscribir a un alumno que esté dado de baja.
- La nota final debe estar entre 1 y 10. Al registrar una nota, la inscripción
  se cierra y deja de ser regular.

Además, los modelos validan los datos propios de cada entidad, como el DNI, los
campos obligatorios, los rangos numéricos y las fechas.

## Requisitos

- Python compatible con Django 6.1.
- `pip`.

## Instalación y ejecución

Desde la raíz del repositorio:

```bash
cd sistema_gestion_babel
python -m venv .venv
source .venv/bin/activate
python -m pip install -r sistema_gestion_babel/requirements.txt
cd sistema_gestion_babel
python manage.py migrate
python manage.py cargar_demo
python manage.py runserver
```

En Windows PowerShell, reemplazar el comando de activación por el siguiente
(ejecutarlo desde `sistema_gestion_babel`, antes del segundo `cd`):

```powershell
.\.venv\Scripts\Activate.ps1
```

Con el servidor iniciado, abrir <http://127.0.0.1:8000/>. La base SQLite se
crea en el directorio del proyecto. `cargar_demo` agrega datos de ejemplo para
probar la aplicación.

## Ejecutar los tests

Con el entorno virtual activado, desde el directorio
`sistema_gestion_babel` que contiene `manage.py`:

```bash
python manage.py test
```

La suite incluye tests de modelos, validaciones y reglas de negocio.

## Trabajo colaborativo

Luca Galant: diseño de la arquitectura general del programa, revision de codigo

Santiago Amandola: testeos, validaciones, Ui test manual y ayuda en la creación de la lógica de las interfaces

Ariel Jacobo Rodriguez: ayuda con el diseño de la arquitectura, revisor de interfaces graficas y backend

Leandro Passaro: diseño de la UI, creacion/diseño, integracion de las bases de dato y aporte de conocimiento tenico como ejecutivo de ventas

El proyecto fue realizado por cuatro integrantes. Para colaborar durante el
desarrollo no se utilizó GitHub como herramienta de trabajo compartido; se
trabajó en tiempo real mediante extensiones de colaboración, como Microsoft
Live Share.

## Distribucion de Tareas

## Uso responsable de herramientas de IA

Cuando se recurrió a herramientas de IA, se utilizaron como apoyo para
consultas, revisión , tareas de documentación creacion de validaciones y tests, no como sustituto del criterio
del equipo. Las sugerencias deben ser revisadas, comprendidas y probadas por
los integrantes antes de incorporarse. El equipo es responsable del código y
de los resultados entregados.
