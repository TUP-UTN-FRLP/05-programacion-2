# Limay Desarrollos — Gestión de Obra y Portal de Compradores

Aplicación web desarrollada en **Django** para la cátedra **Programación II (UTN)** que centraliza la gestión de edificios, unidades, compradores, avances de obra y pagos de una constructora, brindando transparencia en tiempo real a los compradores de unidades en pozo.

## Características principales

* **Obras y unidades (`obras`):** gestión de edificios y departamentos con plano, cálculo de avance ponderado por rubros (*Obra gris* 40%, *Instalaciones* 25%, *Interior* 20%, *Terminaciones* 15%), pase automático a *Finalizado* al 100% y borrado lógico en modo solo lectura (*Archivado*).
* **Padrón y contratos (`usuarios` y `obras`):** registro de compradores, filtros de búsqueda, protección de identidad y baja ante unidades adjudicadas y cierre de contratos con confirmación modal.
* **Pagos y portal del comprador (`portal`):** registro de cuotas con comprobantes reales y vista pública por enlace único (`UUID`) con grilla de cuotas, descarga de recibos y plano con llenado semitransparente según el avance del edificio.


## Puesta en marcha rápida

```bash
python -m venv venv
# Activar entorno virtual y luego:
pip install django pillow
cp .env.example .env
cd constructora
python manage.py migrate
python manage.py runserver