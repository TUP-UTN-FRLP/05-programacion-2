# importar libreria re
import re


# Validar nombre 
# Chequeo tipo
def validar_nombre(valor):
    if not isinstance(valor, str):
        raise TypeError("El nombre debe ser una cadena de texto")

    # Chequeo si está vacío
    valor = valor.strip()
    if valor == "":
        raise ValueError("El nombre no puede estar vacio")

    # Normalizo espacios internos
    valor = re.sub(r"\s+", " ", valor).strip()

    # Chequeo caracteres permitidos
    if not re.match(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$", valor):
        raise ValueError("El nombre contiene caracteres no permitidos")
 
    # Mayúsculas en los nombres   
    valor = valor.title()

    return valor

    
# Validar DNI 
def validar_dni(valor):
    # Verifica que el dato sea un str, si no, muestra TypeError
    if not isinstance(valor, str):
        raise TypeError("El dni debe ser una cadena de texto")

    # Verifica que contenga exclusivamente 7 u 8 numeros
    if not re.fullmatch(r"[0-9]{7,8}", valor):
        raise ValueError(
            f"DNI inválido: {valor!r} (debe contener 7 u 8 números)"
        )

    # Si pasa ambas validaciones devuelve un valor limpio
    return valor