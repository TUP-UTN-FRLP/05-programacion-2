
def normalizar_nombre(valor):
    """Saca espacios de más y pone cada palabra con la primera letra en mayúscula."""
    return ' '.join(palabra.capitalize() for palabra in (valor or '').split())