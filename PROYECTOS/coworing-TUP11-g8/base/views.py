"""
Vistas de la aplicación base.

Gestiona la Página Principal (Landing Page) pública del espacio de coworking
y la edición del mensaje de bienvenida por parte del Superadministrador.
"""

from django.contrib import messages
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from espacios.models import EspacioTrabajo
from usuarios.decorators import requiere_nivel_superadministrador
from peticiones.models import Peticion
from .forms import ConfiguracionInstitucionalForm
from .models import ConfiguracionEmpresa


def _obtener_o_inicializar_empresa():
    """
    Obtiene la primera instancia activa de ConfiguracionEmpresa, o prepara una
    instancia con valores institucionales válidos si la base de datos aún no tiene una.
    """
    empresa = ConfiguracionEmpresa.objects.filter(activa=True).first()
    if empresa is not None:
        return empresa

    empresa_existente = ConfiguracionEmpresa.objects.first()
    if empresa_existente is not None:
        return empresa_existente

    return ConfiguracionEmpresa(
        nombre_comercial='NexoWork Hub Coworking',
        razon_social='NexoWork Espacios Profesionales S.A.',
        cuit='30-71549821-9',
        eslogan_bienvenida=(
            'Impulsamos el trabajo colaborativo, la innovación profesional '
            'y el crecimiento empresarial.'
        ),
        descripcion_institucional=(
            'NexoWork Espacios Profesionales S.A. es la empresa propietaria y operadora '
            'de este ecosistema de trabajo colaborativo. Ofrecemos oficinas privadas '
            'equipadas, puestos flexibles, salas de directorio y auditorios corporativos '
            'con gestión centralizada de peticiones y reservas.'
        ),
        direccion_sede='Av. 7 N° 842 entre 48 y 49, La Plata',
        telefono_contacto='+54 221 425-8900',
        email_institucional='administracion@nexowork.com.ar',
        activa=True,
    )


def landing_page(request):
    """
    Renderiza la página principal (Landing Page) de acceso público.

    Muestra el mensaje de bienvenida, el texto explicativo sobre la empresa
    propietaria del coworking y el catálogo de espacios de trabajo disponibles.
    """
    empresa = ConfiguracionEmpresa.objects.filter(activa=True).first()
    espacios_destacados = EspacioTrabajo.objects.filter(disponible=True)[:6]
    contexto = {
        'empresa': empresa,
        'espacios': espacios_destacados,
    }
    return render(request, 'base/landing.html', contexto)


@requiere_nivel_superadministrador
@require_http_methods(['GET', 'POST'])
def editar_bienvenida(request):
    """
    Permite exclusivamente al Superadministrador editar la configuración
    institucional: textos de bienvenida de la portada, datos de contacto y
    horario de atención (que limita las reservas).
    """
    empresa = _obtener_o_inicializar_empresa()

    if request.method == 'POST':
        form = ConfiguracionInstitucionalForm(request.POST, instance=empresa)
        if form.is_valid():
            empresa = form.save()
            messages.success(request, 'La configuración institucional fue actualizada con éxito.')
            if {'hora_apertura', 'hora_cierre'} & set(form.changed_data):
                fuera = Peticion.reservas_fuera_de_horario(empresa.hora_apertura, empresa.hora_cierre)
                if fuera:
                    listado = ', '.join(f'#{reserva.pk}' for reserva in fuera[:10])
                    messages.warning(
                        request,
                        f'Hay {len(fuera)} reserva(s) futura(s) que quedan fuera del nuevo horario '
                        f'({listado}). Siguen registradas: revíselas con los usuarios.'
                    )
            return redirect('peticiones:dashboard_superadmin')
        messages.error(
            request,
            'Por favor corrija los errores indicados en el formulario antes de guardar.'
        )
    else:
        form = ConfiguracionInstitucionalForm(instance=empresa)

    return render(request, 'base/editar_bienvenida.html', {'form': form})
