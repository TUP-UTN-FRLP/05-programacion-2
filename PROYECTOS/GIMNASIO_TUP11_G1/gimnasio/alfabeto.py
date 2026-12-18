'''Orden alfabético en español: sin esto, SQLite pone Álvarez al final.'''
import unicodedata


def sin_tildes(texto):
    letras = unicodedata.normalize('NFD', texto.casefold())
    return ''.join(x for x in letras if not unicodedata.combining(x))


def comparar(a, b):
    a, b = sin_tildes(a), sin_tildes(b)
    return (a > b) - (a < b)


def registrar_orden(connection, **kwargs):
    if connection.vendor == 'sqlite':
        connection.connection.create_collation('espanol', comparar)
