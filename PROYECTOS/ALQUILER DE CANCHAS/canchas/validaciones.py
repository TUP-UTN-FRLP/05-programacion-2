from decimal import Decimal


ESTADOS_VALIDOS = {
    "HABILITADA": "Habilitada",
    "DESHABILITADA": "Deshabilitada",
}


def validar_texto_campo(valor, nombre_campo):
    if not isinstance(valor, str):
        raise TypeError(f"{nombre_campo} debe ser un texto (str).")
    limpio = " ".join(valor.strip().split())
    if not limpio:
        raise ValueError(f"{nombre_campo} no puede estar vacío.")
    return limpio


def validar_precio_hora(valor):
    if isinstance(valor, bool) or not isinstance(valor, (int, float, Decimal)):
        raise TypeError("El precio por hora debe ser un número.")
    precio = Decimal(str(valor))
    if precio <= 0:
        raise ValueError("El precio por hora debe ser mayor que 0 (cero).")
    return precio


def validar_estado_cancha(estado):
    if not isinstance(estado, str):
        raise TypeError("El estado de la cancha debe ser un texto (str).")
    estado_limpio = estado.strip().upper()
    if estado_limpio not in ESTADOS_VALIDOS:
        permitidos = ", ".join(ESTADOS_VALIDOS.values())
        raise ValueError(
            f"Estado de cancha no permitido. Los valores permitidos son: {permitidos}."
        )
    return ESTADOS_VALIDOS[estado_limpio]
