from types import SimpleNamespace

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from consultas.models import Consulta
from mascotas.models import Mascota, MascotaDuenio
from turnos.models import Turno


def _puede_ver(user, mascota):
    """La historia clínica y los datos de los dueños no son públicos.

    La ven el personal, los veterinarios y los dueños de esa mascota. Cualquiera
    puede registrarse, así que estar logueado no alcanza.
    """
    if user.is_staff or hasattr(user, 'veterinario'):
        return True
    return mascota.mascota_duenios.filter(duenio__personafisica__user=user).exists()


def _edad(nacimiento, hoy):
    if not nacimiento:
        return None
    meses = (hoy.year - nacimiento.year) * 12 + hoy.month - nacimiento.month - (hoy.day < nacimiento.day)
    anios, meses = divmod(meses, 12)
    if not anios:
        return f'{meses} m'
    return f'{anios} a {meses} m'


def _vacunas_vigentes(consultas, hoy):
    """Última aplicación de cada vacuna, con si el refuerzo está vencido.

    `fecha_refuerzo` vacía = no necesita refuerzo.
    """
    ultimas = {}
    for consulta in sorted(consultas, key=lambda c: c.turno.fecha_hora):
        for aplicada in consulta.vacunas_aplicadas.all():
            ultimas[aplicada.vacuna.pk] = SimpleNamespace(
                vacuna=aplicada.vacuna,
                aplicada_el=consulta.turno.fecha_hora,
                fecha_refuerzo=aplicada.fecha_refuerzo,
                vencida=bool(aplicada.fecha_refuerzo and aplicada.fecha_refuerzo < hoy),
            )
    return sorted(ultimas.values(), key=lambda v: v.vacuna.nombre)


@login_required
def mis_mascotas(request):
    """Las mascotas del dueño que inició sesión."""
    mascotas = (
        Mascota.objects.filter(duenios__personafisica__user=request.user)
        .select_related('raza__especie')
    )
    return render(request, 'portal/mis_mascotas.html', {'mascotas': mascotas})


@login_required
def historia_clinica(request, pk):
    """Historia clínica de una mascota."""
    duenios = MascotaDuenio.objects.select_related('duenio__personafisica').order_by('-es_principal')
    mascota = get_object_or_404(
        Mascota.objects.select_related('raza__especie').prefetch_related(
            Prefetch('mascota_duenios', queryset=duenios),
        ),
        pk=pk,
    )
    if not _puede_ver(request.user, mascota):
        raise PermissionDenied

    consultas = list(
        Consulta.objects.filter(turno__mascota=mascota)
        .select_related('turno__veterinario')
        .prefetch_related('vacunas_aplicadas__vacuna', 'tratamientos__medicamento')
        .order_by('-turno__fecha_hora')
    )
    hoy = timezone.localdate()
    vacunas = _vacunas_vigentes(consultas, hoy)
    proximo_turno = (
        mascota.turnos.filter(estado=Turno.Estado.PENDIENTE, fecha_hora__gte=timezone.now())
        .select_related('veterinario')
        .order_by('fecha_hora')
        .first()
    )
    return render(request, 'portal/historia_clinica.html', {
        'mascota': mascota,
        'edad': _edad(mascota.fecha_nacimiento, hoy),
        'consultas': consultas,
        'total_facturado': sum(c.importe for c in consultas),
        'vacunas': vacunas,
        'vacunacion_al_dia': bool(vacunas) and not any(v.vencida for v in vacunas),
        'proximo_turno': proximo_turno,
    })
