"""Lee los datos que un huésped manda por WhatsApp, para no tener que pasarlos a mano (D-117).

El hostel le manda una lista para completar ("Nombre y apellido:", "DNI o pasaporte:"…), la persona
contesta y en recepción se pega la respuesta. Acá se entiende ese texto, aunque venga desprolijo:
sin mayúsculas, con puntos en el documento, con números adelante o solo con los nombres.
Lo que no se entiende no se adivina: se devuelve aparte para cargarlo a mano.
"""
import re

from .validaciones import limpiar_documento, para_comparar

# Cómo puede empezar cada renglón (sin acentos ni mayúsculas) y qué dato es
CAMPOS = {
    "nombre": "nombre", "titular": "nombre",
    "dni": "documento", "documento": "documento", "pasaporte": "documento",
    "pais": "pais", "nacionalidad": "pais",
    "whatsapp": "telefono", "telefono": "telefono", "celular": "telefono",
    "alergia": "alergias",
    "acompanante": "personas", "invitado": "personas", "huespedes": "personas",
}
NADA = {"", "-", "--", "no", "no tengo", "ninguna", "ninguno", "nada", "n/a", "no tiene"}

DE_WHATSAPP = re.compile(r"^\[\d[^\]]*\]\s*[^:]{1,40}:\s*")  # "[10:32, 17/12/2026] Ana: " al copiar varios mensajes
NUMERACION = re.compile(r"^\s*(?:\d{1,2}\s*(?:\)|[.\-](?!\d))|[-*•·])\s*")
DOCUMENTO = re.compile(r"(?<!\w)[A-Za-z]{0,3}\d(?:[. ]?\d){5,12}(?!\w)")
PALABRAS_DE_DOCUMENTO = re.compile(r"\b(?:dni|documento|pasaporte|doc|nro|n°|nº)\b\.?", re.IGNORECASE)


def _que_dato_es(renglon):
    """("pais", "Argentina") para "País: Argentina". Si no empieza como un dato conocido, (None, renglon)."""
    clave, dos_puntos, valor = renglon.partition(":")
    clave = para_comparar(clave.strip(" *_-•"))
    if dos_puntos and len(clave) <= 70:
        for palabra, campo in CAMPOS.items():
            if clave.startswith(palabra):
                return campo, valor.strip(" *_")
    return None, renglon


def leer_persona(renglon):
    """Nombre y documento de un renglón: "1) ana ruiz - DNI 30.123.456" -> ("Ana Ruiz", "30123456").

    El nombre vuelve vacío si no hay al menos un nombre y un apellido.
    """
    texto = NUMERACION.sub("", renglon)
    encontrado = DOCUMENTO.search(texto)
    documento = limpiar_documento(encontrado.group()) if encontrado else ""
    if encontrado:
        antes, despues = texto[:encontrado.start()], texto[encontrado.end():]
        texto = antes if re.search(r"[^\W\d_]{2}", PALABRAS_DE_DOCUMENTO.sub("", antes)) else despues
    texto = PALABRAS_DE_DOCUMENTO.sub("", texto)
    partes = [p.strip(" .-*_") for p in re.split(r"[,;:(|\t]|\s-\s", texto)]
    partes = [p for p in partes if p]
    nombre = partes[0] if partes else ""
    if len(nombre.split()) == 1 and len(partes) > 1:  # "Ruiz, Ana"
        nombre = f"{nombre} {partes[1]}"
    nombre = " ".join(nombre.split())
    if not re.fullmatch(r"[^\W\d_][^\W\d_'’.\-]*(?: [^\W\d_'’.\-]+(?:['’.\-][^\W\d_]*)*){1,6}", nombre):
        return "", documento
    if nombre.islower() or nombre.isupper():
        nombre = nombre.title()
    return nombre[:100], documento


class _Lista:
    """Va juntando personas y los renglones que no se entendieron."""

    def __init__(self):
        self.personas = []
        self.sin_leer = []

    def sumar(self, texto):
        if para_comparar(NUMERACION.sub("", texto)) in NADA:
            return
        nombre, documento = leer_persona(texto)
        if nombre:
            self.personas.append({"nombre": nombre, "documento": documento})
        elif documento and self.personas and not self.personas[-1]["documento"]:
            self.personas[-1]["documento"] = documento  # el documento vino en el renglón de abajo
        else:
            self.sin_leer.append(texto.strip())


def leer_respuesta(texto):
    """Todo lo que se entendió de la respuesta.

    Devuelve {"nombre", "documento", "pais", "telefono", "alergias", "personas", "sin_leer"}.
    `personas` son los acompañantes; si la respuesta es solo una lista de nombres, están todos ahí.
    """
    datos = {"nombre": "", "documento": "", "pais": "", "telefono": "", "alergias": ""}
    lista = _Lista()
    renglones = [DE_WHATSAPP.sub("", r).strip() for r in (texto or "").splitlines()]
    renglones = [r for r in renglones if r]
    con_claves = any(_que_dato_es(r)[0] for r in renglones)
    campo_abierto = None if con_claves else "personas"  # de qué dato es un renglón que viene solo
    for renglon in renglones:
        campo, valor = _que_dato_es(renglon)
        if campo is None:
            if campo_abierto is None:
                continue  # el saludo, antes del primer dato
            campo, valor = campo_abierto, renglon
            if campo not in ("nombre", "personas"):
                if all(leer_persona(renglon)):  # nombre y documento juntos: es una persona más
                    lista.sumar(renglon)
                    continue
                if campo == "suelto":
                    lista.sin_leer.append(renglon)
                    continue
        elif campo_abierto == "personas" and campo == "nombre":
            campo = "personas"  # dentro de la lista: "Nombre: Ana Ruiz"
        elif campo_abierto == "personas" and campo == "documento":
            lista.sumar(valor)
            continue
        if campo == "personas":
            campo_abierto = "personas"
            for parte in re.split(r"[;,](?=\s*[^\W\d_]+\s+[^\W\d_]+)", valor):  # varios en un renglón
                lista.sumar(parte)
            continue
        campo_abierto = "suelto" if valor else campo
        if datos[campo] or para_comparar(valor) in NADA:
            continue
        if campo == "nombre":
            nombre, documento = leer_persona(valor)
            datos["nombre"] = nombre or valor
            datos["documento"] = datos["documento"] or documento
        elif campo == "documento":
            datos["documento"] = limpiar_documento(valor)
        else:
            datos[campo] = " ".join(valor.split())
    return {**datos, "personas": lista.personas, "sin_leer": lista.sin_leer}


def comparten_nombre(uno, otro):
    """True si los dos nombres tienen alguna palabra en común: "Ana Ruiz" y "Ana María Ruiz"."""
    return bool(set(para_comparar(uno).split()) & set(para_comparar(otro).split()))
