'''Reglas de negocio de las clases.'''
from avisos.models import Aviso, Tipo
from avisos.servicios import enviar_aviso
from socios.models import Socio


def describir(clase):
    '''Días y horario de la clase en texto: "Lunes, Miércoles 10:00".'''
    return f'{clase.get_dias_display()} {clase.horario:%H:%M}'


def avisar_cambio(clase, antes):
    '''Si cambiaron los días o el horario, avisa a los inscriptos.

    "antes" es describir(clase) de antes de editarla.
    Devuelve la cantidad de socios avisados.'''
    ahora = describir(clase)
    socios = Socio.objects.filter(inscripciones__clase=clase)
    if ahora == antes or not socios.exists():
        return 0
    aviso = Aviso(
        tipo=Tipo.CAMBIO,
        titulo=f'Cambio de clase: {clase.actividad}',
        mensaje=f'Tu clase de {clase.actividad} pasó de {antes} a {ahora}.',
    )
    enviar_aviso(aviso, socios)
    return socios.count()
