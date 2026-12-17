import re
from django.core.exceptions import ValidationError


LETRAS = 'A-Za-zÁÉÍÓÚÜÑáéíóúüñ'
PATRON_NOMBRE = re.compile(rf"^[{LETRAS}]+(?:[ '\-][{LETRAS}]+)*$")
PATRON_RAZON = re.compile(rf"^[{LETRAS}0-9][{LETRAS}0-9 .,&'\-()/]*$")



def validar_dni(valor):
    digitos = (valor or '').strip()
    if not  (digitos.isdigit() and len(digitos) in (7, 8)):
        raise ValidationError('El DNI debe tener 7 u 8 dígitos numéricos, sin puntos ni espacios.')


def validar_cuit_cuil(valor):
    cuit = re.sub(r'\D', '', valor or '')
    if len(cuit) != 11:
        raise ValidationError('El CUIT/CUIL debe tener 11 dígitos numéricos, sin guiones ni espacios.')
    

    pesos = (5, 4, 3, 2, 7, 6, 5, 4, 3, 2)
    suma = sum(int(digito) * peso for digito, peso in zip(cuit[:10], pesos))
    verificador = 11 - (suma % 11)

    if verificador == 11:
        verificador = 0
    elif verificador == 10:
        verificador = 9

    if verificador != int(cuit[-1]):
        raise ValidationError('El dígito verificador del CUIT/CUIL no es válido.')


def validar_nombre_persona(valor):
    texto = re.sub(r'\s+', ' ', (valor or '').strip())
    if len(texto) < 2 or not PATRON_NOMBRE.fullmatch(texto):
        raise ValidationError('Sólo se permiten letras, espacios, apóstrofe y guion (mínimo 2 letras).')
           

def validar_razon_social(valor):
    texto = re.sub(r'\s+', ' ', (valor or '').strip())
    if len(texto) < 2 or not PATRON_RAZON.fullmatch(texto):
        raise ValidationError('La Razón Social contiene caracteres no permitidos.')
        
def limpiar_telefono(valor):
    valor = (valor or '').strip()
    if not valor:
        return ''
    if not re.fullmatch(r'[\d\s-]+', valor):
        raise ValidationError('El teléfono solo puede tener números, espacios y guiones.')
    digitos = re.sub(r'\D', '', valor)
    if not 8 <= len(digitos) <= 15:
        raise ValidationError('El teléfono debe tener entre 8 y 15 dígitos.')
    return digitos        

def validar_dni_en_cuil(dni, cuit_cuil):
    dni = (dni or '').strip()
    cuit = re.sub(r'\D', '', cuit_cuil or '')
    if not dni.isdigit() or len(cuit) != 11:
        return
    if cuit[2:10].lstrip('0') != dni.lstrip('0'):
        raise ValidationError('El CUIT/CUIL no corresponde al DNI cargado.')